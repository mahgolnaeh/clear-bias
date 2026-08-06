"""Multi-case pilot: run + parse every ready case in five reviews, using
the same ExperimentConfiguration as run_id 1 (Win/Costa 2003).

Reuses src/clear_bias/pipeline/{config,prompt_builder,model_client,
conversation}.py and pipeline/parser.py unchanged. The only new logic
here is case selection, a bounded-retry wrapper around the model client,
and per-case orchestration that keeps one case's failure from stopping
the rest of the batch.
"""

import datetime
import json
import pathlib
import sys
import time

import requests
from dotenv import dotenv_values

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from clear_bias.pipeline import config, prompt_builder, model_client, conversation  # noqa: E402
from clear_bias.pipeline import parser as prompt9_parser  # noqa: E402
from clear_bias.storage import database  # noqa: E402

CONFIG_PATH = ROOT / "configs" / "pipelines" / "baseline_taneri_gpt4o_v1.yaml"

# Rasoul, Win, Minozzi, Constantin, Okwundu -- by review.external_id, not
# by document folder (the review table has no sheet-name column).
REVIEW_EXTERNAL_IDS = (
    "CD014811.PUB2",
    "CD014960.PUB2",
    "CD015042.PUB2",
    "CD015112.PUB3",
    "CD011060.PUB2",
)

RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}
MAX_ATTEMPTS = 3
RETRY_BACKOFF_SECONDS = 5


def _now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


class PreflightError(Exception):
    """A pre-flight check failed. No AIAssessmentRun is created."""


