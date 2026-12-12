from html import escape
from pathlib import Path

from qc.extractor import Extraction
from qc.loader import Report
from qc.rules import THRESHOLDS

OUTBOX = Path(__file__).resolve().parent.parent / "outbox"
DEFAULT_RECIPIENT = "quality-alerts@example.com"


def build_alert(report: Report, extraction: Extraction, exceeded: dict[str, float],
                warnings: list[str]) -> tuple[str, str]:
    """Return the (subject, html body) of the alert. exceeded is the dict returned by rules.evaluate."""
    subject = f"[Quality alert] {report.report_site_code}: {', '.join(exceeded)} defect limit exceeded"
    lines = [f"Report <b>{report.report_site_code}</b> (line {report.report_line_id}, {report.report_sku}): "
             f"{report.report_total_products:,} units produced, {extraction.major or 0:,} major "
             f"and {extraction.minor or 0:,} minor defects found in the audit notes."]
    lines += [f"<b>{rule.capitalize()} defects</b>: {ratio:.2%} of production (limit {THRESHOLDS[rule]:.1%})"
              for rule, ratio in exceeded.items()]
    lines += [f'Audit note ({kind}): "{escape(quote)}"'
              for kind, quotes in extraction.evidence.items() for quote in quotes]
    lines += [f"<b>Please check</b>: {escape(warning)}" for warning in warnings]
    return subject, "<br>\n".join(lines)


def send_email(to: str, subject: str, body: str, outbox: Path = OUTBOX) -> None:
    """Stub: nothing is sent. The email is printed and added to outbox/sent_emails.html."""
    outbox.mkdir(exist_ok=True)
    with open(outbox / "sent_emails.html", "a", encoding="utf-8") as file:
        file.write(f"<p>To: {escape(to)}<br>Subject: {escape(subject)}</p>\n{body}\n<hr>\n")
    print(f"EMAIL to {to}: {subject}")
