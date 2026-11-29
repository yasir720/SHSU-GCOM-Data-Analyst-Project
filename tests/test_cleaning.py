# Decisions made:
    # Tests run on copies of the raw files in a temporary folder. The real raw files are never touched.
    # Each bad-data test changes one thing in one file, so a failure points to a single rule.
    # Run from the project folder with: python3 -m pytest

import re
import shutil
from pathlib import Path

import pytest

from src import config
from src.cleaning import clean_all


# Helpers ------------------------------------------------------------------------------

@pytest.fixture
def raw_copy(tmp_path: Path) -> Path:
    # A fresh copy of the raw CSV files for each test.
    folder = tmp_path / "raw"
    shutil.copytree(config.RAW_DIR, folder)
    return folder


def edit_file(folder: Path, filename: str, old: str, new: str) -> None:
    # Replace the first match of old with new. Fails if old isn't found, so a test can't pass by accident.
    path = folder / filename
    text = path.read_text()
    assert old in text, f"{old!r} not found in {filename}"
    path.write_text(text.replace(old, new, 1))


# Clean data ---------------------------------------------------------------------------

def test_clean_data_loads_with_expected_counts():
    tables, log = clean_all(config.RAW_DIR)
    assert len(tables["counties"]) == 6
    assert len(tables["applicants"]) == 2000
    assert len(tables["mcat_attempts"]) == 4998
    assert len(tables["students"]) == 659
    assert not log.to_frame().empty


def test_county_names_are_standardized():
    tables, _ = clean_all(config.RAW_DIR)
    counties = set(tables["applicants"]["county"])
    assert counties <= set(tables["counties"]["county"])
    assert {"Gwinett", "worchester", "albany"}.isdisjoint(counties)


def test_current_applicants_have_no_admission_decision():
    tables, _ = clean_all(config.RAW_DIR)
    applicants = tables["applicants"]
    assert applicants.loc[applicants["cohort"] == "current", "admitted"].isna().all()
    assert applicants.loc[applicants["cohort"] == "previous", "admitted"].notna().all()


# Bad data stops the pipeline ------------------------------------------------------------

@pytest.mark.parametrize(
    "filename, old, new, message",
    [
        ("current_applicants.csv", "Gwinett", "Atlantis", "county names not found"),
        ("mcat.csv", "1,1,497", "1,1,600", "MCAT scores outside"),
        ("students.csv", "2,true", "2,yes", "unexpected boolean values"),
        ("students.csv", "2,true", ",true", "non-integer values"),
        ("mcat.csv", "2,1,500", "2,1,500\n2,1,501", "Duplicate (user_id, attempt_number)"),
        ("mcat.csv", "1,1,497", "1,2,497", "Non-consecutive attempt numbers"),
        ("students.csv", "2,true", "2,true\n1,true", "students were never admitted"),
        ("counties.csv", "Albany,true", "Albany,true\nalbany,false", "conflicting service-area flags"),
    ],
    ids=[
        "unknown county", "MCAT out of range", "bad boolean", "blank user_id",
        "duplicate attempt", "attempt gap", "student not admitted", "county flag conflict",
    ],
)
def test_bad_data_raises(raw_copy, filename, old, new, message):
    edit_file(raw_copy, filename, old, new)
    # re.escape treats the message as plain text, so characters like ( ) match literally.
    with pytest.raises(ValueError, match=re.escape(message)):
        clean_all(raw_copy)
