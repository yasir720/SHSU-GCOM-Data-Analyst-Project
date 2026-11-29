# Decisions made:
    # The dashboard reads the database built by run_pipeline.py. It never reads the raw CSV files.
    # Every chart comes from a saved query in sql/queries/, so the dashboard and the SQL can't disagree.
    # Filters are applied by copying the filtered rows into an in-memory database and running the same
    # saved queries against it.
    # Every chart has a "View data" table, so no result depends on reading colors alone.
    # Model results can't come from SQL, so they come from src/analysis.py, the same functions the
    # notebook's chosen models are built from. The dashboard and notebook can't disagree either.
    # Predictions follow the filters, but the models themselves are always fitted on everyone. A model refitted
    # on one county would be unstable and wouldn't be the model the notebook evaluated.
    # Predictions are only ever shown as group totals and rates, never per applicant. Individual scores
    # stay in exports/restricted/ for authorized advisors (FERPA).
    # Run from the project folder with: streamlit run dashboard.py

import sqlite3
from contextlib import closing

import altair as alt
import numpy as np
import pandas as pd
import streamlit as st

from src import analysis as an
from src import config
from src.database import connect, run_query

# Chart colors. Validated together for color-blind safety. Blue is the main series, orange the comparison.
# Gray is for context, like reference lines.
BLUE = "#257de0"
ORANGE = "#f47230"
GRAY = "#8c8c8c"

TIER_LABELS = [label for _, _, label in an.SUPPORT_TIERS]
OUTSIDE_RANGE = "Outside model range"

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
def load_scored_dataset() -> pd.DataFrame:
    # The analysis dataset plus model predictions (p_graduate, p_admit, within_model_range).
    return an.score_applicants(load_analysis_dataset())


@st.cache_data
def load_model_summaries() -> tuple[pd.DataFrame, pd.DataFrame]:
    # Results from the models fitted on everyone, which don't change with the filters.
    dataset = load_analysis_dataset()
    return an.graduation_curve(dataset), an.admission_vs_graduation(dataset)


@st.cache_data
def model_accuracy(y: pd.Series, p: pd.Series) -> tuple[float, float, float] | None:
    # Cross-validated AUC with a 95% interval, or None if the selection lacks graduates or non-graduates.
    if y.nunique() < 2:
        return None
    return an.bootstrap_auc(y, p, n_boot=1000)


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


def tier_chart(data: pd.DataFrame) -> alt.Chart:
    # Horizontal bars of expected admitted students in each support tier, labelled with the number.
    base = alt.Chart(data).encode(
        y=alt.Y("support_tier:N", sort=None, title=None),
        x=alt.X("expected_admits:Q", title="Expected admitted students"),
        tooltip=[
            alt.Tooltip("support_tier:N", title="Tier"),
            alt.Tooltip("applicants:Q", title="Current applicants"),
            alt.Tooltip("expected_admits:Q", title="Expected admits", format=".0f"),
            alt.Tooltip("avg_p_graduate:Q", title="Average chance of graduating", format=".0%"),
        ],
    )
    bars = base.mark_bar(color=BLUE, cornerRadiusEnd=4, size=30)
    labels = base.mark_text(align="left", dx=6).encode(text=alt.Text("expected_admits:Q", format="≈ .0f"))
    return (bars + labels).properties(height=200)


def tradeoff_chart(data: pd.DataFrame, cutoff: float) -> alt.Chart:
    # How the outreach cut-off trades catching students who failed out against flagging graduates.
    columns = {"caught": "Students who failed out, flagged", "graduates_flagged": "Graduates, flagged"}
    long = data.melt(id_vars="cutoff", value_vars=list(columns), var_name="measure", value_name="share")
    long["measure"] = long["measure"].map(columns)
    lines = (
        alt.Chart(long)
        .mark_line(strokeWidth=2.5, point=alt.OverlayMarkDef(size=40))
        .encode(
            x=alt.X("cutoff:Q", title="Flag for early outreach if predicted chance is below",
                    axis=alt.Axis(format="%"), scale=alt.Scale(domain=[0, 1])),
            y=alt.Y("share:Q", title=None, axis=alt.Axis(format="%"), scale=alt.Scale(domain=[0, 1])),
            color=alt.Color("measure:N", title=None, sort=list(columns.values()),
                            scale=alt.Scale(range=[BLUE, ORANGE]), legend=alt.Legend(orient="top")),
            tooltip=[
                alt.Tooltip("cutoff:Q", title="Cut-off", format=".0%"),
                alt.Tooltip("measure:N", title="Measure"),
                alt.Tooltip("share:Q", title="Share", format=".1%"),
            ],
        )
    )
    rule = alt.Chart(pd.DataFrame({"cutoff": [cutoff]})).mark_rule(color=GRAY, strokeDash=[4, 4]).encode(x="cutoff:Q")
    return (lines + rule).properties(height=300)


