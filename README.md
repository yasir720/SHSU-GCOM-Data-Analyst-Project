# SHSU-GCOM-Data-Analyst-Project
Using applicant data to predict success in medical school.

## Getting started

### Requirements
- Python 3.11 or newer
- The packages listed in `requirements.txt`

### Setup
Clone the repository and move into the project folder:

```
git clone https://github.com/yasir720/SHSU-GCOM-Data-Analyst-Project.git
cd SHSU-GCOM-Data-Analyst-Project
```

Create a virtual environment (optional, but recommended) and install the requirements:

```
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### Run the pipeline
From the project folder:

```
python3 run_pipeline.py
```

This rebuilds everything from the raw CSV files in `data/raw/` (which are never modified):

1. Cleans the raw data and records every fix in a cleaning log.
2. Builds the SQLite database at `data/processed/gcom.db`.
3. Exports every clean table to CSV in `exports/cleaned_csv/`.
4. Runs every saved query in `sql/queries/` and writes each result to `exports/query_results/`.

When it finishes, it prints the cleaning log and the row count for each table and view.

Each `.sql` file has a "What the output shows" section written by hand from the current results. If a query's output changes, the pipeline lists that query at the end of the run so its notes can be checked and updated.

### Outputs

| Location | Contents |
|---|---|
| `data/processed/gcom.db` | SQLite database with the clean tables, the analysis dataset and the cleaning log |
| `exports/cleaned_csv/` | One CSV per table, for use in other tools such as Excel |
| `exports/cleaned_csv/cleaning_log.csv` | Each data-quality issue found, the fix applied and the number of rows affected |
| `exports/query_results/` | Output of each saved query in `sql/queries/`, one text file per query |

To view a table in the database from the terminal:

```
sqlite3 -header -column data/processed/gcom.db "SELECT * FROM cleaning_log;"
```

### Open the dashboard
After running the pipeline, start the dashboard from the project folder:

```
streamlit run dashboard.py
```

It opens in your browser and has four tabs:

- **MCAT and graduation:** which MCAT measures separate graduates from non-graduates, and graduation rate by score improvement, number of attempts and first-attempt score.
- **Admissions:** admission rate by best MCAT score, and how the current applicant pool compares with previous ones.
- **Background and location:** admission and graduation rates for rural and service-area groups, MCAT results by background, and outcomes by county.
- **Data quality:** the cleaning log.

Filters in the sidebar narrow every chart to a background, location or county. Each chart comes from a saved query in `sql/queries/`, so the dashboard always matches the query results. Every chart has a "View data" table with the exact numbers.

### If the pipeline stops with an error
The pipeline stops on purpose when the raw data has a problem it doesn't know how to fix. Examples are a county name that isn't in `counties.csv`, an MCAT score outside 472–528, or a student who was never admitted. Read the error message, fix the raw data or update the cleaning rules in `src/cleaning.py`, then run it again.

## Project structure

```
data/raw/               Raw CSV files (read only)
data/processed/         SQLite database (created by the pipeline)
exports/cleaned_csv/    CSV export of every clean table (created by the pipeline)
exports/query_results/  Saved query outputs
sql/queries/            Saved analysis queries
sql/schema.sql          Table and view definitions
src/config.py           All file paths
src/cleaning.py         Data cleaning and validation
src/database.py         Database build and CSV export
run_pipeline.py         Runs every step in order
dashboard.py            Streamlit dashboard built on the saved queries
requirements.txt        Python packages needed to run the pipeline and dashboard
```
