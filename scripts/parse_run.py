"""Stage 5 -- parse the Prompt 9 response of a run into one AIResult.

Re-running for the same run_id updates the existing AIResult in place
(UNIQUE(run_id) is never violated). Reads HumanGoldAssessment only after
parsing is done, and only to print the side-by-side comparison.
"""

import argparse
import json
import pathlib
import sys

from dotenv import dotenv_values

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from clear_bias.pipeline import parser as prompt9_parser  # noqa: E402
from clear_bias.storage import database  # noqa: E402

DEFAULT_RUN_ID = 1
DOMAINS = ("d1", "d2", "d3", "d4", "d5", "overall")


def load_step9(conn, run_id):
    return conn.execute(
        "SELECT raw_response, status FROM prompt_step_result WHERE run_id = ? AND step_number = 9",
        (run_id,),
    ).fetchone()


def upsert_ai_result(conn, run_id, parsed):
    existing = conn.execute(
        "SELECT ai_result_id FROM ai_result WHERE run_id = ?", (run_id,)
    ).fetchone()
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


def print_comparison(conn, run_id, ai_result_id):
    run = conn.execute(
        "SELECT assessment_case_id FROM ai_assessment_run WHERE run_id = ?", (run_id,)
    ).fetchone()
    gold = conn.execute(
        "SELECT d1, d2, d3, d4, d5, overall FROM human_gold_assessment WHERE assessment_case_id = ?",
        (run["assessment_case_id"],),
    ).fetchone()
    ai = conn.execute(
        "SELECT d1, d2, d3, d4, d5, overall, parse_status, parser_notes FROM ai_result WHERE ai_result_id = ?",
        (ai_result_id,),
    ).fetchone()

    print(f"AIResult {ai_result_id} for run {run_id}: parse_status={ai['parse_status']}")
    if ai["parser_notes"]:
        print(f"  parser_notes: {ai['parser_notes']}")
    print()
    print(f"{'domain':<10}{'human_gold':<16}{'ai_result':<16}")
    for domain in DOMAINS:
        print(f"{domain:<10}{(gold[domain] or '-'):<16}{(ai[domain] or '-'):<16}")


def main():
    arg_parser = argparse.ArgumentParser()
    arg_parser.add_argument("run_id", nargs="?", type=int, default=DEFAULT_RUN_ID)
    args = arg_parser.parse_args()

    env = dotenv_values(ROOT / ".env")
    db_path = ROOT / env["CLEAR_BIAS_DATABASE_PATH"]
    conn = database.connect(db_path)

    step9 = load_step9(conn, args.run_id)
    if step9 is None or step9["status"] != "completed":
        print(f"Run {args.run_id} has no completed Prompt 9 step. No AIResult produced.")
        conn.close()
        return

    response_json = json.loads(step9["raw_response"])
    parsed = prompt9_parser.parse_prompt9_response(response_json)

    ai_result_id = upsert_ai_result(conn, args.run_id, parsed)
    print_comparison(conn, args.run_id, ai_result_id)
    conn.close()


if __name__ == "__main__":
    main()
