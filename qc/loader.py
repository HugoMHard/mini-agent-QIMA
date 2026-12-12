import json
from pathlib import Path


class Report():
    def __init__(self, json_report_file: dict) -> None:

        self.json_report_file: dict = json_report_file
        self.report_uuid: str | None = None
        self.report_report_version: str | None = None
        self.report_site_code: str | None = None
        self.report_line_id: str | None = None
        self.report_sku: str | None = None
        self.report_total_products: int | None = None
        self.report_optical_fail: int | None = None
        self.report_major_defects_comment: str | None = None
        self.report_minor_defects_comment: str | None = None

    def read(self) -> None:
        """Copy the fields we need out of the raw json. Raises KeyError if one is missing."""
        header = self.json_report_file["header"]
        batch = self.json_report_file["production_run"]["batch_statistics"]
        notes = self.json_report_file["quality_assurance"]["human_audit_layer"]["audit_notes"]

        self.report_uuid = header["uuid"]
        self.report_report_version = header["report_version"]
        self.report_site_code = header["facility_data"]["site_code"]
        self.report_line_id = header["facility_data"]["line_id"]

        self.report_sku = self.json_report_file["production_run"]["sku"]
        self.report_total_products = batch["total_products"]

        self.report_optical_fail = self.json_report_file["quality_assurance"]["automated_scans"]["optical_fail"]
        self.report_major_defects_comment = notes["major_defects_comments"]
        self.report_minor_defects_comment = notes["minor_defects_comments"]

    def validate(self) -> None:
        """Check only what the pipeline relies on. Raises ValueError with the reason if invalid."""
        total = self.report_total_products
        optical_fail = self.report_optical_fail
        # bool is a subclass of int in Python, so True would pass isinstance(x, int)
        if isinstance(total, bool) or not isinstance(total, int):
            raise ValueError(f"report_total_products must be an integer, got {total!r}")
        if isinstance(optical_fail, bool) or not isinstance(optical_fail, int):
            raise ValueError(f"report_optical_fail must be an integer, got {optical_fail!r}")
        if total <= 0:
            raise ValueError(f"report_total_products must be > 0, got {total}")
        if optical_fail < 0:
            raise ValueError(f"report_optical_fail must be >= 0, got {optical_fail}")
        for name in ("report_uuid", "report_site_code", "report_sku",
                     "report_major_defects_comment", "report_minor_defects_comment"):
            if not isinstance(getattr(self, name), str):
                raise ValueError(f"{name} must be a string, got {getattr(self, name)!r}")


def load_report(path: str | Path) -> Report:
    """Read and validate one report file. Raises OSError, json.JSONDecodeError, KeyError or ValueError:
    the caller catches them per report so one broken file does not stop the whole batch."""
    report = Report(json.loads(Path(path).read_text(encoding="utf-8")))
    report.read()
    report.validate()
    return report
