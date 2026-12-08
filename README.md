# SHSU-GCOM-Data-Analyst-Project
Using applicant data to predict success in medical school.

## Presentation and report
- **Slides:** [`presentation/GCOM_Predicting_Success.pptx`](presentation/GCOM_Predicting_Success.pptx)
- **Written report:** [`presentation/Predicting Success in Medical School Analysis Report.pdf`](presentation/Predicting%20Success%20in%20Medical%20School%20Analysis%20Report.pdf)
- **GCOM Wrapped:** [gcom-wrapped.netlify.app](https://gcom-wrapped.netlify.app), a scroll-animated recap of the findings in the style of Spotify Wrapped. The source is [`presentation/gcom_wrapped.html`](presentation/gcom_wrapped.html).

The project brief is in [`Project.md`](Project.md).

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
| `figures/` | Charts saved by `analysis.ipynb`, for the slides |
| `exports/restricted/` | Individual applicant risk scores from `analysis.ipynb`. Kept out of git (see [Data privacy](#data-privacy)) |

To view a table in the database from the terminal:

```
sqlite3 -header -column data/processed/gcom.db "SELECT * FROM cleaning_log;"
```

### Open the dashboard
After running the pipeline, start the dashboard from the project folder:

```
streamlit run dashboard.py
```

It opens in your browser and has six tabs:

- **Support planning:** the expected number of incoming students in each support tier (early outreach, check-in, standard support), what the outreach cut-off costs in missed and wrongly flagged students, and predicted chance of graduating by highest MCAT score.
- **MCAT and graduation:** which MCAT measures separate graduates from non-graduates, and graduation rate by score improvement, number of attempts and first-attempt score.
- **Admissions:** admission rate by best MCAT score, how admissions weighs each factor compared with how it relates to graduation, and how the current applicant pool compares with previous ones.
- **Background and location:** admission and graduation rates for rural and service-area groups, MCAT results by background, and outcomes by county.
- **Model reliability:** the model's accuracy (AUC), calibration, and error rates by background and location.
- **Data quality:** the cleaning log.

Filters in the sidebar narrow every chart to a background, location or county. A slider in the sidebar sets the support-tier cut-offs, so faculty can see how a different cut-off changes tier sizes and error rates. Charts of rates and counts come from saved queries in `sql/queries/`, so the dashboard always matches the query results. Model results come from the same functions in `src/analysis.py` that the notebook uses. Predictions are shown only as group totals and rates, never per applicant. Every chart has a "View data" table with the exact numbers.

### Run the analysis notebook
`analysis.ipynb` holds the statistical analysis and the predictive model: group comparisons with confidence intervals, logistic regression, model comparison with cross-validation, calibration, a fairness check and support planning for current applicants. Run the pipeline first, then open it from the project folder:

```
jupyter notebook analysis.ipynb
```

Run all cells from the top. The notebook saves its charts to `figures/` and individual applicant scores to `exports/restricted/`. The statistics and modeling functions it uses are in `src/analysis.py`, and the chart styling is in `src/plotting.py`.

### Run the tests
From the project folder:

```
python3 -m pytest
```

The tests check that clean data loads with the expected row counts, and that each kind of bad data stops the pipeline with a clear error. They run on temporary copies of the raw files, so the real files are never changed. They also check the analysis helpers on small hand-made examples.

### If the pipeline stops with an error
The pipeline stops on purpose when the raw data has a problem it doesn't know how to fix. Examples are a county name that isn't in `counties.csv`, an MCAT score outside 472–528, or a student who was never admitted. Read the error message, fix the raw data or update the cleaning rules in `src/cleaning.py`, then run it again.

## Data privacy
The data describes students, so it is covered by FERPA.

- **De-identified:** the raw files identify people only by `user_id`. There are no names or contact details.
- **Raw files are read only:** the pipeline never changes them, and every fix is recorded in the cleaning log.
- **Individual risk scores are restricted:** the notebook saves each current applicant's predicted chance of graduating to `exports/restricted/`. That folder is listed in `.gitignore`, so it is never committed. Share it only with authorized advisors.
- **Shared outputs are aggregated:** the dashboard, query results and figures show group totals and rates, not individual scores.
- **Support, not screening:** predictions are meant to plan early support for admitted students, not to make admission decisions. See section 7 of the notebook.

## Project structure

```
data/raw/               Raw CSV files (read only)
data/processed/         SQLite database (created by the pipeline)
exports/cleaned_csv/    CSV export of every clean table (created by the pipeline)
exports/query_results/  Saved query outputs
exports/restricted/     Individual applicant scores (created by the notebook, never committed)
figures/                Charts for the slides (created by the notebook)
presentation/           Presentation slides (.pptx), the analysis report (.pdf), and the GCOM Wrapped page (.html)
sql/queries/            Saved analysis queries
sql/schema.sql          Table and view definitions
src/config.py           All file paths
src/cleaning.py         Data cleaning and validation
src/database.py         Database build and CSV export
src/analysis.py         Statistics and modeling functions used by the notebook
src/plotting.py         Shared chart styling
tests/                  Tests for the cleaning rules and analysis functions
run_pipeline.py         Runs every step in order
analysis.ipynb          Statistical analysis and predictive model
dashboard.py            Streamlit dashboard built on the saved queries
Project.md              Project brief and evaluation criteria
requirements.txt        Python packages for the pipeline, notebook, dashboard and tests
```