def graduation_curve_chart(curve: pd.DataFrame, observed: pd.DataFrame, cutoffs: tuple[float, float]) -> alt.Chart:
    # Model's predicted chance of graduating at each highest score, with observed rates as dots.
    x = alt.X("mcat_max:Q", title="Highest MCAT score", scale=alt.Scale(zero=False))
    y = alt.Y("rate:Q", title=None, axis=alt.Axis(format="%"), scale=alt.Scale(domain=[0, 1]))
    line = (
        alt.Chart(curve.rename(columns={"p_graduate": "rate"}))
        .mark_line(color=BLUE, strokeWidth=3)
        .encode(x=x, y=y, tooltip=[
            alt.Tooltip("mcat_max:Q", title="Highest score"),
            alt.Tooltip("rate:Q", title="Predicted chance", format=".0%"),
        ])
    )
    dots = (
        alt.Chart(observed)
        .mark_circle(color=GRAY, opacity=0.7)
        .encode(
            x=x, y=y,
            size=alt.Size("students:Q", title="Students", legend=alt.Legend(orient="top")),
            tooltip=[
                alt.Tooltip("mcat_max:Q", title="Highest score"),
                alt.Tooltip("rate:Q", title="Observed graduation rate", format=".0%"),
                alt.Tooltip("students:Q", title="Students"),
            ],
        )
    )
    rules = (
        alt.Chart(pd.DataFrame({"rate": list(cutoffs)}))
        .mark_rule(color=GRAY, strokeDash=[4, 4])
        .encode(y="rate:Q")
    )
    return (dots + line + rules).properties(height=320)


def calibration_chart(data: pd.DataFrame) -> alt.Chart:
    # Predicted vs actual graduation rate. Points on the dashed diagonal mean predictions match reality.
    diagonal = (
        alt.Chart(pd.DataFrame({"predicted": [0, 1], "observed": [0, 1]}))
        .mark_line(color=GRAY, strokeDash=[4, 4])
        .encode(x="predicted:Q", y="observed:Q")
    )
    points = (
        alt.Chart(data)
        .mark_line(color=BLUE, strokeWidth=2.5, point=alt.OverlayMarkDef(size=90, color=BLUE))
        .encode(
            x=alt.X("predicted:Q", title="Predicted chance of graduating", axis=alt.Axis(format="%"),
                    scale=alt.Scale(domain=[0, 1])),
            y=alt.Y("observed:Q", title="Actual graduation rate", axis=alt.Axis(format="%"),
                    scale=alt.Scale(domain=[0, 1])),
            tooltip=[
                alt.Tooltip("predicted:Q", title="Predicted", format=".1%"),
                alt.Tooltip("observed:Q", title="Actual", format=".1%"),
                alt.Tooltip("n:Q", title="Students"),
            ],
        )
    )
    return (diagonal + points).properties(height=320)


