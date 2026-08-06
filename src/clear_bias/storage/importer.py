"""Import taneri_cases.csv into the Clear-BIAS database.

One CSV row is one AssessmentCase. Each entity is looked up by a natural
key before insert, so running the import twice does not create duplicate
rows.
"""

import csv
import pathlib

from . import database

SOURCE_DATASET = "taneri"
HUMAN_GOLD_SOURCE = "cochrane_review"
DOCUMENT_TYPE = "main_report"
CASE_DOCUMENT_ROLE = "primary_evidence"


def import_taneri(conn, csv_path, document_root):
    document_root = pathlib.Path(document_root)
    with open(csv_path, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    for row in rows:
        review_id = _get_or_create_review(conn, row)
        trial_id = _get_or_create_trial(conn, row)
        review_trial_id = _get_or_create_review_trial(conn, review_id, trial_id, row)
        assessment_target_id = _get_or_create_assessment_target(conn, review_trial_id, row)

        pdf_path = document_root / row["review_sheet"] / f"{row['study_label']}.pdf"
        document_id = None
        if pdf_path.is_file():
            document_id = _get_or_create_document(conn, trial_id, pdf_path, document_root)

        status = "ready" if document_id is not None else "incomplete"
        assessment_case_id = _get_or_create_assessment_case(conn, assessment_target_id, status, row)

        if document_id is not None:
            _get_or_create_case_document(conn, assessment_case_id, document_id)

        _get_or_create_human_gold(conn, assessment_case_id, row)

    conn.commit()


def _get_or_create_review(conn, row):
    external_id = row["review_id"]
    existing = conn.execute(
        "SELECT review_id FROM review WHERE external_id = ?", (external_id,)
    ).fetchone()
    if existing:
        return existing["review_id"]
    cur = conn.execute(
        "INSERT INTO review (external_id, title, year, doi, source) VALUES (?, ?, ?, ?, ?)",
        (external_id, row["review_title"], int(row["review_year"]), row["review_doi"], SOURCE_DATASET),
    )
    return cur.lastrowid


def _get_or_create_trial(conn, row):
    canonical_label = row["study_label"]
    existing = conn.execute(
        "SELECT trial_id FROM trial WHERE canonical_label = ?", (canonical_label,)
    ).fetchone()
    if existing:
        return existing["trial_id"]
    cur = conn.execute("INSERT INTO trial (canonical_label) VALUES (?)", (canonical_label,))
    return cur.lastrowid


def _get_or_create_review_trial(conn, review_id, trial_id, row):
    existing = conn.execute(
        "SELECT review_trial_id FROM review_trial WHERE review_id = ? AND trial_id = ?",
        (review_id, trial_id),
    ).fetchone()
    if existing:
        return existing["review_trial_id"]
    cur = conn.execute(
        "INSERT INTO review_trial (review_id, trial_id, study_label_in_review, mapping_status) "
        "VALUES (?, ?, ?, ?)",
        (review_id, trial_id, row["study_label"], "confirmed"),
    )
    return cur.lastrowid


def _get_or_create_assessment_target(conn, review_trial_id, row):
    existing = conn.execute(
        "SELECT assessment_target_id FROM assessment_target WHERE review_trial_id = ? AND outcome = ?",
        (review_trial_id, row["outcome"]),
    ).fetchone()
    if existing:
        return existing["assessment_target_id"]
    cur = conn.execute(
        "INSERT INTO assessment_target (review_trial_id, outcome) VALUES (?, ?)",
        (review_trial_id, row["outcome"]),
    )
    return cur.lastrowid


def _get_or_create_document(conn, trial_id, pdf_path, document_root):
    relative_path = pdf_path.relative_to(document_root).as_posix()
    checksum = database.sha256_checksum(pdf_path)
    existing = conn.execute(
        "SELECT document_id FROM document WHERE relative_path = ?", (relative_path,)
    ).fetchone()
    if existing:
        conn.execute(
            "UPDATE document SET checksum = ? WHERE document_id = ?",
            (checksum, existing["document_id"]),
        )
        return existing["document_id"]
    cur = conn.execute(
        "INSERT INTO document (trial_id, document_type, relative_path, checksum, availability_status) "
        "VALUES (?, ?, ?, ?, ?)",
        (trial_id, DOCUMENT_TYPE, relative_path, checksum, "available"),
    )
    return cur.lastrowid


def _get_or_create_assessment_case(conn, assessment_target_id, status, row):
    existing = conn.execute(
        "SELECT assessment_case_id FROM assessment_case WHERE assessment_target_id = ?",
        (assessment_target_id,),
    ).fetchone()
    if existing:
        conn.execute(
            "UPDATE assessment_case SET status = ? WHERE assessment_case_id = ?",
            (status, existing["assessment_case_id"]),
        )
        return existing["assessment_case_id"]
    cur = conn.execute(
        "INSERT INTO assessment_case (assessment_target_id, status, source_dataset, source_record_id) "
        "VALUES (?, ?, ?, ?)",
        (assessment_target_id, status, SOURCE_DATASET, row["source_row"]),
    )
    return cur.lastrowid


def _get_or_create_case_document(conn, assessment_case_id, document_id):
    existing = conn.execute(
        "SELECT case_document_id FROM case_document WHERE assessment_case_id = ? AND document_id = ?",
        (assessment_case_id, document_id),
    ).fetchone()
    if existing:
        return existing["case_document_id"]
    cur = conn.execute(
        "INSERT INTO case_document (assessment_case_id, document_id, role) VALUES (?, ?, ?)",
        (assessment_case_id, document_id, CASE_DOCUMENT_ROLE),
    )
    return cur.lastrowid


def _get_or_create_human_gold(conn, assessment_case_id, row):
    existing = conn.execute(
        "SELECT human_gold_id FROM human_gold_assessment WHERE assessment_case_id = ?",
        (assessment_case_id,),
    ).fetchone()
    if existing:
        return existing["human_gold_id"]
    cur = conn.execute(
        "INSERT INTO human_gold_assessment "
        "(assessment_case_id, d1, d2, d3, d4, d5, overall, source, source_record_id) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            assessment_case_id,
            row["d1"],
            row["d2"],
            row["d3"],
            row["d4"],
            row["d5"],
            row["overall"],
            HUMAN_GOLD_SOURCE,
            row["source_row"],
        ),
    )
    return cur.lastrowid
