import json
from pathlib import Path

from qc.extractor import extract
from qc.llm import LLMClient
from qc.loader import load_report
from qc.metrics import compute_metrics, summarize
from qc.notifier import DEFAULT_RECIPIENT, OUTBOX, build_alert, send_email
from qc.rules import check_consistency, evaluate

PROJECT_DIR = Path(__file__).resolve().parent
REPORTS_DIR = PROJECT_DIR / "data" / "inspection_reports"


def process_report(path: Path, client: LLMClient, outbox: Path = OUTBOX) -> dict:
    """Run the whole pipeline on one report and return one result row. Never raises."""
    row = {"report": path.stem, "status": "error", "error": None, "major": None, "minor": None,
           "confidence": None, "source": None, "latency_s": 0.0, "alert": False, "exceeded": [],
           "needs_review": True}
    try:
        report = load_report(path)
    except (OSError, ValueError, KeyError, TypeError) as exc:  # one broken file must not stop the other reports
        row["error"] = f"unreadable report: {exc}"
        return row
    total, optical_fail = report.report_total_products, report.report_optical_fail
    assert total is not None and optical_fail is not None  # guaranteed by Report.validate()

    extraction = extract(report.report_major_defects_comment or "", report.report_minor_defects_comment or "", client)
    row.update(status="error" if extraction.error else "ok", error=extraction.error, major=extraction.major,
               minor=extraction.minor, confidence=extraction.confidence, source=extraction.source,
               latency_s=extraction.latency_s)

    warnings = []
    if extraction.needs_review:
        warnings.append(extraction.error or "The LLM was not sure about a count: the ratios may be too low.")
    if extraction.major is not None and extraction.minor is not None:
        warnings += check_consistency(extraction.major, extraction.minor, optical_fail)

    # an unknown count is taken as 0, so the ratios are a minimum and can only miss an alert, not invent one
    exceeded = evaluate(extraction.major or 0, extraction.minor or 0, total)
    row.update(alert=bool(exceeded), exceeded=list(exceeded), needs_review=bool(warnings))
    if exceeded:
        subject, body = build_alert(report, extraction, exceeded, warnings)
        send_email(DEFAULT_RECIPIENT, subject, body, outbox)
    return row


def main() -> None:
    truth_path = PROJECT_DIR / "ground_truth.json"
    truth = json.loads(truth_path.read_text(encoding="utf-8")) if truth_path.exists() else {}
    (OUTBOX / "sent_emails.html").unlink(missing_ok=True)  # a rerun starts with a clean outbox

    client = LLMClient()
    rows = [process_report(path, client) for path in sorted(REPORTS_DIR.glob("*.json"))]
    metrics = compute_metrics(rows, truth)

    OUTBOX.mkdir(exist_ok=True)
    (OUTBOX / "results.json").write_text(json.dumps({"metrics": metrics, "reports": rows}, indent=2), encoding="utf-8")
    print("\n" + summarize(metrics))


if __name__ == "__main__":
    main()
