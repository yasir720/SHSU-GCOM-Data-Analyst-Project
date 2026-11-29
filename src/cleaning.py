# Tasks to do:
    # Standardize county names.
    # Remove duplicates from tables.
    # Convert true/false text values to boolean.
    # Check for missing values, duplicates and out of range MCAT scores.
    # Build MCAT features for each person: first, highest, average and most recent score, number of attempts, and improvement from first to last.
    # Add data checks.
    # Add audit for each problem, the fix, and the number of rows affected. This becomes a slide.

# Decisions made:
    # Raw CSV files are read only and never modified.
    # Unexpected values raise an error instead of failing silently.
    # Any issues for future data will stop the pipeline.
    # There is an audit trail for every fix.

from __future__ import annotations
from dataclasses import dataclass, field
from pathlib import Path
import pandas as pd

# Valid range for a total MCAT score.
MCAT_MIN, MCAT_MAX = 472, 528



# Misspells/caps found in the applicant CSV files mapped to the spelling/formatting used in
# counties CSV.
COUNTY_SPELLING_FIXES = {
    "gwinett": "Gwinnett",
    "worchester": "Worcester",
}

RAW_FILES = {
    "counties": "counties.csv",
    "previous_applicants": "previous_applicants.csv",
    "current_applicants": "current_applicants.csv",
    "students": "students.csv",
    "mcat": "mcat.csv",
}


@dataclass
class CleaningLog:
# Running record of each data-quality issue found and how it was handled.

    entries: list[dict] = field(default_factory=list)

    def record(self, table: str, issue: str, action: str, rows_affected: int) -> None:
        self.entries.append(
            {"table": table, "issue": issue, "action": action, "rows_affected": int(rows_affected)}
        )

    def to_frame(self) -> pd.DataFrame:
        return pd.DataFrame(self.entries, columns=["table", "issue", "action", "rows_affected"])


# Loading and type conversion ---------------------------------------------------------

def load_raw(raw_dir: Path) -> dict[str, pd.DataFrame]:
    # Read every raw CSV as text. Blanks stay as empty strings, not NaN
    return {
        name: pd.read_csv(raw_dir / filename, dtype=str, keep_default_na=False)
        for name, filename in RAW_FILES.items()
    }


def to_bool(values: pd.Series, column: str) -> pd.Series:
    # Convert text boolean values to proper boolean type
    mapping = {"true": True, "false": False}
    normalized = values.str.strip().str.lower()
    unexpected = sorted(set(normalized) - mapping.keys())
    if unexpected:
        raise ValueError(f"{column}: unexpected boolean values {unexpected}")
    return normalized.map(mapping).astype(bool)


def to_int(values: pd.Series, column: str) -> pd.Series:
    # Convert text to integers. Blanks and non-integer values raise an error.
    parsed = pd.to_numeric(values.str.strip(), errors="coerce")
    invalid = values[parsed.isna() | (parsed % 1 != 0)]
    if not invalid.empty:
        raise ValueError(f"{column}: non-integer values {sorted(invalid.unique())[:10]}")
    return parsed.astype(int)


# Table-level cleaning ---------------------------------------------------------

def clean_counties(raw: pd.DataFrame, log: CleaningLog) -> pd.DataFrame:
    # Rename columns and remove duplicate county rows.
    # Names are compared case-insensitively, so "Albany" and "albany" count as duplicates.
    # Duplicates are dropped only if every copy has the same service-area flag (first spelling kept).
    # Copies that disagree raise an error.

    counties = pd.DataFrame({
        "county": raw["Name"].str.strip(),
        "service_area": to_bool(raw["Service Area"], "Service Area"),
    })
    key = counties["county"].str.lower()

    flags_per_county = counties.groupby(key)["service_area"].nunique()
    conflicting = flags_per_county[flags_per_county > 1].index.tolist()
    if conflicting:
        raise ValueError(f"Counties with conflicting service-area flags: {conflicting}")

    duplicated = key.duplicated()
    if duplicated.any():
        names = ", ".join(counties.loc[duplicated, "county"])
        log.record(
            "counties",
            f"Duplicate county row ({names})",
            "Dropped duplicate; both copies had the same service-area flag",
            duplicated.sum(),
        )
        counties = counties[~duplicated].reset_index(drop=True)
    return counties


def standardize_county(
    values: pd.Series, canonical: pd.Series, table: str, log: CleaningLog
) -> pd.Series:
    # Map county names to the spelling/format used in counties.csv. Handles extra whitespace,
    # capitalization and known misspellings. Any name that still doesn't match raises.

    lookup = {name.lower(): name for name in canonical}
    keys = values.str.strip().str.lower()
    keys = keys.map(lambda key: COUNTY_SPELLING_FIXES.get(key, key).lower())
    cleaned = keys.map(lookup)

    unmatched = sorted(values[cleaned.isna()].unique())
    if unmatched:
        raise ValueError(f"{table}: county names not found in counties.csv: {unmatched}")

    changed = values != cleaned
    for original, fixed in sorted(set(zip(values[changed], cleaned[changed]))):
        if original.strip() == fixed:
            kind = "whitespace"
        elif original.strip().lower() == fixed.lower():
            kind = "capitalization"
        else:
            kind = "misspelling"
        log.record(
            table,
            f"County '{original}' ({kind})",
            f"Standardized to '{fixed}'",
            (values == original).sum(),
        )
    return cleaned


