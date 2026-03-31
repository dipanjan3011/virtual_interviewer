"""Tests for guardrail checkers."""

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from agents.guardrails.types import CheckType, Severity, Violation, GuardrailResult
from agents.guardrails.bias_checker import check_bias
from agents.guardrails.hallucination_checker import (
    check_evaluation_output,
    check_guidance_output,
    check_questions_output,
)


# ---------------------------------------------------------------------------
# GuardrailResult
# ---------------------------------------------------------------------------

class TestGuardrailResult:
    def test_empty_result(self):
        r = GuardrailResult(passed=True)
        assert r.passed
        assert not r.has_blocks
        assert r.warning_messages == []

    def test_result_with_block(self):
        v = Violation(check_type=CheckType.INPUT, category="toxicity",
                      detail="Toxic content", severity=Severity.BLOCK)
        r = GuardrailResult(passed=False, violations=[v])
        assert not r.passed
        assert r.has_blocks

    def test_result_with_warnings(self):
        w = Violation(check_type=CheckType.INPUT, category="bias",
                      detail="Possible gender bias", severity=Severity.WARN)
        r = GuardrailResult(passed=True, warnings=[w])
        assert r.passed
        assert r.warning_messages == ["Possible gender bias"]


# ---------------------------------------------------------------------------
# Bias Checker
# ---------------------------------------------------------------------------

class TestBiasChecker:
    def test_no_bias(self):
        violations = check_bias("Looking for a software engineer with 5 years of Python experience.",
                                CheckType.INPUT)
        assert violations == []

    def test_gender_bias(self):
        violations = check_bias("He should have strong leadership skills.",
                                CheckType.OUTPUT_QUESTIONS)
        assert len(violations) > 0
        assert any("gender" in v.detail for v in violations)
        assert all(v.severity == Severity.WARN for v in violations)

    def test_age_bias(self):
        violations = check_bias("We need young and energetic candidates only.",
                                CheckType.INPUT)
        assert len(violations) > 0
        assert any("age" in v.detail for v in violations)

    def test_empty_text(self):
        assert check_bias("", CheckType.INPUT) == []

    def test_multiple_bias_patterns(self):
        text = "She must be a young and energetic professional with Christian values"
        violations = check_bias(text, CheckType.INPUT)
        bias_types = {v.detail.split("(")[-1].rstrip(")") for v in violations}
        assert len(bias_types) >= 2  # at least gender + age or religion


# ---------------------------------------------------------------------------
# Hallucination Checker — Evaluation
# ---------------------------------------------------------------------------

class TestEvaluationHallucination:
    def test_valid_evaluation(self):
        evaluation = {
            "rating": 7.5,
            "explanation": "The answer demonstrates good understanding of microservices architecture.",
            "knowledge_gaps": ["container orchestration", "service mesh"],
        }
        violations = check_evaluation_output(evaluation)
        assert violations == []

    def test_rating_out_of_range(self):
        evaluation = {
            "rating": 15.0,
            "explanation": "Good answer with detailed examples.",
            "knowledge_gaps": [],
        }
        violations = check_evaluation_output(evaluation)
        assert len(violations) > 0
        assert any("rating" in v.detail.lower() for v in violations)

    def test_missing_explanation(self):
        evaluation = {
            "rating": 5.0,
            "explanation": "",
            "knowledge_gaps": [],
        }
        violations = check_evaluation_output(evaluation)
        assert len(violations) > 0

    def test_short_explanation(self):
        evaluation = {
            "rating": 5.0,
            "explanation": "OK",
            "knowledge_gaps": [],
        }
        violations = check_evaluation_output(evaluation)
        assert len(violations) > 0

    def test_invalid_gap_types(self):
        evaluation = {
            "rating": 5.0,
            "explanation": "The answer shows basic understanding but lacks depth.",
            "knowledge_gaps": [{"topic": "databases"}],  # should be strings
        }
        violations = check_evaluation_output(evaluation)
        assert len(violations) > 0


# ---------------------------------------------------------------------------
# Hallucination Checker — Guidance
# ---------------------------------------------------------------------------

class TestGuidanceHallucination:
    def test_valid_guidance(self):
        guidance = {
            "weak_areas": ["System design", "Concurrency"],
            "recommendations": ["Practice distributed systems design"],
            "topics_to_study": ["CAP theorem", "Event sourcing"],
            "pass_fail_reason": "The candidate scored 6.5/10 which is above the threshold.",
        }
        violations = check_guidance_output(guidance)
        assert violations == []

    def test_missing_required_fields(self):
        guidance = {"weak_areas": ["Design"]}
        violations = check_guidance_output(guidance)
        assert len(violations) > 0

    def test_short_reason(self):
        guidance = {
            "weak_areas": ["Design"],
            "recommendations": ["Study more"],
            "topics_to_study": ["Design patterns"],
            "pass_fail_reason": "Pass",
        }
        violations = check_guidance_output(guidance)
        assert len(violations) > 0


# ---------------------------------------------------------------------------
# Hallucination Checker — Questions
# ---------------------------------------------------------------------------

class TestQuestionsHallucination:
    def test_valid_questions(self):
        questions = [
            {"text": "Explain the difference between REST and GraphQL APIs.",
             "ideal_answer": "REST uses fixed endpoints while GraphQL allows clients to request specific data."},
        ]
        violations = check_questions_output(questions)
        assert violations == []

    def test_empty_question_text(self):
        questions = [
            {"text": "", "ideal_answer": "Some answer"},
        ]
        violations = check_questions_output(questions)
        assert len(violations) > 0

    def test_short_ideal_answer(self):
        questions = [
            {"text": "What is microservices architecture?", "ideal_answer": "Micro"},
        ]
        violations = check_questions_output(questions)
        assert len(violations) > 0