def odds_ratio_chart(data: pd.DataFrame) -> alt.Chart:
    # Odds ratio and 95% interval for each factor, admission model next to graduation model.
    # Above 1 means the factor raises the odds. The x axis is logarithmic, so 0.5 and 2 are equally far from 1.
    order = list(dict.fromkeys(data["factor"]))
    base = alt.Chart(data).encode(
        y=alt.Y("factor:N", sort=order, title=None),
        yOffset=alt.YOffset("model:N"),
        color=alt.Color("model:N", title=None, scale=alt.Scale(domain=["Admission", "Graduation"],
                        range=[BLUE, ORANGE]), legend=alt.Legend(orient="top")),
    )
    scale = alt.Scale(type="log", domain=[0.5, 2.2])
    title = "Odds ratio (log scale)"
    x = alt.X("odds_ratio:Q", title=title, scale=scale)
    bars = base.mark_rule(strokeWidth=2).encode(x=alt.X("ci_low:Q", title=title, scale=scale), x2="ci_high:Q")
    dots = base.mark_circle(size=110, opacity=1).encode(
        x=x,
        tooltip=[
            alt.Tooltip("model:N", title="Model"),
            alt.Tooltip("factor:N", title="Factor"),
            alt.Tooltip("odds_ratio:Q", title="Odds ratio", format=".2f"),
            alt.Tooltip("ci_low:Q", title="95% CI low", format=".2f"),
            alt.Tooltip("ci_high:Q", title="95% CI high", format=".2f"),
            alt.Tooltip("p_value:Q", title="p-value", format=".3f"),
        ],
    )
    one = alt.Chart(pd.DataFrame({"odds_ratio": [1]})).mark_rule(color=GRAY, strokeDash=[4, 4]).encode(x="odds_ratio:Q")
    return (one + bars + dots).properties(height=280)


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


def sidebar_tier_cutoffs() -> tuple[float, float]:
    # Support tier cut-offs, starting from the notebook's proposal. Faculty can try their own.
    st.sidebar.header("Support tiers")
    default = (an.SUPPORT_TIERS[0][1], an.SUPPORT_TIERS[1][1])
    low, high = st.sidebar.slider(
        "Predicted chance of graduating", min_value=0.05, max_value=0.95, value=default, step=0.05,
        format="%.2f",
        help="Below the left handle: early outreach. Between the handles: check-in. Above: standard support.",
    )
    if low == high:
        st.sidebar.warning("The two cut-offs must differ. Using the defaults.")
        return default
    st.sidebar.caption(
        f"Early outreach below {low:.0%} · Check-in {low:.0%} to {high:.0%} · Standard support above {high:.0%}"
    )
    return low, high


def headline_numbers(filtered: pd.DataFrame) -> None:
    # Four headline numbers for previous applicants, the only cohort with outcomes.
    previous = filtered[filtered["cohort"] == "previous"]
    with_outcome = previous["graduated"].notna()
    columns = st.columns(4)
    columns[0].metric("Previous applicants", f"{len(previous):,}")
    columns[1].metric("Admission rate", f"{previous['admitted'].mean():.1%}")
    columns[2].metric("Students with an outcome", f"{with_outcome.sum():,}")
    columns[3].metric("Graduation rate", f"{previous.loc[with_outcome, 'graduated'].mean():.1%}")


def tier_summary(current: pd.DataFrame, cutoffs: tuple[float, float]) -> pd.DataFrame:
    # Current applicants in each support tier, and how many are expected to be admitted.
    # Expected admits add up each applicant's chance of admission, so 4 applicants at 25% count as 1 admit.
    tiers = an.support_tiers(*cutoffs)
    tier = (
        an.assign_support_tier(current["p_graduate"], tiers).astype(str)
        .where(current["within_model_range"], OUTSIDE_RANGE)
    )
    return (
        current.assign(support_tier=tier)
        .groupby("support_tier")
        .agg(applicants=("user_id", "size"), expected_admits=("p_admit", "sum"),
             avg_p_graduate=("p_graduate", "mean"))
        .reindex(TIER_LABELS + [OUTSIDE_RANGE])
        .fillna({"applicants": 0, "expected_admits": 0})
        .astype({"applicants": int})
        .reset_index()
    )


