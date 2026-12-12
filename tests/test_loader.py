import json
from collections.abc import Callable
from pathlib import Path

import pytest

from qc.loader import load_report

REPORTS = sorted((Path(__file__).resolve().parent.parent / "data" / "inspection_reports").glob("*.json"))


@pytest.mark.parametrize("path", REPORTS, ids=lambda p: p.stem)
def test_every_sample_report_loads(path: Path) -> None:
    report = load_report(path)
    assert report.report_site_code == path.stem
    assert report.report_total_products is not None and report.report_total_products > 0


def broken_copy(tmp_path: Path, change: Callable[[dict], object]) -> Path:
    data = json.loads(REPORTS[0].read_text())
    change(data)
    path = tmp_path / "broken.json"
    path.write_text(json.dumps(data))
    return path


def test_zero_total_is_refused(tmp_path: Path) -> None:
    path = broken_copy(tmp_path, lambda d: d["production_run"]["batch_statistics"].update(total_products=0))
    with pytest.raises(ValueError):
        load_report(path)


def test_missing_field_is_refused(tmp_path: Path) -> None:
    path = broken_copy(tmp_path, lambda d: d["quality_assurance"]["human_audit_layer"]["audit_notes"].pop("major_defects_comments"))
    with pytest.raises(KeyError):
        load_report(path)
