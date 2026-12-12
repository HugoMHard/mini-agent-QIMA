# Quality Control Pipeline - Mini Agent

## Task Overview

Build an automated quality control pipeline that processes manufacturing inspection reports and alerts stakeholders when defect thresholds are exceeded.

## The Challenge

You have access to a collection of inspection reports stored as JSON files in the `data/inspection_reports/` directory. Each report contains production statistics and quality assurance findings from various manufacturing facilities.

Your task is to build a system that processes these reports and notifies stakholders when quality issues exceed acceptable levels.

## Defect Threshold Rules

An email alert should be sent to the stakeholder if **any** of the following conditions are met:

- Major defects exceed **1%** of total production
- Minor defects exceed **3%** of total production  
- Overall defects (major + minor) exceed **3.5%** of total production

## Requirements

- **Implement your solution in Python**
- Process all inspection reports in the `data/inspection_reports/` directory
- Extract defect counts from the free-text `audit_notes` fields **using an LLM integration** (note: the wording and format may vary between reports)
- Implement a `send_email()` function (a dummy/stub implementation that prints or logs the email content is acceptable)
- **Implement metrics to measure the performance of the tool itself** — specifically, how well your pipeline extracts, classifies, and processes the data (e.g., extraction accuracy, confidence scores, processing time). These metrics should be explainable to non-technical stakeholders (executives, operations managers) to support their decision-making. **Important:** These metrics evaluate the quality of the agent/tool you are building, *not* the manufacturing defect rates themselves.

### Implementation Notes

- You may use any Python libraries you find appropriate
- Code should be modular and testable
- If you need to use external API services, provide a clear configuration skeleton showing how API keys would be used, but ensure the code can run without requiring paid API access by mocking the API responses
- All parts that do not require API keys should be fully runnable
- **Important**: The provided data is only a sample. While all JSON fields will remain consistent across reports, the free text content (audit notes, descriptions, etc.) can vary significantly in format, style, and structure. Your solution should be robust and generalizable - do not overfit to the specific text patterns found in the sample reports

## What We're Looking For

- Your ability to explore and understand unfamiliar data structures
- Data extraction skills using modern techniques
- Clean, readable code
- Explainability to non-technical audiences
- Logical problem-solving approach

Good luck!


---

# My solution

## How to run

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python main.py     # processes every report in data/inspection_reports/
pytest             # 35 tests
```

`main.py` prints a short summary and writes `outbox/results.json` (one line per report) and `outbox/sent_emails.html` (the alert emails; `send_email()` is a stub, nothing is really sent).

**No API key needed.** Without a key, the LLM step replays the answers recorded in `mocks/llm_cache.json`. They were produced by a real call to Google Gemini on the 12 sample reports. A report whose text was never recorded gets no answer offline: it is sent to human review, never guessed.

**To use a real LLM:** copy `.env.example` to `.env` and set `GEMINI_API_KEY` (free key from Google AI Studio). Live answers are recorded in the same cache file. If the API fails (no network, quota, bad key), the call is retried, then the recorded answer is used if there is one. To use another provider, change `LLMClient._call_gemini` in `qc/llm.py`, the rest of the code does not depend on it.

## How it works

| File | Role |
|---|---|
| `qc/loader.py` | reads a report and checks the few fields the pipeline relies on |
| `qc/extractor.py` | prompt + one LLM call per report; returns the major and minor counts, a confidence level and the quotes used |
| `qc/rules.py` | the three thresholds (strictly above 1% / 3% / 3.5% of total production) and a consistency check |
| `qc/notifier.py` | builds and "sends" the alert email |
| `qc/metrics.py` | measures the tool itself |
| `main.py` | runs everything; a broken report is reported and skipped, it never stops the others |

Reasoning, assumptions and traps found in the data are in [remarks.md](remarks.md).

## Result on the sample reports

- 1 alert: **NA-CHI-021** (1,300 minor defects out of 6,100 units = 21.3%). The 11 other reports are under the limits.
- 2 reports flagged for a person to double-check: NA-CHI-021 and EU-PL-005, where the audit notes count more defective units than the optical scan rejected (probably a typo in the notes, "13 hundred" for example).

## Metrics on the tool (not on the factories)

The task asks for metrics that measure how well the pipeline extracts, classifies and processes the data, in terms that non-technical stakeholders can understand. These metrics do not describe the factories' defect rates: they tell an operations manager whether the tool can be trusted, and how much manual checking it still needs. They are computed at every run of `main.py`, printed in plain English at the end, and saved in `outbox/results.json`.

- **Reports processed without error**: how many reports went through the whole pipeline.
- **Reading accuracy**: how often the defect counts read by the LLM match the hand-checked answers in `ground_truth.json` (12 of 12 on the sample).
- **Reports to double-check**: how many reports a person still has to look at: the LLM was not sure, an answer was unusable, or the numbers contradict the optical scan. This shows how much manual work the tool still needs.
- **LLM calls and time**: live or replayed calls, average time per report.

## Limits

- Reading accuracy is measured on 12 reports only, and the notes in them are short. New wordings (other languages, long notes) were not tested.
- A report with an unknown count (the LLM answers "null") is counted as 0 for the thresholds and flagged for review, so it can miss an alert but never invent one. Reports flagged for review are listed in the summary and in `results.json`, but no email is sent for them yet.
- A report processed twice is processed twice (no deduplication by `uuid`), and `ground_truth.json` is keyed by site code rather than by `uuid`.
- The quotes returned by the LLM are shown in the email but not checked against the note. Checking them automatically would catch a hallucinated count or a note trying to steer the LLM.
- With an API key, every run calls the API again instead of reusing the recorded answers (the free tier allows 20 calls a day). If the live API fails, the run switches to the recorded answers for the remaining reports.
- The reports folder is fixed (`data/inspection_reports/`); files starting with `.` (e.g. macOS `._` files) are not skipped. The cache file is rewritten after each live call, without an atomic write.
- Dependency versions are not pinned in `requirements.txt`.