def support_planning_tab(scored: pd.DataFrame, curve: pd.DataFrame, cutoffs: tuple[float, float]) -> None:
    current = scored[scored["cohort"] == "current"]
    students = scored.dropna(subset=["graduated"]).astype({"graduated": int})
    outreach_cutoff = cutoffs[0]

    # Incoming class -----------------------------------------------------------------
    if not current["within_model_range"].any():
        st.info("No current applicants within the model's score range match these filters.")
    else:
        tiers = tier_summary(current, cutoffs)
        by_tier = tiers.set_index("support_tier")["expected_admits"]
        in_range = current[current["within_model_range"]]
        expected_admits = in_range["p_admit"].sum()
        expected_grad_rate = (in_range["p_admit"] * in_range["p_graduate"]).sum() / expected_admits

        st.subheader(f"Plan for about {by_tier['Early outreach']:.0f} incoming students needing early outreach")
        st.write(
            "Each current applicant gets two estimates: their chance of admission under past admissions "
            "patterns, and their chance of graduating if admitted. Adding them up gives the expected size "
            "of each support tier in the incoming class, so student affairs can plan staffing and tutoring. "
            "These are planning totals, not decisions about any individual applicant."
        )
        columns = st.columns(4)
        columns[0].metric("Expected incoming admits", f"≈ {expected_admits:.0f}",
                          help=f"From {len(current):,} current applicants.")
        columns[1].metric("Early outreach", f"≈ {by_tier['Early outreach']:.0f}",
                          f"{by_tier['Early outreach'] / expected_admits:.0%} of admits", delta_color="off")
        columns[2].metric("Check-in", f"≈ {by_tier['Check-in']:.0f}",
                          f"{by_tier['Check-in'] / expected_admits:.0%} of admits", delta_color="off")
        columns[3].metric("Expected graduation rate", f"{expected_grad_rate:.0%}",
                          help="Average predicted chance of graduating, weighted by chance of admission.")

        plot = tiers[tiers["support_tier"] != OUTSIDE_RANGE]
        outside = int(tiers.set_index("support_tier").loc[OUTSIDE_RANGE, "applicants"])
        note = (
            f"{outside} current applicant(s) have a highest score outside the range the model was trained on, "
            "so they are not scored." if outside else None
        )
        show_chart(tier_chart(plot), tiers, note)

    # Cut-off trade-off ----------------------------------------------------------------
    st.subheader("Choosing the outreach cut-off")
    st.write(
        "A higher cut-off reaches more of the students who will struggle, but also flags more who would have "
        "graduated anyway. Where to draw the line is a decision for faculty: it depends on how much outreach "
        "costs and how it is framed to students. Move the left handle in the sidebar to try other cut-offs. "
        "Rates are from previous admitted students, each scored by a model that never saw them."
    )
    if students["graduated"].nunique() < 2:
        st.info("The selected students are all graduates (or all non-graduates), so the trade-off can't be shown.")
    else:
        at_cutoff = an.outreach_tradeoff(students["graduated"], students["p_graduate"], [outreach_cutoff]).iloc[0]
        columns = st.columns(3)
        columns[0].metric("Students who failed out, flagged", f"{at_cutoff['caught']:.0%}",
                          help="Share of students who did not graduate that the cut-off would have reached.")
        columns[1].metric("Graduates flagged", f"{at_cutoff['graduates_flagged']:.0%}",
                          help="Share of graduates who would have got outreach they didn't need.")
        columns[2].metric("All students flagged", f"{at_cutoff['share_flagged']:.0%}")

        thresholds = np.round(np.arange(0.1, 0.951, 0.05), 2)
        data = an.outreach_tradeoff(students["graduated"], students["p_graduate"], thresholds)
        note = (
            f"Only {len(students)} students match these filters. Treat these rates with caution."
            if len(students) < SMALL_GROUP else None
        )
        show_chart(tradeoff_chart(data, outreach_cutoff), data, note)

    # Graduation curve -----------------------------------------------------------------
    st.subheader("Chance of graduating rises steeply with highest MCAT score")
    st.write(
        "The line is the model: highest MCAT score is the only input, because it predicted graduation as well "
        "as any more complex model. Dots are what actually happened to the selected students at each score. "
        "Dashed lines are the tier cut-offs. The model is always fitted on all students."
    )
    observed = (
        students.groupby("mcat_max")["graduated"].agg(rate="mean", students="size").reset_index()
    )
    show_chart(graduation_curve_chart(curve, observed, cutoffs), curve.merge(observed, on="mcat_max", how="left"))


