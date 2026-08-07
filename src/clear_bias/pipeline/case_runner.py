"""The single reusable "start a run" entry point.

Execution shape (preflight checks, prompt building, the model client's
bounded-retry wrapper, and StatefulConversationRunner) is ported from
scripts/run_batch.py's run_one_case, unchanged in behaviour -- just moved
somewhere importable. The one addition run_batch.py's copy does not have:
after a successful run, this resolves the AIResult with
TaneriResultResolver (Task 3's carry-forward resolution) instead of the
bare parser, and sets interpretation_version, so a run started here is
indistinguishable in kind from the 14 runs already resolved that way.

scripts/run_batch.py is not touched by this module and keeps its own
inline copy for tonight; folding it into a call to run_case() here is a
known follow-up, not done as part of this change.

Reused unchanged: pipeline.config, pipeline.prompt_builder,
pipeline.model_client, pipeline.conversation, pipeline.parser,
pipeline.result_resolver, storage.database.
"""

import datetime
import json
import pathlib
import time

import requests

from . import model_client as model_client_module
from . import conversation as conversation_module
from .result_resolver import TaneriResultResolver
from ..storage import database

RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}
MAX_ATTEMPTS = 3
RETRY_BACKOFF_SECONDS = 5
INTERPRETATION_VERSION = "taneri_sequential_resolution_v1"


def _now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


class PreflightError(Exception):
    """A pre-flight check failed. No AIAssessmentRun is created."""


class RetryingModelClient:
    """Wraps OpenRouterModelClient and retries transient failures a
    bounded number of times. Same .send(messages) interface, so
    StatefulConversationRunner needs no change. Identical to
    scripts/run_batch.py's wrapper of the same name.
    """

    def __init__(self, inner, max_attempts=MAX_ATTEMPTS, backoff_seconds=RETRY_BACKOFF_SECONDS):
        self.inner = inner
        self.max_attempts = max_attempts
        self.backoff_seconds = backoff_seconds

    def send(self, messages):
        last_exc = None
        for attempt in range(1, self.max_attempts + 1):
            try:
                return self.inner.send(messages)
            except requests.exceptions.RequestException as exc:
                last_exc = exc
                status = getattr(exc.response, "status_code", None)
                if status is not None and status not in RETRYABLE_STATUS_CODES:
                    raise  # permanent error (e.g. 400 context-length) -- do not retry
                if attempt < self.max_attempts:
                    time.sleep(self.backoff_seconds * attempt)
        raise last_exc


def load_document(conn, case):
    return conn.execute(
        """
        SELECT d.*
        FROM document d
        JOIN case_document cd ON cd.document_id = d.document_id
        WHERE cd.assessment_case_id = ? AND cd.role = 'primary_evidence'
        """,
        (case["assessment_case_id"],),
    ).fetchone()


def run_preflight(conn, case, document_root):
    if not case["outcome"]:
        raise PreflightError("AssessmentTarget.outcome is empty")

    document = load_document(conn, case)
    if document is None:
        raise PreflightError(f"no primary_evidence Document linked to case {case['assessment_case_id']}")

    if document["trial_id"] != case["trial_id"]:
        raise PreflightError(
            f"Document {document['document_id']} belongs to trial {document['trial_id']}, "
            f"not the case's trial {case['trial_id']}"
        )

    pdf_path = pathlib.Path(document_root) / document["relative_path"]
    if not pdf_path.is_file():
        raise PreflightError(f"document file not found on disk: {pdf_path}")

    actual_checksum = database.sha256_checksum(pdf_path)
    if actual_checksum != document["checksum"]:
        raise PreflightError(
            f"checksum mismatch for {pdf_path}: registered {document['checksum']}, "
            f"actual {actual_checksum}"
        )

    return document, pdf_path, actual_checksum


def describe_error(exc):
    response_obj = getattr(exc, "response", None)
    if response_obj is not None:
        try:
            body = response_obj.text
        except Exception:
            body = None
        if body:
            return f"{exc} | response body: {body[:2000]}"
    return str(exc)


