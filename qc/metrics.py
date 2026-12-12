def compute_metrics(rows: list[dict], truth: dict[str, dict[str, int]]) -> dict:
    """Measure the tool itself (not the factories) from the result rows built by main.process_report.

    Args:
        rows: one dict per report ("report", "status", "major", "minor", "alert", "needs_review", "source", "latency_s").
        truth: hand-checked counts by site code, as in ground_truth.json. Reports not in it are not scored.
    """
    ok = [row for row in rows if row["status"] == "ok"]
    checked = [row for row in rows if row["report"] in truth]  # a failed extraction counts as a wrong answer
    correct = [row for row in checked
               if (row["major"], row["minor"]) == (truth[row["report"]]["major"], truth[row["report"]]["minor"])]
    return {
        "reports_total": len(rows),
        "reports_ok": len(ok),
        "accuracy_checked": len(checked),
        "accuracy_correct": len(correct),
        "alerts": [row["report"] for row in rows if row["alert"]],
        "to_review": [row["report"] for row in rows if row["needs_review"]],
        "llm_calls_live": sum(row["source"] == "live" for row in rows),
        "answers_replayed": sum(row["source"] == "cache" for row in rows),
        "avg_llm_seconds": sum(row["latency_s"] for row in rows) / len(rows) if rows else 0.0,
    }


def summarize(metrics: dict) -> str:
    """The metrics in plain English, for people who do not read code."""
    total = metrics["reports_total"]
    lines = [
        f"Reports processed without error: {metrics['reports_ok']} of {total}.",
        f"Reports a person should double-check: {len(metrics['to_review'])} of {total} {metrics['to_review']}.",
        f"Alerts sent: {len(metrics['alerts'])} {metrics['alerts']}.",
    ]
    if metrics["accuracy_checked"]:
        lines.insert(1, f"Reading accuracy: the defect counts match the hand-checked answers for "
                        f"{metrics['accuracy_correct']} of {metrics['accuracy_checked']} reports.")
    else:
        lines.insert(1, "Reading accuracy: not measured, no hand-checked answers for these reports.")
    lines.append(f"LLM calls made: {metrics['llm_calls_live']} live, {metrics['answers_replayed']} replayed from recorded answers "
                 f"(average {metrics['avg_llm_seconds']:.1f} s per report).")
    return "\n".join(lines)
