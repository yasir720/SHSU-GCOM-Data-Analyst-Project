# Decisions made:
    # The dashboard reads the database built by run_pipeline.py. It never reads the raw CSV files.
    # Every chart comes from a saved query in sql/queries/, so the dashboard and the SQL can't disagree.
    # Filters are applied by copying the filtered rows into an in-memory database and running the same
    # saved queries against it.
    # Every chart has a "View data" table, so no result depends on reading colors alone.
    # Run from the project folder with: streamlit run dashboard.py

import sqlite3
from contextlib import closing

import altair as alt
import pandas as pd
import streamlit as st

from src import config
from src.database import connect, run_query

# Chart colors. Validated together for color-blind safety. Blue is the main series, orange the comparison.
BLUE = "#257de0"
ORANGE = "#f47230"

# Groups with fewer students than this are flagged, since their rates are unreliable.
SMALL_GROUP = 30


# Data ---------------------------------------------------------------------------------

@st.cache_data
def load_analysis_dataset() -> pd.DataFrame:
    # One row per applicant, from the analysis_dataset view.
    # admitted and graduated have blanks, so they are read as nullable integers. Otherwise pandas
    # turns them into decimals and counts like SUM(admitted) show as 165.0 instead of 165.
    with closing(connect(config.DB_PATH)) as conn:
        dataset = pd.read_sql_query("SELECT * FROM analysis_dataset", conn)
    return dataset.astype({"admitted": "Int64", "graduated": "Int64"})


@st.cache_data
def load_cleaning_log() -> pd.DataFrame:
    with closing(connect(config.DB_PATH)) as conn:
        return pd.read_sql_query(
            'SELECT "table", issue, action, rows_affected FROM cleaning_log', conn
        )


def run_saved_queries(filtered: pd.DataFrame) -> dict[str, pd.DataFrame]:
    # Run every saved query against the filtered rows only.
    # The queries read from analysis_dataset, so the filtered rows are loaded under that name.
    with closing(sqlite3.connect(":memory:")) as conn:
        filtered.to_sql("analysis_dataset", conn, index=False)
        return {
            path.stem: run_query(conn, path.stem)
            for path in sorted(config.QUERY_DIR.glob("*.sql"))
        }


# Charts -------------------------------------------------------------------------------

def rate_bar_chart(data: pd.DataFrame, category: str, rate: str, count: str, title: str) -> alt.Chart:
    # Vertical bar chart of a rate (0-1) for each category, kept in the order the query returns.
    return (
        alt.Chart(data)
        .mark_bar(color=BLUE, cornerRadiusEnd=4, size=36)
        .encode(
            x=alt.X(f"{category}:N", sort=None, title=title, axis=alt.Axis(labelAngle=0)),
            y=alt.Y(f"{rate}:Q", title=None, axis=alt.Axis(format="%"), scale=alt.Scale(domain=[0, 1])),
            tooltip=[
                alt.Tooltip(f"{category}:N", title=title),
                alt.Tooltip(f"{rate}:Q", title="Rate", format=".1%"),
                alt.Tooltip(f"{count}:Q", title="People"),
            ],
        )
        .properties(height=300)
    )


def measures_chart(data: pd.DataFrame) -> alt.Chart:
    # Dot plot of each average MCAT score for graduates and non-graduates, joined by a line.
    columns = {
        "avg_first_score": "First",
        "avg_last_score": "Last",
        "avg_best_score": "Best",
        "avg_mean_score": "Mean",
    }
    long = data.melt(id_vars="outcome", value_vars=list(columns), var_name="measure", value_name="score")
    long["measure"] = long["measure"].map(columns)
    order = list(columns.values())

    base = alt.Chart(long).encode(
        y=alt.Y("measure:N", sort=order, title=None),
        x=alt.X("score:Q", title="Average MCAT score", scale=alt.Scale(zero=False)),
    )
    line = base.mark_line(color="#b3b3b3", strokeWidth=2).encode(detail="measure:N")
    dots = base.mark_circle(size=140, opacity=1, stroke="white", strokeWidth=2).encode(
        color=alt.Color(
            "outcome:N",
            title=None,
            scale=alt.Scale(domain=["Graduated", "Did not graduate"], range=[BLUE, ORANGE]),
            legend=alt.Legend(orient="top"),
        ),
        tooltip=[
            alt.Tooltip("outcome:N", title="Outcome"),
            alt.Tooltip("measure:N", title="Measure"),
            alt.Tooltip("score:Q", title="Average score", format=".1f"),
        ],
    )
    return (line + dots).properties(height=220)


