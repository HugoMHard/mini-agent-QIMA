import logging
import re
from html import escape
from pathlib import Path

from qc.loader import Report
from qc.rules import THRESHOLDS

log = logging.getLogger(__name__)

PROJECT_DIR = Path(__file__).resolve().parent.parent
OUTBOX = PROJECT_DIR / "outbox"
DEFAULT_RECIPIENT = "quality-alerts@example.com"

RULE_LABELS = {
    "major": "Major defects",
    "minor": "Minor defects",
    "overall": "Overall defects (major + minor)",
}


def build_alert(report: Report, major: int, minor: int, exceeded: dict[str, float],
                evidence: dict[str, list[str]], review_notes: list[str]) -> tuple[str, str]:
    """Build the (subject, html body) of the alert for one report.

    Args:
        exceeded: {rule: ratio} as returned by rules.evaluate.
        evidence: quotes from the audit notes, by "major" / "minor".
        review_notes: warnings for the reader (low confidence, inconsistent numbers, ...).
    """
    subject = f"[Quality alert] {report.report_site_code}: defect threshold exceeded ({', '.join(exceeded)})"

    rules = "".join(
        f"<li><b>{RULE_LABELS[rule]}</b>: {r:.2%} of production (limit {THRESHOLDS[rule]:.1%})</li>"
        for rule, r in exceeded.items()
    )
    quotes = "".join(
        f'<li><b>{kind.capitalize()}</b>: "{escape(quote)}"</li>'
        for kind, kind_quotes in evidence.items() for quote in kind_quotes
    )
    review = "".join(f"<li>{escape(note)}</li>" for note in review_notes)

    body = (
        f"<p>Report <b>{escape(str(report.report_site_code))}</b> "
        f"(line {escape(str(report.report_line_id))}, product {escape(str(report.report_sku))}) "
        f"exceeds the defect limits.</p>"
        f"<p>Batch of {report.report_total_products:,} units. "
        f"Defective units found in the audit notes: <b>{major:,}</b> major and <b>{minor:,}</b> minor.</p>"
        f"<p><b>Limits exceeded</b></p><ul>{rules}</ul>"
        f"<p><b>What the audit notes say</b></p><ul>{quotes}</ul>"
    )
    if review_notes:
        body += f"<p><b>Please double-check</b></p><ul>{review}</ul>"
    return subject, body


def send_email(to: str, subject: str, body: str, outbox: Path = OUTBOX) -> Path:
    """Stub: nothing is sent. The email is logged and saved as an html file in outbox/.
    To send for real, replace the file writing by an smtplib / email API call."""
    outbox.mkdir(parents=True, exist_ok=True)
    name = re.sub(r"[^A-Za-z0-9]+", "_", subject).strip("_")[:80]
    path = outbox / f"{name}.html"
    path.write_text(f"<p>To: {escape(to)}<br>Subject: {escape(subject)}</p>\n{body}\n")
    log.info("EMAIL to=%s subject=%s (saved in %s)", to, subject, path)
    return path
