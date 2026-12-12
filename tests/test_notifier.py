from pathlib import Path

from qc.extractor import Extraction
from qc.loader import load_report
from qc.notifier import build_alert, send_email
from qc.rules import evaluate

NA_CHI = Path(__file__).resolve().parent.parent / "data" / "inspection_reports" / "NA-CHI-021.json"


def test_alert_content() -> None:
    extraction = Extraction("cache", 0.0, None, 0, 1300, "medium",
                            {"minor": ["13 hundred units <b>exhibited</b> misalignment"]})
    subject, body = build_alert(load_report(NA_CHI), extraction, evaluate(0, 1300, 6100), ["check the notes"])
    assert "NA-CHI-021" in subject and "minor" in subject
    assert "<b>Minor defects</b>: 21.31%" in body
    assert "&lt;b&gt;exhibited" in body  # text coming from the report is escaped
    assert "check the notes" in body


def test_send_email_appends_to_the_outbox(tmp_path: Path) -> None:
    send_email("someone@example.com", "first", "<p>hi</p>", outbox=tmp_path)
    send_email("someone@example.com", "second", "<p>ho</p>", outbox=tmp_path)
    content = (tmp_path / "sent_emails.html").read_text()
    assert "first" in content and "second" in content
