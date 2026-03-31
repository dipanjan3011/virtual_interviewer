"""
GuidanceAgent — generates post-interview guidance for the candidate.

Single responsibility: given a session's Q&A summary and average rating,
produce weak areas, recommendations, topics to study, and pass/fail reason.
"""

from agents.base import BaseAgent
from llm.openai_client import OpenAIClient


class GuidanceAgent(BaseAgent):
    """Generate comprehensive post-interview guidance."""

    def __init__(self):
        super().__init__()
        self.openai = OpenAIClient()

    def execute(self, session: dict, qa_summary: str, avg_rating: float) -> dict:
        """
        Generate overall guidance.

        Returns:
            {
                "weak_areas": [str],
                "recommendations": [str],
                "topics_to_study": [str],
                "pass_fail_reason": str,
            }
        """
        return self.openai.generate_overall_guidance(
            session=session,
            qa_summary=qa_summary,
            avg_rating=avg_rating,
        )