class RetryingModelClient:
    """Wraps OpenRouterModelClient and retries transient failures a
    bounded number of times. Same .send(messages) interface, so
    StatefulConversationRunner needs no change.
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


def load_candidate_cases(conn, configuration_id):
    placeholders = ",".join("?" for _ in REVIEW_EXTERNAL_IDS)
    return conn.execute(
        f"""
        SELECT
            ac.assessment_case_id, ac.status,
            at.outcome, r.external_id AS review_external_id,
            rt.review_trial_id, rt.study_label_in_review, rt.trial_id,
            t.canonical_label AS study_label
        FROM assessment_case ac
        JOIN assessment_target at ON at.assessment_target_id = ac.assessment_target_id
        JOIN review_trial rt ON rt.review_trial_id = at.review_trial_id
        JOIN trial t ON t.trial_id = rt.trial_id
        JOIN review r ON r.review_id = rt.review_id
        WHERE ac.status = 'ready'
          AND r.external_id IN ({placeholders})
          AND ac.assessment_case_id NOT IN (
              SELECT assessment_case_id FROM ai_assessment_run
              WHERE configuration_id = ? AND status = 'completed'
          )
        ORDER BY r.external_id, t.canonical_label
        """,
        REVIEW_EXTERNAL_IDS + (configuration_id,),
    ).fetchall()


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


def is_context_length_error(message):
    lowered = message.lower()
    return "context" in lowered and ("length" in lowered or "token" in lowered or "maximum" in lowered)


def sum_usage(conn, run_id):
    rows = conn.execute(
        "SELECT usage_json FROM prompt_step_result WHERE run_id = ? AND usage_json IS NOT NULL",
        (run_id,),
    ).fetchall()
    totals = {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0, "cost": 0.0}
    for row in rows:
        usage = json.loads(row["usage_json"])
        for key in ("prompt_tokens", "completion_tokens", "total_tokens"):
            totals[key] += usage.get(key, 0) or 0
        totals["cost"] += usage.get("cost", 0) or 0
    return totals


def upsert_ai_result(conn, run_id, parsed):
    existing = conn.execute("SELECT ai_result_id FROM ai_result WHERE run_id = ?", (run_id,)).fetchone()
    values = (
        parsed["d1"], parsed["d2"], parsed["d3"], parsed["d4"], parsed["d5"], parsed["overall"],
        parsed["direction_of_bias"], parsed["selected_effect_of_interest"],
        parsed["parse_status"], parsed["parser_notes"],
    )
    if existing:
        conn.execute(
            "UPDATE ai_result SET d1=?, d2=?, d3=?, d4=?, d5=?, overall=?, direction_of_bias=?, "
            "selected_effect_of_interest=?, parse_status=?, parser_notes=? WHERE ai_result_id=?",
            values + (existing["ai_result_id"],),
        )
        ai_result_id = existing["ai_result_id"]
    else:
        cur = conn.execute(
            "INSERT INTO ai_result (run_id, d1, d2, d3, d4, d5, overall, direction_of_bias, "
            "selected_effect_of_interest, parse_status, parser_notes) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (run_id,) + values,
        )
        ai_result_id = cur.lastrowid
    conn.commit()
    return ai_result_id


def run_one_case(conn, case, config_dict, configuration_id, document_root, api_key, pb):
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
    inner_client = model_client.OpenRouterModelClient(
        api_key=api_key,
        model=config_dict["model"]["name"],
        pdf_engine=config_dict["document"]["pdf_engine"],
        provider_order=routing["provider_order"],
        allow_fallbacks=routing["allow_fallbacks"],
    )
    client = RetryingModelClient(inner_client)
    runner = conversation.StatefulConversationRunner(conn, client, run_id)

    try:
        runner.run(prompts, pdf_path)
    except Exception as exc:
        error_message = describe_error(exc)
        conn.execute(
            "UPDATE ai_assessment_run SET status = ?, completed_at = ?, error_message = ? WHERE run_id = ?",
            ("failed", _now(), error_message, run_id),
        )
        conn.commit()
        return run_id, "failed", None, error_message

    conn.execute(
        "UPDATE ai_assessment_run SET status = ?, completed_at = ? WHERE run_id = ?",
        ("completed", _now(), run_id),
    )
    conn.commit()

    step9 = conn.execute(
        "SELECT raw_response, status FROM prompt_step_result WHERE run_id = ? AND step_number = 9",
        (run_id,),
    ).fetchone()
    parse_status = None
    if step9 is not None and step9["status"] == "completed":
        parsed = prompt9_parser.parse_prompt9_response(json.loads(step9["raw_response"]))
        upsert_ai_result(conn, run_id, parsed)
        parse_status = parsed["parse_status"]

    return run_id, "completed", parse_status, None


def main():
    env = dotenv_values(ROOT / ".env")
    api_key = env["OPENROUTER_API_KEY"]
    document_root = ROOT / env["CLEAR_BIAS_DOCUMENT_ROOT"]
    db_path = ROOT / env["CLEAR_BIAS_DATABASE_PATH"]

    conn = database.connect(db_path)
    database.init_schema(conn)

    config_dict = config.load_configuration_file(CONFIG_PATH)
    configuration_id, config_dict = config.get_or_create_configuration(conn, config_dict)
    print(f"ExperimentConfiguration {configuration_id} ({config_dict['name']} {config_dict['version']})")

    prompt_dir = ROOT / "prompts" / config_dict["conversation"]["prompt_sequence"]
    pb = prompt_builder.TaneriSequentialPromptBuilder(prompt_dir)
    pb.verify()
    print(f"Prompt manifest verified: {len(pb.manifest['file_checksums'])} files, checksums match")

    cases = load_candidate_cases(conn, configuration_id)
    print(f"{len(cases)} candidate cases (cases already completed under this configuration are excluded)")
    print()

    summary = []
    for i, case in enumerate(cases, start=1):
        label = f"{case['review_external_id']} / {case['study_label']}"
        try:
            run_id, run_status, parse_status, error_message = run_one_case(
                conn, case, config_dict, configuration_id, document_root, api_key, pb
            )
        except (PreflightError, prompt_builder.PlaceholderError, prompt_builder.PromptManifestError) as exc:
            print(f"[{i}/{len(cases)}] {label}: SKIPPED (preflight failed: {exc})")
            summary.append({
                "case_id": case["assessment_case_id"], "label": label, "run_id": None,
                "run_status": "skipped", "parse_status": None, "error": str(exc),
                "usage": {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0, "cost": 0.0},
            })
            continue
        except Exception as exc:
            print(f"[{i}/{len(cases)}] {label}: UNEXPECTED ERROR: {exc}")
            summary.append({
                "case_id": case["assessment_case_id"], "label": label, "run_id": None,
                "run_status": "error", "parse_status": None, "error": str(exc),
                "usage": {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0, "cost": 0.0},
            })
            continue

        usage = sum_usage(conn, run_id)
        note = ""
        if error_message and is_context_length_error(error_message):
            note = " (context-length exceeded)"
        print(f"[{i}/{len(cases)}] case {case['assessment_case_id']} {label}: "
              f"run {run_id} status={run_status}{note} parse_status={parse_status} "
              f"tokens={usage['total_tokens']} cost=${usage['cost']:.4f}")
        if error_message:
            print(f"    error: {error_message[:300]}")

        summary.append({
            "case_id": case["assessment_case_id"], "label": label, "run_id": run_id,
            "run_status": run_status, "parse_status": parse_status, "error": error_message,
            "usage": usage,
        })

    print_summary(summary)
    conn.close()


def print_summary(summary):
    print()
    print("=== Batch summary ===")
    attempted = len(summary)
    completed = sum(1 for s in summary if s["run_status"] == "completed")
    failed = sum(1 for s in summary if s["run_status"] == "failed")
    skipped = sum(1 for s in summary if s["run_status"] in ("skipped", "error"))
    parse_success = sum(1 for s in summary if s["parse_status"] == "success")
    parse_partial = sum(1 for s in summary if s["parse_status"] == "partial")
    parse_failed = sum(1 for s in summary if s["parse_status"] == "failed")

    print(f"attempted cases:            {attempted}")
    print(f"completed runs:             {completed}")
    print(f"failed runs:                {failed}")
    if skipped:
        print(f"skipped (no run created):  {skipped}")
    print(f"parses: success={parse_success} partial={parse_partial} failed={parse_failed}")
    print()

    total = {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0, "cost": 0.0}
    print("per-run usage:")
    for s in summary:
        u = s["usage"]
        print(f"  run {s['run_id']} ({s['label']}): "
              f"prompt_tokens={u['prompt_tokens']} completion_tokens={u['completion_tokens']} "
              f"total_tokens={u['total_tokens']} cost=${u['cost']:.4f}")
        for key in ("prompt_tokens", "completion_tokens", "total_tokens"):
            total[key] += u[key]
        total["cost"] += u["cost"]
    print()
    print(f"TOTAL: prompt_tokens={total['prompt_tokens']} completion_tokens={total['completion_tokens']} "
          f"total_tokens={total['total_tokens']} cost=${total['cost']:.4f}")

    failures = [s for s in summary if s["run_status"] in ("failed", "skipped", "error")]
    if failures:
        print()
        print("failures:")
        for s in failures:
            print(f"  {s['label']} (run {s['run_id']}, {s['run_status']}): {s['error']}")


if __name__ == "__main__":
    main()