def _load_step_responses(conn, run_id):
    rows = conn.execute(
        "SELECT step_number, raw_response, status FROM prompt_step_result "
        "WHERE run_id = ? AND step_number IN (3,4,5,6,7,8,9)",
        (run_id,),
    ).fetchall()
    step_responses = {}
    for row in rows:
        if row["status"] == "completed" and row["raw_response"]:
            step_responses[row["step_number"]] = json.loads(row["raw_response"])
    return step_responses


def _insert_ai_result(conn, run_id, resolved):
    conn.execute(
        "INSERT INTO ai_result (run_id, d1, d2, d3, d4, d5, overall, direction_of_bias, "
        "selected_effect_of_interest, parse_status, parser_notes, interpretation_version) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            run_id, resolved["d1"], resolved["d2"], resolved["d3"], resolved["d4"], resolved["d5"],
            resolved["overall"], resolved["direction_of_bias"], resolved["selected_effect_of_interest"],
            resolved["parse_status"], resolved["resolution_notes"], INTERPRETATION_VERSION,
        ),
    )
    conn.commit()


def run_case(conn, case, config_dict, configuration_id, document_root, api_key, pb):
    """Execute one AssessmentCase end to end and resolve its AIResult.

    case: a row with at least assessment_case_id, outcome,
    study_label_in_review, trial_id (the same shape
    scripts/run_batch.load_candidate_cases produces).
    pb: an already-constructed, already-verified
    TaneriSequentialPromptBuilder (same division of responsibility as
    scripts/run_batch.run_one_case -- the caller builds and verifies it
    once, since the prompt directory does not change between cases).

    Returns {"run_id", "status", "parse_status", "error_message"}. Raises
    PreflightError (or prompt_builder.PlaceholderError /
    PromptManifestError) before any AIAssessmentRun row is created if a
    pre-flight check fails -- callers should catch these separately from
    a run-level failure, which is instead recorded on the run row itself.
    """
    document, pdf_path, document_checksum = run_preflight(conn, case, document_root)

    case_fields = {
        "ReviewTrial.study_label_in_review": case["study_label_in_review"],
        "AssessmentTarget.outcome": case["outcome"],
    }
    prompts = pb.build(case_fields)

    cur = conn.execute(
        "INSERT INTO ai_assessment_run "
        "(assessment_case_id, configuration_id, document_id, document_checksum, status, started_at) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (case["assessment_case_id"], configuration_id, document["document_id"],
         document_checksum, "running", _now()),
    )
    conn.commit()
    run_id = cur.lastrowid

    routing = config_dict["model"]["routing"]
    inner_client = model_client_module.OpenRouterModelClient(
        api_key=api_key,
        model=config_dict["model"]["name"],
        pdf_engine=config_dict["document"]["pdf_engine"],
        provider_order=routing["provider_order"],
        allow_fallbacks=routing["allow_fallbacks"],
    )
    client = RetryingModelClient(inner_client)
    runner = conversation_module.StatefulConversationRunner(conn, client, run_id)

    try:
        runner.run(prompts, pdf_path)
    except Exception as exc:
        error_message = describe_error(exc)
        conn.execute(
            "UPDATE ai_assessment_run SET status = ?, completed_at = ?, error_message = ? WHERE run_id = ?",
            ("failed", _now(), error_message, run_id),
        )
        conn.commit()
        return {"run_id": run_id, "status": "failed", "parse_status": None, "error_message": error_message}

    conn.execute(
        "UPDATE ai_assessment_run SET status = ?, completed_at = ? WHERE run_id = ?",
        ("completed", _now(), run_id),
    )
    conn.commit()

    step_responses = _load_step_responses(conn, run_id)
    resolved = TaneriResultResolver().resolve(step_responses)
    _insert_ai_result(conn, run_id, resolved)

    return {"run_id": run_id, "status": "completed", "parse_status": resolved["parse_status"], "error_message": None}
