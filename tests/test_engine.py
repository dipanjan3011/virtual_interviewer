"""
Tests for the interview scoring logic.

Tests scoring functions that don't require LLM keys.
"""

from interview.scoring import calculate_final_rating, determine_pass_fail


class TestScoring:
    def test_calculate_final_rating(self):
        assert calculate_final_rating([8.0, 7.0, 9.0]) == 8.0
        assert calculate_final_rating([10.0]) == 10.0
        assert calculate_final_rating([]) == 0.0

    def test_determine_pass_fail(self):
        assert determine_pass_fail(7.0) == "PASS"
        assert determine_pass_fail(6.0) == "PASS"
        assert determine_pass_fail(5.9) == "FAIL"
        assert determine_pass_fail(0.0) == "FAIL"
        assert determine_pass_fail(10.0) == "PASS"
