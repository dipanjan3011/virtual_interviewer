"""
Scoring and pass/fail logic for interviews.
"""

from config import settings


def calculate_final_rating(ratings: list[float]) -> float:
    """Calculate the average rating from all answered questions."""
    if not ratings:
        return 0.0
    return round(sum(ratings) / len(ratings), 1)


def determine_pass_fail(final_rating: float) -> str:
    """Determine PASS or FAIL based on the threshold."""
    return "PASS" if final_rating >= settings.pass_threshold else "FAIL"
