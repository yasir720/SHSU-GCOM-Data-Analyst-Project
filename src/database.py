# Tasks to do:
    # Create tables: counties, applicants, mcat_attempts, students, with FKs
    # Create view that joins everything into one row per person for analysis and visualization
    # Add in queries to support MCAT features


# Decisions made:
    # CSV files have been ordered counties, applicants, mcat_attempts, students.
    # This ensures that the FKs are satisfied when creating the tables.
    # The database is rebuilt from scratch on every run, so it always matches the raw files.
    # Any foreign-key violation after loading will stop the pipeline.

from __future__ import annotations

import sqlite3
from contextlib import closing
from pathlib import Path

import pandas as pd

from src import config
from src.cleaning import CleaningLog

# Parent tables are loaded first, so foreign keys resolve as rows are inserted.
LOAD_ORDER = ["counties", "applicants", "mcat_attempts", "students"]

# Tables exported to CSV. The clean tables, the analysis view and the cleaning log.
EXPORTS = [*LOAD_ORDER, "analysis_dataset", "cleaning_log"]


# Connection and inserts ---------------------------------------------------------

def connect(db_path: Path) -> sqlite3.Connection:
    # Open a connection with foreign-key checks turned on (SQLite has them off by default).
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def _to_sqlite(value):
    # Convert pandas/numpy values to types SQLite can store. Missing values become NULL.
    if pd.isna(value):
        return None
    return value.item() if hasattr(value, "item") else value


def insert_frame(conn: sqlite3.Connection, table: str, frame: pd.DataFrame) -> None:
    # Insert every row of a DataFrame into the matching table.
    columns = ", ".join(f'"{col}"' for col in frame.columns)
    placeholders = ", ".join("?" for _ in frame.columns)
    rows = [tuple(_to_sqlite(v) for v in row) for row in frame.itertuples(index=False)]
    conn.executemany(f'INSERT INTO "{table}" ({columns}) VALUES ({placeholders})', rows)


# Database build ----------------------------------------------------------------

def build_database(
    tables: dict[str, pd.DataFrame], log: CleaningLog, db_path: Path = config.DB_PATH
) -> None:
    # Create the database from scratch, load every table, then check the foreign keys.
    # Any violation raises an error.
    db_path.parent.mkdir(parents=True, exist_ok=True)
    db_path.unlink(missing_ok=True)

    with closing(connect(db_path)) as conn:
        conn.executescript(config.SCHEMA_PATH.read_text())
        for table in LOAD_ORDER:
            insert_frame(conn, table, tables[table])
        insert_frame(conn, "cleaning_log", log.to_frame())
        conn.commit()

        violations = conn.execute("PRAGMA foreign_key_check").fetchall()
        if violations:
            raise RuntimeError(f"Foreign-key violations after load: {violations[:5]}")


# Queries and exports -----------------------------------------------------------

def run_query(conn: sqlite3.Connection, name: str) -> pd.DataFrame:
    # Run a saved query from sql/queries/<name>.sql.
    sql = (config.QUERY_DIR / f"{name}.sql").read_text()
    return pd.read_sql_query(sql, conn)


def export_cleaned_csvs(db_path: Path = config.DB_PATH, export_dir: Path = config.CSV_EXPORT_DIR) -> None:
    # Write each table, the analysis view and the cleaning log to CSV, for anyone using other tools.
    export_dir.mkdir(parents=True, exist_ok=True)
    with closing(connect(db_path)) as conn:
        for name in EXPORTS:
            pd.read_sql_query(f'SELECT * FROM "{name}"', conn).to_csv(
                export_dir / f"{name}.csv", index=False
            )


def export_query_results(
    db_path: Path = config.DB_PATH, results_dir: Path = config.QUERY_RESULTS_DIR
) -> list[str]:
    # Run every saved query in sql/queries/ and write its output to its own text file.
    # Returns the queries whose output changed since the last run. The "What the output shows"
    # notes in those .sql files are written by hand, so they need checking again.
    results_dir.mkdir(parents=True, exist_ok=True)
    names = sorted(path.stem for path in config.QUERY_DIR.glob("*.sql"))
    changed = []
    with closing(connect(db_path)) as conn:
        for name in names:
            output = run_query(conn, name).to_string(index=False) + "\n"
            path = results_dir / f"{name}.txt"
            if path.exists() and path.read_text() != output:
                changed.append(name)
            path.write_text(output)

    # Remove results for queries that no longer exist, so the folder matches sql/queries/.
    for path in results_dir.glob("*.txt"):
        if path.stem not in names:
            path.unlink()
    return changed


def row_counts(db_path: Path = config.DB_PATH) -> dict[str, int]:
    # Row count for every table and view, in the order they are created in schema.sql.
    # Read from the database itself, so a new table or view is picked up automatically.
    with closing(connect(db_path)) as conn:
        names = [
            name
            for (name,) in conn.execute(
                "SELECT name FROM sqlite_master WHERE type IN ('table', 'view') "
                "AND name NOT LIKE 'sqlite_%' ORDER BY rowid"
            )
        ]
        return {
            name: conn.execute(f'SELECT COUNT(*) FROM "{name}"').fetchone()[0] for name in names
        }