def pipeline_chart(data: pd.DataFrame) -> alt.Chart:
    # Admission rate and graduation rate side by side for each background and location group.
    data = data.assign(group=data["background"] + ", " + data["location"].str.lower())
    long = data.melt(
        id_vars=["group", "applicants", "students_with_outcome"],
        value_vars=["admission_rate", "graduation_rate"],
        var_name="rate_type",
        value_name="rate",
    )
    long["rate_type"] = long["rate_type"].map(
        {"admission_rate": "Admission rate", "graduation_rate": "Graduation rate (admits)"}
    )
    return (
        alt.Chart(long)
        .mark_bar(cornerRadiusEnd=4, size=22)
        .encode(
            x=alt.X("group:N", sort=None, title=None, axis=alt.Axis(labelAngle=0, labelLimit=200)),
            xOffset=alt.XOffset("rate_type:N"),
            y=alt.Y("rate:Q", title=None, axis=alt.Axis(format="%"), scale=alt.Scale(domain=[0, 1])),
            color=alt.Color(
                "rate_type:N",
                title=None,
                scale=alt.Scale(range=[BLUE, ORANGE]),
                legend=alt.Legend(orient="top"),
            ),
            tooltip=[
                alt.Tooltip("group:N", title="Group"),
                alt.Tooltip("rate_type:N", title="Measure"),
                alt.Tooltip("rate:Q", title="Rate", format=".1%"),
                alt.Tooltip("applicants:Q", title="Applicants"),
                alt.Tooltip("students_with_outcome:Q", title="Students with outcome"),
            ],
        )
        .properties(height=320)
    )


def show_chart(chart: alt.Chart, data: pd.DataFrame, note: str | None = None) -> None:
    # Draw a chart with its data table underneath, plus an optional note.
    st.altair_chart(chart, width="stretch")
    if note:
        st.caption(note)
    with st.expander("View data"):
        st.dataframe(data, hide_index=True, width="stretch")


def small_group_note(data: pd.DataFrame, label: str, count: str) -> str | None:
    # Name any groups too small to trust, so the reader doesn't over-read them.
    small = data.loc[data[count] < SMALL_GROUP, label].astype(str).tolist()
    if small:
        return f"Fewer than {SMALL_GROUP} people in: {', '.join(small)}. Treat these rates with caution."
    return None


# Page ---------------------------------------------------------------------------------

def sidebar_filters(dataset: pd.DataFrame) -> pd.DataFrame:
    # Filters in the sidebar. Returns only the rows that match every filter.
    st.sidebar.header("Filters")
    background = st.sidebar.multiselect("Background", ["Rural", "Non-rural"], default=["Rural", "Non-rural"])
    location = st.sidebar.multiselect(
        "Location", ["In service area", "Outside service area"],
        default=["In service area", "Outside service area"],
    )
    counties = sorted(dataset["county"].unique())
    county = st.sidebar.multiselect("County", counties, default=counties)

    rural_values = [{"Rural": 1, "Non-rural": 0}[b] for b in background]
    area_values = [{"In service area": 1, "Outside service area": 0}[l] for l in location]
    mask = (
        dataset["rural"].isin(rural_values)
        & dataset["service_area"].isin(area_values)
        & dataset["county"].isin(county)
    )
    st.sidebar.caption(f"{mask.sum():,} of {len(dataset):,} applicants selected.")
    return dataset[mask]


