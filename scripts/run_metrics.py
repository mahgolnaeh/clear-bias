"""Stage 6 -- Clear-BIAS runs measured against the human judgments, next
to the historical Taneri ChatGPT numbers from Stage 3.

Reads completed AIResult records and their HumanGoldAssessment records
from SQLite, and the historical taneri_gpt_* judgments from
taneri_cases.csv (never imported into SQLite). No model calls, no
database writes.
"""

import math
import pathlib
import sys
import warnings

from dotenv import dotenv_values

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from clear_bias.evaluation import historical, metrics  # noqa: E402
from clear_bias.storage import database  # noqa: E402

CSV_PATH = ROOT / "data" / "datasets" / "taneri" / "processed" / "taneri_cases.csv"

RUN_QUERY = """
SELECT
    ac.assessment_case_id,
    t.canonical_label AS study_label,
    at.outcome,
    d.relative_path,
    run.run_id,
    hg.d1 AS gold_d1, hg.d2 AS gold_d2, hg.d3 AS gold_d3,
    hg.d4 AS gold_d4, hg.d5 AS gold_d5, hg.overall AS gold_overall,
    air.d1 AS ai_d1, air.d2 AS ai_d2, air.d3 AS ai_d3,
    air.d4 AS ai_d4, air.d5 AS ai_d5, air.overall AS ai_overall,
    air.parse_status, air.parser_notes
FROM ai_assessment_run run
JOIN assessment_case ac ON ac.assessment_case_id = run.assessment_case_id
JOIN assessment_target at ON at.assessment_target_id = ac.assessment_target_id
JOIN review_trial rt ON rt.review_trial_id = at.review_trial_id
JOIN trial t ON t.trial_id = rt.trial_id
JOIN document d ON d.document_id = run.document_id
LEFT JOIN human_gold_assessment hg ON hg.assessment_case_id = ac.assessment_case_id
JOIN ai_result air ON air.run_id = run.run_id
WHERE run.status = 'completed'
ORDER BY ac.assessment_case_id
"""


def review_sheet_of(relative_path):
    return relative_path.split("/")[0]


def build_csv_lookup(rows):
    return {(row["review_sheet"], row["study_label"], row["outcome"]): row for row in rows}


def load_matched_runs(conn):
    """Completed, parsed Clear-BIAS runs, each with its human gold row."""
    return conn.execute(RUN_QUERY).fetchall()


def compute_clear_bias_metrics(matched_runs):
    results = {}
    for domain in metrics.DOMAINS:
        gold_key = f"gold_{domain}"
        ai_key = f"ai_{domain}"
        pairs = [
            (row[gold_key], row[ai_key])
            for row in matched_runs
            if row[gold_key] in metrics.LABELS and row[ai_key] in metrics.LABELS
        ]
        if not pairs:
            results[domain] = {"n": 0, "metrics": None}
            continue
        reference = [p[0] for p in pairs]
        predicted = [p[1] for p in pairs]
        # A small n can make quadratic weighted kappa a 0/0 division (see
        # format_kappa below, which turns the resulting NaN into "N/A").
        # That is expected here, not a bug, so the warning is suppressed.
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)
            domain_metrics = metrics.compute_metrics(reference, predicted)
        results[domain] = {"n": len(pairs), "metrics": domain_metrics}
    return results


def format_kappa(kappa, n):
    if kappa is None or (isinstance(kappa, float) and math.isnan(kappa)):
        return f"N/A (undefined for n={n})"
    return f"{kappa:.4f}"


def format_rate(value, reason):
    return f"N/A ({reason})" if value is None else f"{value:.4f}"


def print_domain_metrics(domain, result, n, predicted_label):
    print(f"--- {domain.upper()} (n={n}) ---")
    if result is None:
        print("N/A (no completed, parsed case has both a human and an AI judgment for this domain)")
        print()
        return
    print(f"kappa (quadratic weighted): {format_kappa(result['kappa'], n)}")
    print(f"accuracy: {result['accuracy']:.4f}")
    print(f"confusion matrix (rows=human, cols={predicted_label}; order low/some_concerns/high):")
    for row in result["confusion_matrix"]:
        print(" ", row)
    print("one-vs-rest per class:")
    for label, stats in result["per_class"].items():
        sens = format_rate(stats["sensitivity"], "no actual-positive cases for this class")
        spec = format_rate(stats["specificity"], "no actual-negative cases for this class")
        ppv = format_rate(stats["ppv"], "model never predicted this class")
        npv = format_rate(stats["npv"], "model always predicted this class")
        print(f"  {label}: sensitivity={sens} specificity={spec} ppv={ppv} npv={npv}")
    print()


def print_per_case_table(matched_runs, csv_lookup):
    print("=== Per-case comparison: Human Cochrane | Taneri ChatGPT | Clear-BIAS ===")
    for row in matched_runs:
        key = (review_sheet_of(row["relative_path"]), row["study_label"], row["outcome"])
        csv_row = csv_lookup.get(key)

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
    eligible = conn.execute(
        "SELECT COUNT(*) FROM assessment_case WHERE status = 'ready'"
    ).fetchone()[0]
    cases_with_run = conn.execute(
        "SELECT COUNT(DISTINCT assessment_case_id) FROM ai_assessment_run"
    ).fetchone()[0]
    completed_runs = conn.execute(
        "SELECT COUNT(*) FROM ai_assessment_run WHERE status = 'completed'"
    ).fetchone()[0]
    failed_runs = conn.execute(
        "SELECT COUNT(*) FROM ai_assessment_run WHERE status = 'failed'"
    ).fetchone()[0]
    parse_failures = conn.execute(
        "SELECT COUNT(*) FROM ai_result WHERE parse_status = 'failed'"
    ).fetchone()[0]
    not_yet_run = conn.execute(
        "SELECT COUNT(*) FROM assessment_case "
        "WHERE status = 'ready' AND assessment_case_id NOT IN "
        "(SELECT assessment_case_id FROM ai_assessment_run)"
    ).fetchone()[0]

    print("=== Case counts ===")
    print(f"eligible cases:             {eligible}")
    print(f"cases with a run:           {cases_with_run}")
    print(f"completed runs:             {completed_runs}")
    print(f"failed runs:                {failed_runs}")
    print(f"parse failures:             {parse_failures}")
    print(f"not-yet-run eligible cases: {not_yet_run}")
    print(f"(check: cases with a run + not-yet-run eligible = {cases_with_run + not_yet_run}, "
          f"eligible = {eligible})")
    print()


def main():
    env = dotenv_values(ROOT / ".env")
    db_path = ROOT / env["CLEAR_BIAS_DATABASE_PATH"]
    conn = database.connect(db_path)

    csv_rows = historical.load_rows(CSV_PATH)
    csv_lookup = build_csv_lookup(csv_rows)

    matched_runs = load_matched_runs(conn)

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
    clear_bias_results = compute_clear_bias_metrics(matched_runs)
    for domain, entry in clear_bias_results.items():
        print_domain_metrics(domain, entry["metrics"], entry["n"], "clear_bias")

    conn.close()


if __name__ == "__main__":
    main()
