"""
GuardrailAgent — checks text for toxicity, bias, hallucination, offensive content.

Composes three checkers:
1. OpenAI Moderation API (toxicity, hate, harassment, violence)
2. Bias Checker (gendered language, age, race, religion, disability)
3. Hallucination Checker (structural validation of LLM outputs)
"""

from agents.base import BaseAgent
from agents.guardrails.types import CheckType, GuardrailResult, Severity
from agents.guardrails.moderation import check_moderation
from agents.guardrails.bias_checker import check_bias
from agents.guardrails.hallucination_checker import (
    check_evaluation_output,
    check_guidance_output,
    check_questions_output,
)
from config import settings


class GuardrailAgent(BaseAgent):
    """Single responsibility: validate content for safety and correctness."""

    def execute(self, **kwargs):
        """Not used directly — use the specific check methods below."""
        raise NotImplementedError("Use check_input/check_output_* methods")

    def check_input(self, text: str) -> GuardrailResult:
        """Check user-provided text (JD, resume, answers, notes) for safety."""
        if not settings.guardrails_enabled or not text:
            return GuardrailResult(passed=True)

        all_violations = []

        # Moderation API check
        all_violations.extend(check_moderation(text, CheckType.INPUT))

        # Bias check on inputs (JD text may contain biased requirements)
        all_violations.extend(check_bias(text, CheckType.INPUT))

        return self._build_result(all_violations)

    def check_output_questions(self, questions: list[dict]) -> GuardrailResult:
        """Check generated questions for bias and hallucination."""
        if not settings.guardrails_enabled or not questions:
            return GuardrailResult(passed=True)

        all_violations = []

        # Structural hallucination checks
        all_violations.extend(check_questions_output(questions))

        # Bias check on each question text
        for q in questions:
            text = q.get("text") or q.get("question_text", "")
            all_violations.extend(check_bias(text, CheckType.OUTPUT_QUESTIONS))

        # Moderation check on combined question text
        combined = " ".join(
            q.get("text") or q.get("question_text", "") for q in questions
        )
        all_violations.extend(check_moderation(combined, CheckType.OUTPUT_QUESTIONS))

        return self._build_result(all_violations)

    def check_output_evaluation(self, evaluation: dict) -> GuardrailResult:
        """Check evaluation output for hallucination and offensive content."""
        if not settings.guardrails_enabled:
            return GuardrailResult(passed=True)

        all_violations = []

        # Hallucination checks
        all_violations.extend(check_evaluation_output(evaluation))

        # Moderation on explanation text
        explanation = evaluation.get("explanation", "")
        all_violations.extend(check_moderation(explanation, CheckType.OUTPUT_EVALUATION))

        return self._build_result(all_violations)

    def check_output_guidance(self, guidance: dict) -> GuardrailResult:
        """Check guidance output for hallucination and quality."""
        if not settings.guardrails_enabled:
            return GuardrailResult(passed=True)

        all_violations = []
        all_violations.extend(check_guidance_output(guidance))

        # Moderation on pass/fail reason
        reason = guidance.get("pass_fail_reason", "")
        all_violations.extend(check_moderation(reason, CheckType.OUTPUT_GUIDANCE))

        return self._build_result(all_violations)

    def _build_result(self, violations: list) -> GuardrailResult:
        """Build a GuardrailResult from a list of violations."""
        blocks = [v for v in violations if v.severity == Severity.BLOCK]
        warns = [v for v in violations if v.severity == Severity.WARN]

        if blocks:
            self.logger.warning(f"Guardrail BLOCKED: {[v.detail for v in blocks]}")

        return GuardrailResult(
            passed=len(blocks) == 0,
            violations=blocks,
            warnings=warns,
        )
