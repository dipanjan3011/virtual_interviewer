"""Tests for agent classes (unit-level, no LLM calls)."""

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import pytest

from agents.base import BaseAgent
from agents.guardrail_agent import GuardrailAgent
from agents.guardrails.types import GuardrailResult
from agents.resume_parsing_agent import ResumeParsingAgent
from agents.orchestrator import SessionOrchestrator, GuardrailBlockError


# ---------------------------------------------------------------------------
# BaseAgent
# ---------------------------------------------------------------------------

class TestBaseAgent:
    def test_cannot_instantiate_directly(self):
        with pytest.raises(TypeError):
            BaseAgent()


# ---------------------------------------------------------------------------
# ResumeParsingAgent
# ---------------------------------------------------------------------------

class TestResumeParsingAgent:
    def setup_method(self):
        self.parser = ResumeParsingAgent()

    def test_parse_txt(self):
        text = self.parser.execute(file_bytes=b"Python developer", filename="resume.txt")
        assert text == "Python developer"

    def test_parse_txt_utf8_errors(self):
        # Binary data should be handled gracefully
        text = self.parser.execute(file_bytes=b"\xff\xfeHello", filename="resume.txt")
        assert "Hello" in text

    def test_parse_unknown_extension(self):
        text = self.parser.execute(file_bytes=b"Some content", filename="resume.md")
        assert text == "Some content"

    def test_doc_format_rejected(self):
        with pytest.raises(ValueError, match="Legacy .doc format"):
            self.parser.execute(file_bytes=b"binary", filename="resume.doc")

    def test_empty_filename_treated_as_text(self):
        text = self.parser.execute(file_bytes=b"content", filename="")
        assert text == "content"


# ---------------------------------------------------------------------------
# GuardrailAgent
# ---------------------------------------------------------------------------

class TestGuardrailAgent:
    def setup_method(self):
        self.agent = GuardrailAgent()

    def test_check_input_empty(self):
        result = self.agent.check_input("")
        assert result.passed

    def test_check_input_clean_text(self):
        result = self.agent.check_input("Looking for a software engineer with Python experience.")
        assert result.passed

    def test_check_input_biased(self):
        result = self.agent.check_input("He should be young and energetic.")
        # Should have warnings (bias is WARN severity, not BLOCK)
        assert result.passed  # bias doesn't block
        assert len(result.warnings) > 0

    def test_check_output_questions_valid(self):
        questions = [
            {"text": "Explain REST APIs", "ideal_answer": "REST uses HTTP methods for CRUD operations on resources."},
        ]
        result = self.agent.check_output_questions(questions)
        assert result.passed

    def test_check_output_evaluation_valid(self):
        evaluation = {
            "rating": 7.0,
            "explanation": "The candidate provided a solid answer with good examples.",
            "knowledge_gaps": ["caching strategies"],
        }
        result = self.agent.check_output_evaluation(evaluation)
        assert result.passed

    def test_check_output_evaluation_bad_rating(self):
        evaluation = {
            "rating": 15.0,
            "explanation": "Good answer.",
            "knowledge_gaps": [],
        }
        result = self.agent.check_output_evaluation(evaluation)
        # Hallucination checker should flag the out-of-range rating
        assert len(result.warnings) > 0 or not result.passed

    def test_check_output_guidance_valid(self):
        guidance = {
            "weak_areas": ["System Design"],
            "recommendations": ["Practice design patterns"],
            "topics_to_study": ["SOLID principles"],
            "pass_fail_reason": "Candidate scored 7.5/10 which is above the threshold of 6.0.",
        }
        result = self.agent.check_output_guidance(guidance)
        assert result.passed


# ---------------------------------------------------------------------------
# SessionOrchestrator
# ---------------------------------------------------------------------------

class TestOrchestrator:
    def test_instantiation(self):
        orch = SessionOrchestrator()
        assert orch.guardrail is not None
        assert orch.resume_parser is not None
        assert orch.question_gen is not None
        assert orch.answer_eval is not None
        assert orch.finalizer is not None

    def test_execute_raises(self):
        orch = SessionOrchestrator()
        with pytest.raises(NotImplementedError):
            orch.execute()

    def test_parse_resume_txt(self):
        orch = SessionOrchestrator()
        result = orch.parse_resume(b"Python developer with 5 years experience", "resume.txt")
        assert result["resume_text"] == "Python developer with 5 years experience"

    def test_parse_resume_doc_rejected(self):
        orch = SessionOrchestrator()
        with pytest.raises(ValueError, match="Legacy .doc format"):
            orch.parse_resume(b"binary", "resume.doc")


# ---------------------------------------------------------------------------
# GuardrailBlockError
# ---------------------------------------------------------------------------

class TestGuardrailBlockError:
    def test_error_message(self):
        from agents.guardrails.types import Violation, Severity, CheckType
        v = Violation(check_type=CheckType.INPUT, category="toxicity",
                      detail="Toxic content detected", severity=Severity.BLOCK)
        result = GuardrailResult(passed=False, violations=[v])
        error = GuardrailBlockError(result)
        assert "Toxic content detected" in str(error)
        assert error.result is result