def model_reliability_tab(scored: pd.DataFrame, cutoffs: tuple[float, float]) -> None:
    students = scored.dropna(subset=["graduated"]).astype({"graduated": int})
    outreach_cutoff = cutoffs[0]
    st.write(
        "Every number here comes from previous admitted students, each scored by a model that never saw them, "
        "so the model gets no credit for remembering its training data."
    )
    if len(students) < SMALL_GROUP:
        st.warning(f"Only {len(students)} students match these filters. Treat these checks with caution.")

    st.subheader("How well does the model separate graduates from students who failed out?")
    accuracy = model_accuracy(students["graduated"], students["p_graduate"])
    if accuracy is None:
        st.info("The selected students are all graduates (or all non-graduates), so accuracy can't be measured.")
    else:
        auc, low, high = accuracy
        columns = st.columns(3)
        columns[0].metric("AUC", f"{auc:.2f}", help="0.5 is a coin flip, 1.0 is perfect.")
        columns[1].metric("95% interval", f"{low:.2f} to {high:.2f}")
        columns[2].metric("Students evaluated", f"{len(students):,}")
        st.caption(
            f"AUC is the chance the model ranks a random graduate above a random student who failed out. "
            f"Here it is right {auc:.0%} of the time."
        )

    st.subheader("When the model says 70%, do about 70% graduate?")
    st.write("Students are split into five equal groups by predicted chance. Points near the dashed line mean "
             "predictions can be read at face value, which is what makes the tier totals trustworthy.")
    calibration = an.calibration_table(students["graduated"], students["p_graduate"]).reset_index(drop=True)
    show_chart(calibration_chart(calibration), calibration)

    st.subheader(f"Does the model work equally well for every group? (cut-off {outreach_cutoff:.0%})")
    st.write(
        "Leaving background and location out of the model does not guarantee it treats those groups the same. "
        "**Wrongly flagged** is the share of graduates the model said were at risk: unneeded outreach, and "
        "possible stigma. **Missed** is the share of students who failed out that the model didn't flag: "
        "support never offered. Gaps here are worth monitoring each year, and if service-area students are "
        "flagged more often, outreach should be framed as support rather than a warning."
    )
    names = {"rural": {0: "Non-rural", 1: "Rural"},
             "service_area": {0: "Outside service area", 1: "In service area"}}
    fairness = pd.concat([
        an.group_error_rates(students, group, "graduated", "p_graduate", outreach_cutoff)
        .rename(index=labels).rename_axis("group").reset_index()
        for group, labels in names.items()
    ])
    st.dataframe(
        fairness, hide_index=True, width="stretch",
        column_config={
            "group": "Group",
            "n": "Students",
            "auc": st.column_config.NumberColumn("AUC", format="%.2f"),
            "predicted_rate": st.column_config.NumberColumn("Predicted graduation rate", format="percent"),
            "observed_rate": st.column_config.NumberColumn("Actual graduation rate", format="percent"),
            "wrongly_flagged": st.column_config.NumberColumn("Wrongly flagged", format="percent"),
            "missed": st.column_config.NumberColumn("Missed", format="percent"),
        },
    )
    note = small_group_note(fairness, "group", "n")
    if note:
        st.caption(note)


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

    dataset = load_scored_dataset()
    filtered = sidebar_filters(dataset)
    cutoffs = sidebar_tier_cutoffs()
    if filtered.empty or filtered["graduated"].notna().sum() == 0:
        st.warning("No students with a graduation outcome match these filters. Widen the filters to see results.")
        st.stop()

    # The saved queries get the original columns only, so they see exactly the analysis_dataset view.
    results = run_saved_queries(filtered[load_analysis_dataset().columns])
    curve, odds_ratios = load_model_summaries()
    headline_numbers(filtered)

    tab_planning, tab_mcat, tab_admissions, tab_groups, tab_model, tab_data = st.tabs(
        ["Support planning", "MCAT and graduation", "Admissions", "Background and location",
         "Model reliability", "Data quality"]
    )

    with tab_planning:
        support_planning_tab(filtered, curve, cutoffs)

    with tab_model:
        model_reliability_tab(filtered, cutoffs)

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

        st.subheader("Admissions penalizes retakes, but retakers graduate at least as often")
        st.write(
            "Each factor's effect on the odds of admission (blue) and of graduating once admitted (orange), "
            "holding the others fixed. Above 1 raises the odds. At the same highest score, each extra attempt "
            "lowers the odds of admission but slightly raises the odds of graduating, so the retake penalty "
            "isn't supported by outcomes, and retakes cost applicants money. Rural and service-area applicants "
            "get a boost in admission and graduate at the same rate, so the mission-driven preference isn't "
            "costing outcomes. Both models are fitted on all previous applicants, so this chart ignores the filters."
        )
        show_chart(odds_ratio_chart(odds_ratios), odds_ratios)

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
