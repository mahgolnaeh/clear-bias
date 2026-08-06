"""Step C -- apply TaneriResultResolver's output to the 14 existing
AIResult rows, in place.

No LLM call. Reads prompt_step_result (steps 3-9) and ai_assessment_run,
neither of which is modified. Writes only ai_result, only by UPDATE (all
14 rows already exist, so this never inserts). Idempotent: running it
twice recomputes and re-writes the same values from the same frozen
inputs, and leaves the same 14 rows.
"""

import json
import pathlib
import sys

from dotenv import dotenv_values

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from clear_bias.pipeline.result_resolver import TaneriResultResolver  # noqa: E402
from clear_bias.storage import database  # noqa: E402

INTERPRETATION_VERSION = "taneri_sequential_resolution_v1"


def ensure_interpretation_version_column(conn):
    columns = {row["name"] for row in conn.execute("PRAGMA table_info(ai_result)")}
    if "interpretation_version" in columns:
        print("ai_result.interpretation_version already present, no schema change")
        return
    conn.execute("ALTER TABLE ai_result ADD COLUMN interpretation_version TEXT")
    conn.commit()
    print("Added ai_result.interpretation_version column")


def load_step_responses(conn, run_id):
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


def main():
    env = dotenv_values(ROOT / ".env")
    db_path = ROOT / env["CLEAR_BIAS_DATABASE_PATH"]
    conn = database.connect(db_path)

    ensure_interpretation_version_column(conn)

    resolver = TaneriResultResolver()
    updated = 0

    for run_id in range(1, 15):
        existing = conn.execute(
            "SELECT ai_result_id FROM ai_result WHERE run_id = ?", (run_id,)
        ).fetchone()
        if existing is None:
            print(f"run {run_id}: no existing AIResult row -- skipped (this step only updates existing rows)")
            continue

        step_responses = load_step_responses(conn, run_id)
        result = resolver.resolve(step_responses)

        conn.execute(
            "UPDATE ai_result SET "
            "d1=?, d2=?, d3=?, d4=?, d5=?, overall=?, direction_of_bias=?, "
            "selected_effect_of_interest=?, parse_status=?, parser_notes=?, "
            "interpretation_version=? "
            "WHERE run_id=?",
            (
                result["d1"], result["d2"], result["d3"], result["d4"], result["d5"],
                result["overall"], result["direction_of_bias"],
                result["selected_effect_of_interest"], result["parse_status"],
                result["resolution_notes"], INTERPRETATION_VERSION,
                run_id,
            ),
        )
        updated += 1
        print(f"run {run_id}: updated ai_result_id={existing['ai_result_id']} parse_status={result['parse_status']}")

    conn.commit()

    total = conn.execute("SELECT COUNT(*) FROM ai_result").fetchone()[0]
    print(f"\n{updated} ai_result rows updated in place")
    print(f"ai_result row count: {total} (must stay 14)")

    conn.close()


if __name__ == "__main__":
    main()
