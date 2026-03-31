"""
QuestionGenerationAgent — generates interview questions with cache check + Gemini validation.

Single responsibility: given a session, produce a list of interview questions.
Handles question bank caching (check → generate → validate → store).
Does NOT write to the session's questions table (orchestrator does that).
"""

from concurrent.futures import ThreadPoolExecutor, as_completed

from agents.base import BaseAgent
from config import settings
from db import crud
from llm.openai_client import OpenAIClient
from llm.gemini_client import GeminiClient


class QuestionGenerationAgent(BaseAgent):
    """Generate interview questions from role/JD/resume/weightage."""

    def __init__(self):
        super().__init__()
        self.openai = OpenAIClient()
        self.gemini = GeminiClient()

    def execute(self, session: dict) -> dict:
        """
        Generate questions for the given session.

        Returns:
            {
                "questions": [{"text", "category", "difficulty", "ideal_answer",
                               "source", "gemini_validated_ideal", "validation_status",
                               "question_bank_id"}],
                "gemini_warnings": [{"message", "resolution"}]
            }
        """
        role = session["role"]
        level = session["experience_level"]
        org = session["organization"]
        jd = session["job_description"]
        resume = session.get("resume_text")
        resume_w = session.get("resume_weightage", 50)
        jd_w = session.get("jd_weightage", 50)
        max_q = session.get("max_questions") or settings.max_questions
        gemini_warnings = []

        # Step 1: Check question bank cache (skip if resume present —
        # resume-based questions are personalized)
        if not resume:
            cached = crud.get_cached_questions(role, level, settings.question_bank_ttl_days)
            if len(cached) >= max_q:
                self.logger.info(f"Cache hit: {max_q} questions for {role} ({level})")
                questions = []
                for q in cached[:max_q]:
                    questions.append({
                        "text": q["question_text"],
                        "category": q["category"],
                        "difficulty": q["difficulty"],
                        "ideal_answer": q["ideal_answer_openai"],
                        "source": "general",
                        "gemini_validated_ideal": q["ideal_answer_gemini_validated"],
                        "validation_status": q["validation_status"],
                        "question_bank_id": q["id"],
                    })
                return {"questions": questions, "gemini_warnings": []}

        # Step 2: Generate fresh via OpenAI
        self.logger.info(f"Generating fresh questions for {role} ({level}) "
                         f"[resume_w={resume_w}%, jd_w={jd_w}%]")
        raw_questions = self.openai.generate_questions(
            role=role,
            experience_level=level,
            organization=org,
            job_description=jd,
            resume_text=resume,
            resume_weightage=resume_w,
            jd_weightage=jd_w,
            max_questions=max_q,
        )

        # Step 3: Validate each ideal answer with Gemini in parallel + store in bank
        trimmed = raw_questions[:max_q]

        def _validate(q):
            return self.gemini.validate_ideal_answer(
                role=role,
                experience_level=level,
                organization=org,
                question_text=q["text"],
                category=q["category"],
                ideal_answer=q["ideal_answer"],
            )

        # Run Gemini validations concurrently (max 5 at a time)
        gemini_results = [None] * len(trimmed)
        with ThreadPoolExecutor(max_workers=5) as pool:
            future_to_idx = {pool.submit(_validate, q): i for i, q in enumerate(trimmed)}
            for future in as_completed(future_to_idx):
                gemini_results[future_to_idx[future]] = future.result()

        questions = []
        for q, gemini_result in zip(trimmed, gemini_results):
            gemini_validated = None
            validation_status = "pending"
            validation_error = None

            if gemini_result.success:
                gemini_validated = gemini_result.data.get("validated_answer")
                validation_status = "validated"
            else:
                validation_status = "failed"
                validation_error = gemini_result.error
                if not gemini_warnings:
                    gemini_warnings.append({
                        "message": f"Gemini validation unavailable: {gemini_result.error}",
                        "resolution": gemini_result.resolution_guidance,
                    })

            # Upsert into question bank
            bank_id = crud.upsert_question_bank(
                role=role,
                experience_level=level,
                question_text=q["text"],
                category=q["category"],
                difficulty=q["difficulty"],
                ideal_answer_openai=q["ideal_answer"],
                ideal_answer_gemini_validated=gemini_validated,
                validation_status=validation_status,
                validation_error=validation_error,
            )

            questions.append({
                "text": q["text"],
                "category": q["category"],
                "difficulty": q["difficulty"],
                "ideal_answer": q["ideal_answer"],
                "source": q.get("source", "general"),
                "gemini_validated_ideal": gemini_validated,
                "validation_status": validation_status,
                "question_bank_id": bank_id,
            })

        return {"questions": questions, "gemini_warnings": gemini_warnings}
