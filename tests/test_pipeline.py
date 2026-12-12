import json
from pathlib import Path

from main import REPORTS_DIR, process_report
from qc.llm import LLMClient
from qc.loader import load_report
from qc.metrics import compute_metrics, summarize
from qc.rules import evaluate

TRUTH = json.loads((Path(__file__).resolve().parent.parent / "ground_truth.json").read_text())


def run_all(tmp_path: Path) -> list[dict]:
    client = LLMClient(api_key="")  # offline: replays the recorded answers in mocks/llm_cache.json
    return [process_report(path, client, tmp_path) for path in sorted(REPORTS_DIR.glob("*.json"))]


def test_sample_reports_end_to_end(tmp_path: Path) -> None:
    rows = run_all(tmp_path)
    metrics = compute_metrics(rows, TRUTH)
    assert metrics["reports_ok"] == 12
    assert metrics["accuracy_correct"] == metrics["accuracy_checked"] == 12
    assert set(metrics["to_review"]) == {"NA-CHI-021", "EU-PL-005"}  # human count above the optical rejects
    assert "12 of 12" in summarize(metrics)


def test_alerts_match_the_hand_written_ground_truth(tmp_path: Path) -> None:
    # independent check: the rules applied to the hand-checked counts must give the same alerts
    expected = []
    for path in sorted(REPORTS_DIR.glob("*.json")):
        total = load_report(path).report_total_products
        assert total is not None
        if evaluate(TRUTH[path.stem]["major"], TRUTH[path.stem]["minor"], total):
            expected.append(path.stem)
    assert expected == ["NA-CHI-021"]
    assert [row["report"] for row in run_all(tmp_path) if row["alert"]] == expected
    assert "NA-CHI-021" in (tmp_path / "sent_emails.html").read_text()


def test_broken_report_does_not_stop_the_pipeline(tmp_path: Path) -> None:
    broken = tmp_path / "broken.json"
    broken.write_text("{not json")
    row = process_report(broken, LLMClient(api_key=""), tmp_path)
    assert row["status"] == "error" and row["needs_review"] and not row["alert"]
    assert compute_metrics([row], TRUTH)["reports_ok"] == 0


def test_report_that_is_not_an_object_does_not_crash(tmp_path: Path) -> None:
    odd = tmp_path / "odd.json"
    odd.write_text("[]")
    assert process_report(odd, LLMClient(api_key=""), tmp_path)["status"] == "error"


def test_failed_extractions_lower_the_accuracy() -> None:
    rows = [{"report": "A", "status": "ok", "major": 1, "minor": 0},
            {"report": "B", "status": "error", "major": None, "minor": None}]
    for row in rows:
        row.update(alert=False, needs_review=False, source="cache", latency_s=0.0)
    metrics = compute_metrics(rows, {"A": {"major": 1, "minor": 0}, "B": {"major": 2, "minor": 0}})
    assert (metrics["accuracy_correct"], metrics["accuracy_checked"]) == (1, 2)
