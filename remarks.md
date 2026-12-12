# Remarks and assumptions

Notes I took while exploring the data, before and during the implementation. Some of the points below are assumptions: I tried to say each time what they are based on.

## 1. Understanding the reports

- `report_version` goes from 1.2.4 to 1.3.3 and every report has a different `uuid`. My reading is that it is the version of the report format (or of the software producing it), not a revision number of the same report.
- The number at the end of `site_code` (e.g. `APAC-SGP-003`) looks like a facility number, not a version.
- `total_products` is what was actually produced, not a target: `optical_pass + optical_fail = total_products` in all 12 reports. `target_yield` is the expected number of good units; it is not used by the alert rules.
- Environmental logs, logistics, machine uptime and supervisor sign-off are not needed for the rules. I kept them out of the pipeline.

## 2. Which numbers go into the rules

- Major and minor counts come only from the free-text audit notes (LLM extraction).
- **Overall = major + minor**, as written in the README. My first idea was to use `optical_fail` as the "overall" count, since the optical scan detects defects without classifying them. I dropped it: the README defines overall explicitly, and major/minor are disjoint categories. The 3.5% rule catches the case where both are under their own threshold but the sum is too high (e.g. 0.9% + 2.8%).
- `optical_fail` is used as a **consistency check** instead (see section 3).
- "Exceed" is read as strictly greater than (`>`). On the sample data, `>` or `>=` gives the same result.

## 3. Are the human counts sample-based?

The human audit uses ISO 2859-1 AQL sampling, so I asked myself whether "11 units failed" means 11 in the sample, which would have to be scaled up to the whole lot.

I concluded no, and treat the counts as absolute numbers over the lot:
- For a lot of ~9,000 units, the sample is around 200 units. If the 45 units of APAC-SGP-003 were out of the sample, the defect rate would be ~22%, while the optical scan finds 1.8% on the whole lot.
- NA-CHI-021 reports 1,300 defects, more than any sample size.
- The README asks for a percentage "of total production".

My hypothesis on how the counts are produced: QC operators review all optical rejects, and line operators also bring to QC the units where they spot a defect by eye. This explains why human counts are usually below `optical_fail`, but can sometimes be above it (EU-PL-005: 103 vs 59, NA-CHI-021: 1,300 vs 71). So "human count > optical_fail" is flagged for review, not treated as an error.

## 4. Free-text traps found in the sample

| Report | Text | Expected count |
|---|---|---|
| EU-AMS-019 | "A single unit" / "A dozen units" | 1 / 12 |
| EU-PL-005 | "A hundred units" | 100 |
| NA-AUS-009 | "Half a dozen units" | 6 |
| NA-SEA-014 | "The observation that we did did not find any critical failures" | 0 |
| APAC-PN-021 | "None" | 0 |
| NA-CHI-021 | "13 hundred units ... corrected on line" | 1,300 |

Other cases I expect in unseen data: counts split across sentences ("11 for X, 12 for Y, of which 6 also had Z": the 6 must not be counted twice), and non-integer counts. A non-integer number of units is a data problem, so it is flagged for review rather than rounded.

## 5. NA-CHI-021

"13 hundred" could be a typo for 13. I extract the text literally (1,300 means 21% minor defects, so an alert), and the report is also flagged because 1,300 is far above the 71 optical rejects.

"Corrected on line" means the units were reworked. I still send the alert: the thresholds measure the quality of the production process, not of what is shipped. A line producing 21% misaligned connectors has a problem even if they are fixed by hand. The tool does not decide to stop anything: it notifies, and the email includes the quote so the person reading it can decide.

## 6. Design choices

- **One LLM call per report**, extracting major and minor together. I considered sending all reports in a single prompt to save calls, but one malformed answer would break the whole batch, and reports could contaminate each other. At this volume the cost is negligible; at scale, a provider batch API would be the way to go.
- The LLM returns, for each category, the count, a confidence level and the **list of quotes** it used. This makes every number checkable by a human in a few seconds.
- The LLM output is validated against a schema before use. Anything invalid goes to human review instead of being guessed.

## 7. LLM and mocks: methodology

- I ran the extraction on the sample reports with a real LLM (Google Gemini, free tier).
- Every live response is recorded in `mocks/llm_cache.json`, keyed by the exact prompt. Without an API key (or without network), the pipeline replays these recorded responses, so it runs fully offline on the sample data.
- A prompt that was never recorded (new report, or changed prompt) gets no answer offline: the report goes to human review. I chose not to write a regex/keyword parser as a fallback: it would pass on the 12 samples but would be exactly the overfitting the README warns about.
- To run it live, copy `.env.example` to `.env` and set `GEMINI_API_KEY`.

## 8. Metrics on the tool itself

- **Reading accuracy**: extracted counts compared to a small hand-labelled ground truth (`ground_truth.json`).
- **Human review rate**: share of reports flagged (low confidence, inconsistency with optical rejects, invalid output). For a supervisor, this is roughly how much manual checking the tool still needs.
- **Coverage**: reports processed without error.
- **Operations**: processing time per report, number of LLM calls, live vs recorded responses.

## 9. Possible improvements (not done)

- Skip reports already processed (by `uuid`) to make reruns idempotent.
- Feedback from QC operators when an extraction was wrong, to grow the ground truth over time.
