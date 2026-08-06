"""Read-only dry-run of TaneriResultResolver over all 14 completed runs.

No database writes. Reads prompt_step_result.raw_response for steps 3-9
of every run and prints the resolved value and source for each field,
matching the format of the Task 2 design's simulation exactly.
"""

import json
import pathlib
import sys

from dotenv import dotenv_values

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from clear_bias.pipeline.result_resolver import TaneriResultResolver  # noqa: E402
from clear_bias.storage import database  # noqa: E402

STEP_NUMBERS = (3, 4, 5, 6, 7, 8, 9)
FIELDS = ("d1", "d2", "d3", "d4", "d5", "overall", "direction_of_bias", "selected_effect_of_interest")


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

    resolver = TaneriResultResolver()
    status_counts = {"success": 0, "partial": 0, "failed": 0}
    resolution_counts = {"from_p9": 0, "from_earlier": 0, "revised": 0, "null": 0}
    ambiguous_count = 0

    print("=== Per-run resolved values ===")
    for run_id in range(1, 15):
        step_responses = load_step_responses(conn, run_id)
        result = resolver.resolve(step_responses)
        status_counts[result["parse_status"]] += 1

        print(f"\n--- run {run_id} [{result['parse_status']}] ---")
        for field in FIELDS:
            note = result["field_notes"][field]
            print(f"  {field:<24} = {str(result[field]):<16} | {note}")

        for field in ("d1", "d2", "d3", "d4", "d5", "overall", "direction_of_bias"):
            note = result["field_notes"][field]
            if result[field] is None:
                resolution_counts["null"] += 1
            elif "revised" in note:
                resolution_counts["revised"] += 1
            elif "confirmed at prompt 9" in note or "stated at prompt 9 only" in note or "resolved by prompt 9" in note:
                resolution_counts["from_p9"] += 1
            elif "not restated" in note:
                resolution_counts["from_earlier"] += 1
            if "ambiguous" in note:
                ambiguous_count += 1

    print("\n\n=== parse_status counts ===")
    print(status_counts)

    print("\n=== resolution counts (over 7 fields x 14 runs = 98 slots) ===")
    print(resolution_counts)
    print("ambiguous-then-resolved-by-prompt-9 (subset of from_p9):", ambiguous_count)
    print("sum:", sum(resolution_counts.values()))

    conn.close()


if __name__ == "__main__":
    main()
