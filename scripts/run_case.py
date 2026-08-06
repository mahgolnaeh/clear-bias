"""Stage 4 -- run the nine-prompt Taneri sequence on one AssessmentCase.

Runs the pre-flight checks from docs/storage_design.md section 13, then
executes the full sequential conversation and stores its trace.
"""

import datetime
import pathlib
import sys

from dotenv import dotenv_values

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from clear_bias.pipeline import config, prompt_builder, model_client, conversation  # noqa: E402
from clear_bias.storage import database  # noqa: E402

CANONICAL_LABEL = "Costa 2003"
OUTCOME = "All-cause mortality"
CONFIG_PATH = ROOT / "configs" / "pipelines" / "baseline_taneri_gpt4o_v1.yaml"


def _now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


class PreflightError(Exception):
    """A pre-flight check failed. No AIAssessmentRun is created."""


def load_case(conn):
    row = conn.execute(
        """
        SELECT
            ac.assessment_case_id, ac.status,
            at.assessment_target_id, at.outcome,
            rt.review_trial_id, rt.study_label_in_review, rt.trial_id
        FROM assessment_case ac
        JOIN assessment_target at ON at.assessment_target_id = ac.assessment_target_id
        JOIN review_trial rt ON rt.review_trial_id = at.review_trial_id
        JOIN trial t ON t.trial_id = rt.trial_id
        WHERE t.canonical_label = ? AND at.outcome = ?
        """,
        (CANONICAL_LABEL, OUTCOME),
    ).fetchone()
    if row is None:
        raise PreflightError(
            f"AssessmentCase not found for trial={CANONICAL_LABEL!r} outcome={OUTCOME!r}"
        )
    return row


def load_document(conn, case):
    row = conn.execute(
        """
        SELECT d.*
        FROM document d
        JOIN case_document cd ON cd.document_id = d.document_id
        WHERE cd.assessment_case_id = ? AND cd.role = 'primary_evidence'
        """,
        (case["assessment_case_id"],),
    ).fetchone()
    if row is None:
        raise PreflightError(f"no primary_evidence Document linked to case {case['assessment_case_id']}")
    return row


def run_preflight(conn, case, document_root):
    if not case["outcome"]:
        raise PreflightError("AssessmentTarget.outcome is empty")

    document = load_document(conn, case)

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


def main():
    env = dotenv_values(ROOT / ".env")
    api_key = env["OPENROUTER_API_KEY"]
    document_root = ROOT / env["CLEAR_BIAS_DOCUMENT_ROOT"]
    db_path = ROOT / env["CLEAR_BIAS_DATABASE_PATH"]

    conn = database.connect(db_path)
    database.init_schema(conn)

    case = load_case(conn)
    print(f"AssessmentCase {case['assessment_case_id']} found: status={case['status']}")

    document, pdf_path, document_checksum = run_preflight(conn, case, document_root)
    print(f"Document {document['document_id']} verified: {pdf_path} (checksum matches)")

    config_dict = config.load_configuration_file(CONFIG_PATH)
    configuration_id, config_dict = config.get_or_create_configuration(conn, config_dict)
    print(f"ExperimentConfiguration {configuration_id} ({config_dict['name']} {config_dict['version']})")

    prompt_dir = ROOT / "prompts" / config_dict["conversation"]["prompt_sequence"]
    pb = prompt_builder.TaneriSequentialPromptBuilder(prompt_dir)
    pb.verify()
    print(f"Prompt manifest verified: {len(pb.manifest['file_checksums'])} files, checksums match")

    case_fields = {
        "ReviewTrial.study_label_in_review": case["study_label_in_review"],
        "AssessmentTarget.outcome": case["outcome"],
    }
    prompts = pb.build(case_fields)
    print(f"Built {len(prompts)} rendered prompts")

    cur = conn.execute(
        "INSERT INTO ai_assessment_run "
        "(assessment_case_id, configuration_id, document_id, document_checksum, status, started_at) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (case["assessment_case_id"], configuration_id, document["document_id"],
         document_checksum, "running", _now()),
    )
    conn.commit()
    run_id = cur.lastrowid
    print(f"AIAssessmentRun {run_id} created (status=running)")

    routing = config_dict["model"]["routing"]
    client = model_client.OpenRouterModelClient(
        api_key=api_key,
        model=config_dict["model"]["name"],
        pdf_engine=config_dict["document"]["pdf_engine"],
        provider_order=routing["provider_order"],
        allow_fallbacks=routing["allow_fallbacks"],
    )
    runner = conversation.StatefulConversationRunner(conn, client, run_id)

    try:
        runner.run(prompts, pdf_path)
    except Exception as exc:
        conn.execute(
            "UPDATE ai_assessment_run SET status = ?, completed_at = ?, error_message = ? WHERE run_id = ?",
            ("failed", _now(), str(exc), run_id),
        )
        conn.commit()
        print(f"Run {run_id} FAILED: {exc}")
        raise
    else:
        conn.execute(
            "UPDATE ai_assessment_run SET status = ?, completed_at = ? WHERE run_id = ?",
            ("completed", _now(), run_id),
        )
        conn.commit()
        print(f"Run {run_id} completed")

    print_steps(conn, run_id)
    conn.close()


def print_steps(conn, run_id):
    rows = conn.execute(
        "SELECT step_number, step_name, status, rendered_prompt, raw_response, usage_json, error_message "
        "FROM prompt_step_result WHERE run_id = ? ORDER BY step_number",
        (run_id,),
    ).fetchall()

    print()
    print(f"=== {len(rows)} PromptStepResult records for run {run_id} ===")
    for row in rows:
        print(f"step {row['step_number']:>2} [{row['step_name']:<15}] status={row['status']} "
              f"prompt_chars={len(row['rendered_prompt'])} "
              f"response_chars={len(row['raw_response']) if row['raw_response'] else 0} "
              f"usage={row['usage_json']}")
        if row["error_message"]:
            print(f"         error: {row['error_message']}")


if __name__ == "__main__":
    main()
