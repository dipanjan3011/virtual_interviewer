"""
SessionOrchestrator — coordinates all agents and enforces guardrails at every boundary.

This is the single entry point called by routes.py. It replaces the monolithic
InterviewEngine with a pipeline of focused agents.
"""

from datetime import datetime, timezone

from agents.base import BaseAgent
from agents.guardrail_agent import GuardrailAgent
from agents.resume_parsing_agent import ResumeParsingAgent
from agents.question_generation_agent import QuestionGenerationAgent
from agents.answer_evaluation_agent import AnswerEvaluationAgent
from agents.session_finalizer import SessionFinalizer
from agents.guardrails.types import GuardrailResult
from db import crud
from interview.scoring import determine_pass_fail


class GuardrailBlockError(Exception):
    """Raised when a guardrail check blocks an operation."""

    def __init__(self, result: GuardrailResult):
        self.result = result
        details = "; ".join(v.detail for v in result.violations)
        super().__init__(f"Content blocked by guardrails: {details}")


class SessionOrchestrator(BaseAgent):
    """Coordinate all agents with guardrail enforcement at every boundary."""

    def __init__(self):
        super().__init__()
        self.guardrail = GuardrailAgent()
        self.resume_parser = ResumeParsingAgent()
        self.question_gen = QuestionGenerationAgent()
        self.answer_eval = AnswerEvaluationAgent()
        self.finalizer = SessionFinalizer()

    def execute(self, **kwargs):
        raise NotImplementedError("Use specific methods: generate_questions, evaluate_answer, etc.")

    def parse_resume(self, file_bytes: bytes, filename: str) -> dict:
        """
        Parse a resume file and check content for safety.

        Returns: {"resume_text": str, "guardrail_warnings": [str]}
        """
        # Parse
        text = self.resume_parser.execute(file_bytes=file_bytes, filename=filename)

        # Guardrail check on extracted text
        result = self.guardrail.check_input(text)
        if result.has_blocks:
            raise GuardrailBlockError(result)

        return {
            "resume_text": text,
            "guardrail_warnings": result.warning_messages,
        }

    def generate_questions(self, session_id: str) -> dict:
        """
        Generate questions with guardrail checks on inputs and outputs.

        Returns: {"questions": [...], "gemini_warnings": [...], "guardrail_warnings": [...]}
        """
        session = crud.get_session(session_id)
        if not session:
            raise ValueError(f"Session {session_id} not found")

        guardrail_warnings = []

        # Guardrail: check JD input
        if session.get("job_description"):
            result = self.guardrail.check_input(session["job_description"])
            if result.has_blocks:
                raise GuardrailBlockError(result)
            guardrail_warnings.extend(result.warning_messages)

        # Guardrail: check resume input
        if session.get("resume_text"):
            result = self.guardrail.check_input(session["resume_text"])
            if result.has_blocks:
                raise GuardrailBlockError(result)
            guardrail_warnings.extend(result.warning_messages)

        # Generate questions
        gen_result = self.question_gen.execute(session=session)

        # Guardrail: check generated questions
        result = self.guardrail.check_output_questions(gen_result["questions"])
        guardrail_warnings.extend(result.warning_messages)

        # Store questions in DB
        for i, q in enumerate(gen_result["questions"]):
            crud.create_question(
                session_id=session_id,
                question_index=i,
                question_text=q["text"],
                category=q["category"],
                difficulty=q["difficulty"],
                ideal_answer_guidance=q["ideal_answer"],
                gemini_validated_ideal=q.get("gemini_validated_ideal"),
                validation_status=q.get("validation_status", "pending"),
                source=q.get("source", "general"),
                question_bank_id=q.get("question_bank_id"),
            )

        total = len(gen_result["questions"])
        crud.update_session(session_id, status="in_progress", total_questions=total)

        return {
            "questions": crud.list_questions(session_id),
            "gemini_warnings": gen_result.get("gemini_warnings", []),
            "guardrail_warnings": guardrail_warnings,
        }

    def evaluate_answer(self, session_id: str, answer_text: str,
                        input_method: str = "text") -> dict:
        """
        Evaluate an answer with guardrail checks on input and output.

        Returns evaluation result with ratings, gaps, and warning info.
        """
        session = crud.get_session(session_id)
        if not session:
            raise ValueError(f"Session {session_id} not found")

        question = crud.get_question_by_index(session_id, session["current_question_index"])
        if not question:
            raise ValueError("No current question found")

        guardrail_warnings = []

        # Guardrail: check answer input
        result = self.guardrail.check_input(answer_text)
        if result.has_blocks:
            raise GuardrailBlockError(result)
        guardrail_warnings.extend(result.warning_messages)

        # Evaluate
        eval_result = self.answer_eval.execute(
            session=session,
            question=question,
            answer_text=answer_text,
        )

        # Guardrail: check evaluation output
        result = self.guardrail.check_output_evaluation(eval_result)
        guardrail_warnings.extend(result.warning_messages)

        # Store answer in DB
        crud.create_answer(
            question_id=question["id"],
            session_id=session_id,
            answer_text=answer_text,
            input_method=input_method,
            rating=eval_result["rating"],
            rating_explanation=eval_result["explanation"],
            gemini_rating=eval_result.get("gemini_rating"),
            gemini_explanation=eval_result.get("gemini_explanation"),
            knowledge_gaps=eval_result.get("knowledge_gaps", []),
        )

        # Advance question index
        next_index = session["current_question_index"] + 1
        is_last = next_index >= session["total_questions"]

        if not is_last:
            crud.update_session(session_id, current_question_index=next_index)

        return {
            "rating": eval_result["rating"],
            "explanation": eval_result["explanation"],
            "knowledge_gaps": eval_result.get("knowledge_gaps", []),
            "gemini_rating": eval_result.get("gemini_rating"),
            "gemini_explanation": eval_result.get("gemini_explanation"),
            "gemini_warning": eval_result.get("gemini_warning"),
            "is_last_question": is_last,
            "question_index": session["current_question_index"],
            "guardrail_warnings": guardrail_warnings,
        }

    def skip_question(self, session_id: str) -> dict:
        """Skip the current question — no LLM calls, no guardrails needed."""
        session = crud.get_session(session_id)
        if not session:
            raise ValueError(f"Session {session_id} not found")

        question = crud.get_question_by_index(session_id, session["current_question_index"])

        if question:
            crud.create_answer(
                question_id=question["id"],
                session_id=session_id,
                answer_text="[SKIPPED]",
                input_method="text",
                rating=0.0,
                rating_explanation="Question was skipped by the candidate.",
                knowledge_gaps=[],
            )

        next_index = session["current_question_index"] + 1
        is_last = next_index >= session["total_questions"]

        if not is_last:
            crud.update_session(session_id, current_question_index=next_index)

        return {"is_last_question": is_last, "skipped_index": session["current_question_index"]}

    def finalize_session(self, session_id: str) -> dict:
        """Finalize the interview with guardrail checks on guidance output."""
        # Compute scores and generate guidance
        final_result = self.finalizer.execute(session_id)

        guardrail_warnings = []

        # Guardrail: check guidance output
        if final_result.get("guidance"):
            result = self.guardrail.check_output_guidance(final_result["guidance"])
            guardrail_warnings.extend(result.warning_messages)

        # Update session in DB
        now = datetime.now(timezone.utc).isoformat()
        crud.update_session(
            session_id,
            status="completed",
            final_rating=final_result["final_rating"],
            pass_fail=final_result["pass_fail"],
            pass_fail_reason=final_result["guidance"].get("pass_fail_reason", ""),
            overall_guidance=final_result["guidance"],
            completed_at=now,
        )

        return final_result

    def validate_session(self, session_id: str, decision: str,
                         notes: str = "", override_rating: float = None) -> dict:
        """Human validation with guardrail check on notes."""
        session = crud.get_session(session_id)
        if not session:
            raise ValueError(f"Session {session_id} not found")

        # Guardrail: check validator notes
        if notes:
            result = self.guardrail.check_input(notes)
            if result.has_blocks:
                raise GuardrailBlockError(result)

        now = datetime.now(timezone.utc).isoformat()
        update_fields = {
            "validator_decision": decision,
            "validator_notes": notes,
            "validated_at": now,
            "status": "validated",
        }

        if decision == "overridden" and override_rating is not None:
            update_fields["final_rating"] = override_rating
            update_fields["pass_fail"] = determine_pass_fail(override_rating)

        crud.update_session(session_id, **update_fields)
        return crud.get_session(session_id)
