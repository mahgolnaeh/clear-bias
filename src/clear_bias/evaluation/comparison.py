"""Clear-BIAS runs measured against the human judgments, next to the
historical Taneri ChatGPT numbers -- shared by scripts/run_metrics.py and
the Streamlit app (src/clear_bias/app/main.py) so neither duplicates the
SQL, the CSV-matching key, or the metric computation.

No model calls, no database writes.
"""

import math
import warnings

from . import metrics

RUN_QUERY = """
SELECT
    ac.assessment_case_id,
    t.canonical_label AS study_label,
    at.outcome,
    r.external_id AS review_external_id,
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
JOIN review r ON r.review_id = rt.review_id
LEFT JOIN human_gold_assessment hg ON hg.assessment_case_id = ac.assessment_case_id
JOIN ai_result air ON air.run_id = run.run_id
WHERE run.status = 'completed'
  AND run.run_id = (
      SELECT MAX(later.run_id) FROM ai_assessment_run later
      WHERE later.assessment_case_id = run.assessment_case_id AND later.status = 'completed'
  )
ORDER BY ac.assessment_case_id
"""


def load_matched_runs(conn):
    """The most recent completed, parsed Clear-BIAS run per case, each
    with its human gold row. A case can have more than one completed run
    (the app's "run it anyway" path) -- only the most recent one (highest
    run_id, i.e. the latest attempt) counts, so a re-run case is never
    counted twice in the metric denominator."""
    return conn.execute(RUN_QUERY).fetchall()


def build_csv_lookup(rows):
    """Keyed by the review's Cochrane external_id (the CSV's own
    "review_id" column), not a folder/sheet name derived from a document
    path -- that assumption only held for the Taneri dataset's one
    review-per-folder layout and would not generalize to another dataset.
    """
    return {(row["review_id"], row["study_label"], row["outcome"]): row for row in rows}


def csv_row_for(matched_run_row, csv_lookup):
    key = (matched_run_row["review_external_id"], matched_run_row["study_label"], matched_run_row["outcome"])
    return csv_lookup.get(key)


def compute_clear_bias_metrics(matched_runs):
    """Per domain: {"n": sample size actually used, "metrics": ... or None}.

    n is the count of cases where both a human and an AI judgment are a
    valid label for that specific domain -- it is computed independently
    per domain, not copied from one global completed-run count, since a
    partial parse can leave some domains unresolved while others resolve.
    """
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


def case_counts(conn):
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
    return {
        "eligible": eligible,
        "cases_with_run": cases_with_run,
        "completed_runs": completed_runs,
        "failed_runs": failed_runs,
        "parse_failures": parse_failures,
        "not_yet_run": not_yet_run,
    }
