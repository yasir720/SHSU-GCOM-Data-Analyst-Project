# Decisions made:
    # Every file path used by the pipeline is defined here, in one place.
    # All paths are built from the project root, so the pipeline works from any folder.

from pathlib import Path

# Top-level project folder (one level above src/).
PROJECT_ROOT = Path(__file__).resolve().parents[1]


# Data ---------------------------------------------------------------------------------

# Raw CSV files. These are read only and never modified.
RAW_DIR = PROJECT_ROOT / "data" / "raw"

# SQLite database built from the cleaned tables. Rebuilt on every run.
DB_PATH = PROJECT_ROOT / "data" / "processed" / "gcom.db"


# SQL ----------------------------------------------------------------------------------

SQL_DIR = PROJECT_ROOT / "sql"

# Table and view definitions for the database.
SCHEMA_PATH = SQL_DIR / "schema.sql"

# Saved queries, run by name with database.run_query().
QUERY_DIR = SQL_DIR / "queries"


# Outputs ------------------------------------------------------------------------------

# CSV exports for the Power BI dashboard.
EXPORT_DIR = PROJECT_ROOT / "exports"