def headline_numbers(filtered: pd.DataFrame) -> None:
    # Four headline numbers for previous applicants, the only cohort with outcomes.
    previous = filtered[filtered["cohort"] == "previous"]
    with_outcome = previous["graduated"].notna()
    columns = st.columns(4)
    columns[0].metric("Previous applicants", f"{len(previous):,}")
    columns[1].metric("Admission rate", f"{previous['admitted'].mean():.1%}")
    columns[2].metric("Students with an outcome", f"{with_outcome.sum():,}")
    columns[3].metric("Graduation rate", f"{previous.loc[with_outcome, 'graduated'].mean():.1%}")


def main() -> None:
    st.set_page_config(page_title="GCOM Applicant Outcomes", layout="wide")
    st.title("GCOM Applicant Outcomes")
    st.write(
        "How MCAT results, background and location relate to admission and graduation. "
        "Graduation outcomes exist only for admitted students, so every graduation rate is among admits."
    )

    if not config.DB_PATH.exists():
        st.error("No database found. Run `python3 run_pipeline.py` first, then reload this page.")
        st.stop()

    dataset = load_analysis_dataset()
    filtered = sidebar_filters(dataset)
    if filtered.empty or filtered["graduated"].notna().sum() == 0:
        st.warning("No students with a graduation outcome match these filters. Widen the filters to see results.")
        st.stop()

    results = run_saved_queries(filtered)
    headline_numbers(filtered)

    tab_mcat, tab_admissions, tab_groups, tab_data = st.tabs(
        ["MCAT and graduation", "Admissions", "Background and location", "Data quality"]
    )

    with tab_mcat:
        st.subheader("First-attempt score barely separates graduates from non-graduates")
        st.write("Scores from later attempts (last and best) differ much more than the first score does.")
        show_chart(measures_chart(results["mcat_measures_by_outcome"]), results["mcat_measures_by_outcome"])

        left, right = st.columns(2)
        with left:
            st.subheader("Graduation rate by score improvement")
            data = results["graduation_by_mcat_change"]
            show_chart(
                rate_bar_chart(data, "change_band", "graduation_rate", "students", "Change from first to last score"),
                data,
                small_group_note(data, "change_band", "students"),
            )
        with right:
            st.subheader("Graduation rate by number of attempts")
            data = results["graduation_by_attempts"]
            show_chart(
                rate_bar_chart(data, "mcat_attempts", "graduation_rate", "students", "MCAT attempts"),
                data,
                small_group_note(data, "mcat_attempts", "students"),
            )

        st.subheader("Graduation rate by first-attempt score")
        data = results["graduation_by_mcat_band"]
        show_chart(
            rate_bar_chart(data, "score_band", "graduation_rate", "students", "First-attempt MCAT score"),
            data,
            small_group_note(data, "score_band", "students"),
        )

    with tab_admissions:
        st.subheader("Admission rate by best MCAT score")
        st.write("Admission follows best score closely.")
        data = results["admission_by_best_score_band"]
        show_chart(
            rate_bar_chart(data, "score_band", "admission_rate", "applicants", "Best MCAT score"),
            data,
            small_group_note(data, "score_band", "applicants"),
        )

        st.subheader("How the current applicant pool compares")
        st.write("If current applicants look like previous ones, patterns from the past should apply to them.")
        st.dataframe(results["applicant_pool_comparison"], hide_index=True, width="stretch")

    with tab_groups:
        st.subheader("Admission and graduation rates by background and location")
        st.write("Admission rates differ between groups. Graduation rates among admits are almost the same.")
        data = results["pipeline_by_group"]
        show_chart(pipeline_chart(data), data)

        left, right = st.columns(2)
        with left:
            st.subheader("MCAT results by background")
            st.dataframe(results["mcat_by_background"], hide_index=True, width="stretch")
        with right:
            st.subheader("Outcomes by county")
            st.dataframe(results["outcomes_by_county"], hide_index=True, width="stretch")

    with tab_data:
        st.subheader("Cleaning log")
        st.write("Every data-quality issue found in the raw files, how it was handled and how many rows it affected.")
        st.dataframe(load_cleaning_log(), hide_index=True, width="stretch")


main()
