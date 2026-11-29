# Decisions made:
    # Everything is rebuilt from the raw CSV files on every run.
    # Steps run in order: clean the data, build the SQLite database, export CSVs for the dashboard.
    # Run from the project folder with: python run_pipeline.py

from contextlib import closing

from src import config
from src.cleaning import clean_all
from src.database import LOAD_ORDER, build_database, connect, export_for_dashboard


# Pipeline entry point -------------------------------------------------------------

def main() -> None:
    # Run every step, then print the cleaning log and the row count for each table.
    tables, log = clean_all(config.RAW_DIR)
    build_database(tables, log, config.DB_PATH)
    export_for_dashboard(config.DB_PATH, config.EXPORT_DIR)

    print("Cleaning log")
    print(log.to_frame().to_string(index=False))

    print(f"\nDatabase: {config.DB_PATH.relative_to(config.PROJECT_ROOT)}")
    with closing(connect(config.DB_PATH)) as conn:
        # Tables come from LOAD_ORDER in database.py, so a new table is picked up automatically.
        for table in [*LOAD_ORDER, "analysis_dataset"]:
            (count,) = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()
            print(f"  {table:<18}{count:>6,} rows")
    print(f"Exports:  {config.EXPORT_DIR.relative_to(config.PROJECT_ROOT)}/")


if __name__ == "__main__":
    main()
