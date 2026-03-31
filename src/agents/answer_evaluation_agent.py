"""
AnswerEvaluationAgent — evaluates a single candidate answer.

Single responsibility: given a question and answer, produce a rating,
explanation, knowledge gaps, and optional Gemini revalidation.
Does NOT store the answer or advance the question index (orchestrator does that).
"""

from agents.base import BaseAgent
from llm.openai_client import OpenAIClient
from llm.gemini_client import GeminiClient


class AnswerEvaluationAgent(BaseAgent):
    """Evaluate one candidate answer via OpenAI + Gemini."""

    def __init__(self):
        super().__init__()
        self.openai = OpenAIClient()
        self.gemini = GeminiClient()

    def execute(self, session: dict, question: dict, answer_text: str) -> dict:
        """
        Evaluate the answer against the question's ideal answer.

        Returns:
            {
                "rating": float,
                "explanation": str,
                "knowledge_gaps": [str],
                "gemini_rating": float | None,
                "gemini_explanation": str | None,
                "gemini_warning": dict | None,
            }
        """
        # Use Gemini-validated ideal answer if available
        ideal_answer = question.get("gemini_validated_ideal") or question["ideal_answer_guidance"]

        # Primary evaluation (OpenAI)
        evaluation = self.openai.evaluate_answer(
            question=question["question_text"],
            answer=answer_text,
            role=session["role"],
            experience_level=session["experience_level"],
            organization=session["organization"],
            category=question["category"],
            ideal_answer=ideal_answer,
        )

        # Secondary revalidation (Gemini)
        gemini_rating = None
        gemini_explanation = None
        gemini_warning = None

        gemini_result = self.gemini.revalidate_rating(
            role=session["role"],
            experience_level=session["experience_level"],
            question=question["question_text"],
            category=question["category"],
            answer=answer_text,
            openai_rating=evaluation["rating"],
            openai_explanation=evaluation["explanation"],
        )

        if gemini_result.success:
            gemini_rating = gemini_result.data.get("rating")
            gemini_explanation = gemini_result.data.get("explanation")
        else:
            gemini_warning = {
                "message": f"Gemini revalidation unavailable: {gemini_result.error}",
                "resolution": gemini_result.resolution_guidance,
            }

        return {
            "rating": evaluation["rating"],
            "explanation": evaluation["explanation"],
            "knowledge_gaps": evaluation.get("knowledge_gaps", []),
            "gemini_rating": gemini_rating,
            "gemini_explanation": gemini_explanation,
            "gemini_warning": gemini_warning,
        }
