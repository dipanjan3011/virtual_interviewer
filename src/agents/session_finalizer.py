"""
SessionFinalizer — calculates final score, builds Q&A summary, triggers guidance.

Single responsibility: given a session_id, compute the final interview result
including rating, pass/fail, and overall guidance.
Does NOT update the session in DB (orchestrator does that).
"""

from agents.base import BaseAgent
from agents.guidance_agent import GuidanceAgent
from db import crud
from interview.scoring import calculate_final_rating, determine_pass_fail


class SessionFinalizer(BaseAgent):
    """Calculate final score and generate post-interview guidance."""

    def __init__(self):
        super().__init__()
        self.guidance_agent = GuidanceAgent()

    def execute(self, session_id: str) -> dict:
        """
        Finalize the interview session.

        Returns:
            {
                "final_rating": float,
                "pass_fail": str,
                "guidance": dict,
            }
        """
        session = crud.get_session(session_id)
        if not session:
            raise ValueError(f"Session {session_id} not found")

        answers = crud.list_answers(session_id)
        questions = crud.list_questions(session_id)

        # Calculate final rating from answered (non-skipped) questions
        ratings = [a["rating"] for a in answers if a["rating"] is not None]
        final_rating = calculate_final_rating(ratings)
        pass_fail = determine_pass_fail(final_rating)

        # Build Q&A summary for guidance generation
        qa_lines = []
        for q in questions:
            answer = crud.get_answer_for_question(q["id"])
            if answer and answer["answer_text"] != "[SKIPPED]":
                qa_lines.append(
                    f"Q{q['question_index']+1} [{q['category']}] ({q['difficulty']}): "
                    f"{q['question_text']}\n"
                    f"Answer: {answer['answer_text']}\n"
                    f"Rating: {answer['rating']}/10\n"
                    f"Feedback: {answer['rating_explanation']}\n"
                )
            elif answer:
                qa_lines.append(
                    f"Q{q['question_index']+1} [{q['category']}] ({q['difficulty']}): "
                    f"{q['question_text']}\n"
                    f"Answer: SKIPPED\n"
                )

        qa_summary = "\n".join(qa_lines)

        # Generate overall guidance
        guidance = self.guidance_agent.execute(
            session=session,
            qa_summary=qa_summary,
            avg_rating=final_rating,
        )

        return {
            "final_rating": final_rating,
            "pass_fail": pass_fail,
            "guidance": guidance,
        }
