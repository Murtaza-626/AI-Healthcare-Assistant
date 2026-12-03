"""
init_db.py
Creates every table of the ER diagram in PostgreSQL.

Run once after configuring .env:   python init_db.py
"""
import models  # noqa: F401  - imported so every model registers on Base.metadata
from database import Base, get_engine


def init_tables():
    print("Tables found in the Python code:", list(Base.metadata.tables.keys()))
    print("Connecting to PostgreSQL and creating tables according to the ER diagram...")
    # create_all resolves ForeignKeys and builds the tables in dependency order:
    # doctors -> patients -> consultations -> lab_reports, predictions
    Base.metadata.create_all(bind=get_engine())
    print("All tables created successfully.")


if __name__ == "__main__":
    init_tables()
