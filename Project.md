# Project

Faculty are interested in using applicant data to predict success in medical school and have tasked you, the data analyst, to analyze. Feel free to use your strongest skillset. This could be a predictive model, a data dashboard, or a statistical analysis; it is up to you, and there is no wrong answer. Expect to spend 1-3 hours on the analysis, and some further time to prepare a 30-40 minute presentation on your results. There is no need to spend a large amount of time on this project, but feel free to discuss next steps if you had more time.

## Project Directory

### `students.csv`

| Column | Type | Description |
| --- | --- | --- |
| `user_id` | int | An identifier for the student |
| `graduated` | bool | If a student graduated (true) or failed out (false) |

> **Note:** Students who are currently enrolled are not included.

### `previous_applicants.csv` & `current_applicants.csv`

| Column | Type | Description |
| --- | --- | --- |
| `user_id` | int | An identifier for a previous or current applicant |
| `county` | string | The county the student is from |
| `rural` | bool | If a student grew up in a rural area (true) or not (false) |
| `admitted` | bool | If an applicant was admitted to medical school (not present in `current_applicants`) |

### `counties.csv`

| Column | Type | Description |
| --- | --- | --- |
| `Name` | string | The name of a county |
| `Service Area` | bool | If a county is within the service area of the medical school |

### `mcat.csv`

| Column | Type | Description |
| --- | --- | --- |
| `user_id` | int | An identifier for someone who took the MCAT |
| `attempt_number` | int | The attempt number for the exam |
| `mcat_score` | int | The score achieved on the MCAT exam, the standardized exam that every medical student takes before applying |

> **Note:** `user_id`s match between tables (e.g., `user_id` 1 in `students.csv` is the same person as `user_id` 1 in `mcat.csv`).

## Submission

Prior to the interview, please submit any code used for the analysis, along with presentation slides.

## Evaluation Criteria

Your project will be evaluated on the following:

- Code quality
- Data cleaning
- Quality of analysis
- Explanation of results (to experts and non-experts)
- Broader ethical/cultural discussion of the analysis
