from pathlib import Path

from qc.loader import load_report
from qc.notifier import build_alert, send_email
from qc.rules import evaluate

NA_CHI = Path(__file__).resolve().parent.parent / "data" / "inspection_reports" / "NA-CHI-021.json"


def test_alert_content() -> None:
    report = load_report(NA_CHI)
    exceeded = evaluate(0, 1300, 6100)
    subject, body = build_alert(report, 0, 1300, exceeded,
                                {"minor": ['13 hundred units <b>exhibited</b> slight misalignment']},
                                ["check the audit notes"])
    assert "NA-CHI-021" in subject and "minor" in subject
    assert "<b>Minor defects</b>: 21.31%" in body
    assert "&lt;b&gt;exhibited" in body  # text coming from the report is escaped
    assert "check the audit notes" in body


def test_send_email_saves_a_file(tmp_path: Path) -> None:
    path = send_email("someone@example.com", "[Quality alert] X: test", "<p>hi</p>", outbox=tmp_path)
    assert path.parent == tmp_path
    content = path.read_text()
    assert "someone@example.com" in content and "<p>hi</p>" in content