def clean_applicants(
    raw: pd.DataFrame, cohort: str, counties: pd.DataFrame, log: CleaningLog
) -> pd.DataFrame:
    # Clean one applicant file. Current applicants have no admission decision yet.
    table = f"{cohort}_applicants"
    applicants = pd.DataFrame({
        "user_id": to_int(raw["user_id"], f"{table}.user_id"),
        "cohort": cohort,
        "county": standardize_county(raw["county"], counties["county"], table, log),
        "rural": to_bool(raw["rural"], f"{table}.rural"),
    })
    if "admitted" in raw.columns:
        applicants["admitted"] = to_bool(raw["admitted"], f"{table}.admitted").astype("boolean")
    else:
        applicants["admitted"] = pd.array([pd.NA] * len(applicants), dtype="boolean")
    return applicants


def clean_students(raw: pd.DataFrame) -> pd.DataFrame:
    # One outcome per student. A repeated user_id raises.
    students = pd.DataFrame({
        "user_id": to_int(raw["user_id"], "students.user_id"),
        "graduated": to_bool(raw["graduated"], "students.graduated"),
    })
    if students["user_id"].duplicated().any():
        raise ValueError("A user_id appears more than once in students.csv")
    return students


def clean_mcat(raw: pd.DataFrame, log: CleaningLog) -> pd.DataFrame:
    # Validate MCAT attempts. All attempts are kept and later summarized.
    mcat = pd.DataFrame({
        "user_id": to_int(raw["user_id"], "mcat.user_id"),
        "attempt_number": to_int(raw["attempt_number"], "mcat.attempt_number"),
        "mcat_score": to_int(raw["mcat_score"], "mcat.mcat_score"),
    })

    out_of_range = ~mcat["mcat_score"].between(MCAT_MIN, MCAT_MAX)
    if out_of_range.any():
        raise ValueError(f"{out_of_range.sum()} MCAT scores outside {MCAT_MIN}-{MCAT_MAX}")

    if mcat.duplicated(["user_id", "attempt_number"]).any():
        raise ValueError("Duplicate (user_id, attempt_number) rows in mcat.csv")

    # Attempts for each person should be numbered 1, 2, ..., n with no gaps.
    attempts = mcat.groupby("user_id")["attempt_number"].agg(["min", "max", "count"])
    gaps = attempts[(attempts["min"] != 1) | (attempts["max"] != attempts["count"])]
    if not gaps.empty:
        raise ValueError(f"Non-consecutive attempt numbers for {len(gaps)} people")

    retakers = (attempts["count"] > 1).sum()
    if retakers:
        # Rows affected = retake rows (every attempt after a person's first).
        log.record(
            "mcat",
            f"Multiple attempts: {retakers} of {len(attempts)} people took the MCAT "
            f"more than once (up to {attempts['count'].max()} times)",
            "Kept every attempt; first, last, highest, mean and attempt count "
            "will be computed later",
            len(mcat) - len(attempts),
        )
    return mcat


# Cross-table checks -------------------------------------------------------------------

def validate_relationships(
    applicants: pd.DataFrame, students: pd.DataFrame, mcat: pd.DataFrame, log: CleaningLog
) -> None:
    # Check that the IDs link up correctly across tables.
    if applicants["user_id"].duplicated().any():
        raise ValueError("A user_id appears in more than one applicant record")

    admitted_ids = set(applicants.loc[applicants["admitted"].fillna(False), "user_id"])
    not_admitted = set(students["user_id"]) - admitted_ids
    if not_admitted:
        raise ValueError(f"{len(not_admitted)} students were never admitted")

    unknown_mcat = set(mcat["user_id"]) - set(applicants["user_id"])
    if unknown_mcat:
        raise ValueError(f"{len(unknown_mcat)} MCAT records have no matching applicant")

    no_mcat = (~applicants["user_id"].isin(mcat["user_id"])).sum()
    if no_mcat:
        log.record("applicants", "Applicants with no MCAT record", "Kept; MCAT fields left blank", no_mcat)

    # Currently enrolled students are excluded from students.csv.
    # Some admitted applicants could have no outcome. Record how many, only if there are any.
    without_outcome = len(admitted_ids - set(students["user_id"]))
    if without_outcome:
        log.record(
            "students",
            f"Admitted applicants without a graduation outcome: {without_outcome} of {len(admitted_ids)}",
            "Noted only. Outcomes exist only for admitted applicants (selection bias)",
            without_outcome,
        )


# Pipeline entry point -------------------------------------------------------------

def clean_all(raw_dir: Path) -> tuple[dict[str, pd.DataFrame], CleaningLog]:
    # Run every cleaning step. Returns the clean tables and the cleaning log.
    raw = load_raw(raw_dir)
    log = CleaningLog()

    counties = clean_counties(raw["counties"], log)
    applicants = pd.concat(
        [
            clean_applicants(raw["previous_applicants"], "previous", counties, log),
            clean_applicants(raw["current_applicants"], "current", counties, log),
        ],
        ignore_index=True,
    )
    students = clean_students(raw["students"])
    mcat = clean_mcat(raw["mcat"], log)
    validate_relationships(applicants, students, mcat, log)

    tables = {
        "counties": counties,
        "applicants": applicants,
        "mcat_attempts": mcat,
        "students": students,
    }
    return tables, log
