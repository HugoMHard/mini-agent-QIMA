THRESHOLDS = {"major": 0.01, "minor": 0.03, "overall": 0.035}

def ratio(n : int, total : int) -> float:
    """
    Calculate the ratio of n to total.

    Args:
        n (int): The numerator (a number of defect items, >= 0).
        total (int): The denominator (a number of items produced, > 0).

    Returns:
        float: The ratio of n to total.

    Raises:
        TypeError: If n or total is not an integer.
        ValueError: If n is negative or total is not strictly positive.
            A total of 0 is invalid data, not "0% of defects", so we refuse it
            instead of letting a broken report look like good news.
    """
    if not isinstance(n, int) or not isinstance(total, int):
        raise TypeError("Both n and total must be integers.")
    if n < 0:
        raise ValueError("n must be >= 0.")
    if total <= 0:
        raise ValueError("total must be > 0.")
    return n / total

def evaluate(major : int, minor : int, total : int) -> dict[str, float]:
    """
    Check the major, minor and overall (major + minor) defect ratios against their thresholds.
    A ratio must be strictly above its threshold to count as exceeded.

    Args:
        major (int): The count of major defect items.
        minor (int): The count of minor defect items.
        total (int): The total count of items produced.

    Returns:
        dict[str, float]: {rule: ratio} for every exceeded rule ("major", "minor", "overall").
            An empty dict means no alert.
    """
    ratios = {
        "major": ratio(major, total),
        "minor": ratio(minor, total),
        "overall": ratio(major + minor, total),
    }
    return {rule: r for rule, r in ratios.items() if r > THRESHOLDS[rule]}

def check_consistency(major : int, minor : int, optical_fail : int) -> list[str]:
    """
    Compare the defects counted by the human audit with the units rejected by the optical scan.
    The audit should not find more defective units than the scan rejected: if it does, it is
    either a typo in the notes or defects the scan missed, and a person should have a look.

    Args:
        major (int): The count of major defect items.
        minor (int): The count of minor defect items.
        optical_fail (int): The count of items rejected by the optical scan.

    Returns:
        list[str]: Warnings for the reader of the alert. Empty if the numbers are consistent.
    """
    human = major + minor
    if human > optical_fail:
        return [f"The audit notes count {human:,} defective units but the optical scan rejected only {optical_fail:,}: "
                "check the audit notes (typo, or defects the scan missed)."]
    return []
