# Decisions made:
    # Everything is rebuilt from the raw CSV files on every run.
    # Steps run in order: clean the data, build the SQLite database, export CSVs for the dashboard,
    # then run the saved queries.
    # Query notes in sql/queries/ are written by hand. If a query's output changes, the run says so.
    # Run from the project folder with: python3 run_pipeline.py

from src import config
from src.cleaning import clean_all
from src.database import build_database, export_for_dashboard, export_query_results, row_counts


# Pipeline entry point -------------------------------------------------------------

def main() -> None:
    # Run every step, then print the cleaning log, the row counts and any changed query results.
    tables, log = clean_all(config.RAW_DIR)
    build_database(tables, log, config.DB_PATH)
    export_for_dashboard(config.DB_PATH, config.CSV_EXPORT_DIR)
    changed = export_query_results(config.DB_PATH, config.QUERY_RESULTS_DIR)

    print("Cleaning log")
    print(log.to_frame().to_string(index=False))

    print(f"\nDatabase: {config.DB_PATH.relative_to(config.PROJECT_ROOT)}")
    for table, count in row_counts(config.DB_PATH).items():
        print(f"  {table:<18}{count:>6,} rows")

    print(f"Exports:  {config.CSV_EXPORT_DIR.relative_to(config.PROJECT_ROOT)}/")
    print(f"Queries:  {config.QUERY_RESULTS_DIR.relative_to(config.PROJECT_ROOT)}/")

    if changed:
        print("\nThese query results changed since the last run. Check the "
              "'What the output shows' notes in each .sql file:")
        for name in changed:
            print(f"  sql/queries/{name}.sql")


if __name__ == "__main__":
    main()
