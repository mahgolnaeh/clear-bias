"""Tests for evaluation/comparison.py's run-selection SQL: a case with
more than one completed run must be counted once, using the most recent
run's values, so a re-run case (the app's "run it anyway" path) never
inflates the metric denominator.
"""

from clear_bias.storage import database
from clear_bias.evaluation import comparison


def _make_conn(tmp_path):
    conn = database.connect(tmp_path / "test.db")
    database.init_schema(conn)
    return conn


def _insert_case(conn):
    conn.execute("INSERT INTO review (review_id, external_id, title) VALUES (1, 'CD000001', 'Test review')")
    conn.execute("INSERT INTO trial (trial_id, canonical_label) VALUES (1, 'Smith 2020')")
    conn.execute(
        "INSERT INTO review_trial (review_trial_id, review_id, trial_id, study_label_in_review, mapping_status) "
        "VALUES (1, 1, 1, 'Smith 2020', 'confirmed')"
    )
    conn.execute(
        "INSERT INTO assessment_target (assessment_target_id, review_trial_id, outcome) "
        "VALUES (1, 1, 'Test outcome')"
    )
    conn.execute(
        "INSERT INTO assessment_case (assessment_case_id, assessment_target_id, status, source_dataset) "
        "VALUES (1, 1, 'ready', 'test')"
    )
    conn.execute(
        "INSERT INTO document (document_id, trial_id, document_type, relative_path, availability_status) "
        "VALUES (1, 1, 'main_report', 'Test/Smith 2020.pdf', 'available')"
    )
    conn.execute(
        "INSERT INTO case_document (case_document_id, assessment_case_id, document_id, role) "
        "VALUES (1, 1, 1, 'primary_evidence')"
    )
    conn.execute(
        "INSERT INTO human_gold_assessment (human_gold_id, assessment_case_id, d1, d2, d3, d4, d5, overall, source) "
        "VALUES (1, 1, 'low', 'low', 'low', 'low', 'low', 'low', 'cochrane_review')"
    )
    conn.execute(
        "INSERT INTO experiment_configuration "
        "(configuration_id, name, method_id, version, configuration_json, created_at) "
        "VALUES (1, 'test_config', 'taneri_2025', 'v1', '{}', '2026-01-01T00:00:00Z')"
    )
    conn.commit()


def _insert_completed_run(conn, run_id, d1, d2, d3, d4, d5, overall):
    conn.execute(
        "INSERT INTO ai_assessment_run "
        "(run_id, assessment_case_id, configuration_id, document_id, document_checksum, status) "
        "VALUES (?, 1, 1, 1, 'deadbeef', 'completed')",
        (run_id,),
    )
    conn.execute(
        "INSERT INTO ai_result (run_id, d1, d2, d3, d4, d5, overall, parse_status) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, 'success')",
        (run_id, d1, d2, d3, d4, d5, overall),
    )
    conn.commit()


def test_case_with_two_completed_runs_counted_once_using_the_newer_run(tmp_path):
    conn = _make_conn(tmp_path)
    _insert_case(conn)
    _insert_completed_run(conn, run_id=1, d1="high", d2="high", d3="high", d4="high", d5="high", overall="high")
    _insert_completed_run(conn, run_id=2, d1="low", d2="low", d3="low", d4="low", d5="low", overall="low")

    matched = comparison.load_matched_runs(conn)

    assert len(matched) == 1
    assert matched[0]["run_id"] == 2
    for domain in ("d1", "d2", "d3", "d4", "d5", "overall"):
        assert matched[0][f"ai_{domain}"] == "low"


def test_a_single_completed_run_is_still_returned(tmp_path):
    conn = _make_conn(tmp_path)
    _insert_case(conn)
    _insert_completed_run(conn, run_id=1, d1="low", d2="low", d3="low", d4="low", d5="low", overall="low")

    matched = comparison.load_matched_runs(conn)

    assert len(matched) == 1
    assert matched[0]["run_id"] == 1
