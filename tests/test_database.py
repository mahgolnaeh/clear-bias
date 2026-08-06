import sqlite3

import pytest

from clear_bias.storage import database


def test_foreign_keys_pragma_is_enabled(tmp_path):
    conn = database.connect(tmp_path / "test.db")
    try:
        assert conn.execute("PRAGMA foreign_keys").fetchone()[0] == 1
    finally:
        conn.close()


def test_invalid_foreign_key_raises_integrity_error(tmp_path):
    conn = database.connect(tmp_path / "test.db")
    database.init_schema(conn)
    try:
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                "INSERT INTO review_trial (review_id, trial_id, study_label_in_review, mapping_status) "
                "VALUES (?, ?, ?, ?)",
                (999, 999, "does not exist", "confirmed"),
            )
    finally:
        conn.close()
