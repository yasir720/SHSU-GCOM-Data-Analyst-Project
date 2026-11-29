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

# Top-level folder for everything the pipeline exports.
EXPORT_DIR = PROJECT_ROOT / "exports"

# CSV export of every table, for anyone who wants the clean data in another tool.
CSV_EXPORT_DIR = EXPORT_DIR / "cleaned_csv"

# Output of each saved query, one text file per query.
QUERY_RESULTS_DIR = EXPORT_DIR / "query_results"

# Files with individual applicant identifiers and risk scores. Kept out of git (see .gitignore),
# so they only exist on the machine that ran the notebook. Share with authorized advisors only.
RESTRICTED_EXPORT_DIR = EXPORT_DIR / "restricted"

# Charts saved by analysis.ipynb, for the slides.
FIGURE_DIR = PROJECT_ROOT / "figures"
