"""Stage 6 -- Clear-BIAS runs measured against the human judgments, next
to the historical Taneri ChatGPT numbers from Stage 3.

Reads completed AIResult records and their HumanGoldAssessment records
from SQLite, and the historical taneri_gpt_* judgments from
taneri_cases.csv (never imported into SQLite). No model calls, no
database writes.
"""

import pathlib
import sys

from dotenv import dotenv_values

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from clear_bias.evaluation import comparison, historical, metrics  # noqa: E402
from clear_bias.storage import database  # noqa: E402

CSV_PATH = ROOT / "data" / "datasets" / "taneri" / "processed" / "taneri_cases.csv"


def print_domain_metrics(domain, result, n, predicted_label):
    print(f"--- {domain.upper()} (n={n}) ---")
    if result is None:
        print("N/A (no completed, parsed case has both a human and an AI judgment for this domain)")
        print()
        return
    print(f"kappa (quadratic weighted): {comparison.format_kappa(result['kappa'], n)}")
    print(f"accuracy: {result['accuracy']:.4f}")
    print(f"confusion matrix (rows=human, cols={predicted_label}; order low/some_concerns/high):")
    for row in result["confusion_matrix"]:
        print(" ", row)
    print("one-vs-rest per class:")
    for label, stats in result["per_class"].items():
        sens = comparison.format_rate(stats["sensitivity"], "no actual-positive cases for this class")
        spec = comparison.format_rate(stats["specificity"], "no actual-negative cases for this class")
        ppv = comparison.format_rate(stats["ppv"], "model never predicted this class")
        npv = comparison.format_rate(stats["npv"], "model always predicted this class")
        print(f"  {label}: sensitivity={sens} specificity={spec} ppv={ppv} npv={npv}")
    print()


def print_per_case_table(matched_runs, csv_lookup):
    print("=== Per-case comparison: Human Cochrane | Taneri ChatGPT | Clear-BIAS ===")
    for row in matched_runs:
        csv_row = comparison.csv_row_for(row, csv_lookup)

        print(f"case {row['assessment_case_id']} ({row['study_label']} / {row['outcome']}) "
              f"run {row['run_id']}, parse_status={row['parse_status']}")
        if row["parser_notes"]:
            print(f"  parser_notes: {row['parser_notes']}")
        if csv_row is None:
            print("  Taneri ChatGPT: N/A (no matching row in taneri_cases.csv)")

        print(f"  {'domain':<10}{'human':<16}{'taneri_gpt':<16}{'clear_bias':<16}")
        for domain in metrics.DOMAINS:
            human = row[f"gold_{domain}"] or "-"
            ai = row[f"ai_{domain}"] or "-"
            taneri_gpt = csv_row[f"taneri_gpt_{domain}"] if csv_row else "-"
            print(f"  {domain:<10}{human:<16}{taneri_gpt:<16}{ai:<16}")
        print()


def print_counts(conn):
    counts = comparison.case_counts(conn)
    print("=== Case counts ===")
    print(f"eligible cases:             {counts['eligible']}")
    print(f"cases with a run:           {counts['cases_with_run']}")
    print(f"completed runs:             {counts['completed_runs']}")
    print(f"failed runs:                {counts['failed_runs']}")
    print(f"parse failures:             {counts['parse_failures']}")
    print(f"not-yet-run eligible cases: {counts['not_yet_run']}")
    print(f"(check: cases with a run + not-yet-run eligible = "
          f"{counts['cases_with_run'] + counts['not_yet_run']}, eligible = {counts['eligible']})")
    print()


def main():
    env = dotenv_values(ROOT / ".env")
    db_path = ROOT / env["CLEAR_BIAS_DATABASE_PATH"]
    conn = database.connect(db_path)

    csv_rows = historical.load_rows(CSV_PATH)
    csv_lookup = comparison.build_csv_lookup(csv_rows)

    matched_runs = comparison.load_matched_runs(conn)

    print_counts(conn)
    print_per_case_table(matched_runs, csv_lookup)

    print(f"=== Historical: Taneri ChatGPT vs. Human Cochrane (all {len(csv_rows)} CSV cases) ===")
    historical_results = historical.compute_historical_metrics(csv_rows)
    for domain, result in historical_results.items():
        print_domain_metrics(domain, result, len(csv_rows), "taneri_gpt")
    print()

    print(f"=== Clear-BIAS vs. Human Cochrane (n={len(matched_runs)} completed, parsed run"
          f"{'s' if len(matched_runs) != 1 else ''} -- PILOT RESULT, not a dataset-level "
          f"performance conclusion) ===")
    clear_bias_results = comparison.compute_clear_bias_metrics(matched_runs)
    for domain, entry in clear_bias_results.items():
        print_domain_metrics(domain, entry["metrics"], entry["n"], "clear_bias")

    conn.close()


if __name__ == "__main__":
    main()
