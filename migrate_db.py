"""
migrate_db.py
Adds the columns introduced after the tables were first created.

init_db.py only creates tables that do not exist yet, so it cannot add a column
to a table that is already there. Run this once on an existing database:

    python migrate_db.py

Every statement uses IF NOT EXISTS, so running it twice is harmless. A brand new
database needs only init_db.py.
"""
from sqlalchemy import text

from database import get_engine

STATEMENTS = [
    # The Urdu patient summary was generated but had nowhere to be stored
    "ALTER TABLE predictions ADD COLUMN IF NOT EXISTS patient_urdu_summary TEXT",
    # Keeps what Gemini returned beside the values the doctor corrected
    "ALTER TABLE lab_reports ADD COLUMN IF NOT EXISTS raw_ocr_data JSONB",
    # Table 4.9 requires the doctor to confirm the values before they are stored
    "ALTER TABLE lab_reports ADD COLUMN IF NOT EXISTS verified_by_doctor BOOLEAN NOT NULL DEFAULT FALSE",
    "ALTER TABLE lab_reports ADD COLUMN IF NOT EXISTS verified_at TIMESTAMP",
]


def migrate():
    engine = get_engine()
    with engine.begin() as connection:
        for statement in STATEMENTS:
            print("Running:", statement)
            connection.execute(text(statement))
    print("Migration finished. The database now matches models.py.")


if __name__ == "__main__":
    migrate()
