"""Stage 2 -- build the SQLite database from taneri_cases.csv."""

import pathlib
import sys

from dotenv import dotenv_values

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from clear_bias.storage import database, importer  # noqa: E402

CSV_PATH = ROOT / "data" / "datasets" / "taneri" / "processed" / "taneri_cases.csv"


def main():
    env = dotenv_values(ROOT / ".env")
    db_path = ROOT / env["CLEAR_BIAS_DATABASE_PATH"]
    document_root = ROOT / env["CLEAR_BIAS_DOCUMENT_ROOT"]

    conn = database.connect(db_path)
    database.init_schema(conn)
    importer.import_taneri(conn, CSV_PATH, document_root)
    conn.close()

    print(f"Imported {CSV_PATH} into {db_path}")


if __name__ == "__main__":
    main()
