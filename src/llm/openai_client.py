"""
OpenAI client wrapper for the Virtual Interviewer.

Handles question generation, answer evaluation, and overall guidance.
All responses use JSON mode for reliable parsing.
"""

import json
import logging

from openai import OpenAI

from config import settings, EXPERIENCE_LEVELS
from llm.prompts import QUESTION_GENERATION, ANSWER_EVALUATION, OVERALL_GUIDANCE

logger = logging.getLogger(__name__)


def _build_level_context(experience_level: str) -> str:
    """Build a context block describing what is expected at this experience level."""
    level = EXPERIENCE_LEVELS.get(experience_level)
    if not level:
        return f"Experience Level: {experience_level}"
    return (
        f"EXPERIENCE LEVEL CONTEXT — {experience_level} ({level['years']} years):\n"
        f"- Profile: {level['description']}\n"
        f"- Question depth: {level['question_depth']}\n"
        f"- Expected scope: {level['expected_scope']}"
    )


class OpenAIClient:
    """Wrapper around OpenAI API for interview operations."""

    def __init__(self):
        self.client = OpenAI(api_key=settings.openai_api_key)
        self.model = settings.openai_model

    def _call(self, prompt: str) -> dict:
        """Make an OpenAI API call with JSON response format."""
        response = self.client.chat.completions.create(
            model=self.model,
            messages=[{"role": "user", "content": prompt}],
            response_format={"type": "json_object"},
            temperature=0.7,
        )
        return json.loads(response.choices[0].message.content)

    def generate_questions(self, role: str, experience_level: str,
                           organization: str, job_description: str = None,
                           resume_text: str = None,
                           resume_weightage: int = 50,
                           jd_weightage: int = 50,
                           max_questions: int = 15) -> list[dict]:
        """Generate interview questions with ideal answers, distributed by weightage."""
        jd_section = f"Job Description:\n{job_description}" if job_description else "No specific job description provided."

        resume_section = ""
        if resume_text:
            resume_section = f"Candidate's Resume:\n{resume_text}"
        else:
            resume_section = "No resume provided."

        # Build weightage instruction
        if resume_text and job_description:
            resume_q = round(max_questions * resume_weightage / 100)
            jd_q = max_questions - resume_q
            weightage_section = (
                f"QUESTION DISTRIBUTION: Generate approximately {resume_q} questions "
                f"based on the candidate's resume (testing their claimed skills and experience) "
                f"and approximately {jd_q} questions based on the job description requirements. "
                f"This reflects a {resume_weightage}% resume / {jd_weightage}% JD weightage."
            )
        elif resume_text:
            resume_q = round(max_questions * resume_weightage / 100)
            role_q = max_questions - resume_q
            weightage_section = (
                f"QUESTION DISTRIBUTION: Generate approximately {resume_q} questions "
                f"based on the candidate's resume (testing their claimed skills and experience) "
                f"and approximately {role_q} questions based on the role description and general expectations "
                f"for a {experience_level}-level {role}. "
                f"This reflects a {resume_weightage}% resume / {100 - resume_weightage}% role description weightage."
            )
        elif job_description:
            weightage_section = (
                "Focus questions primarily on the job description requirements."
            )
        else:
            weightage_section = (
                "Generate general interview questions appropriate for the role and level."
            )

        prompt = QUESTION_GENERATION.format(
            organization=organization,
            max_questions=max_questions,
            experience_level=experience_level,
            role=role,
            level_context=_build_level_context(experience_level),
            jd_section=jd_section,
            resume_section=resume_section,
            weightage_section=weightage_section,
        )

        result = self._call(prompt)
        questions = result.get("questions", [])
        logger.info(f"Generated {len(questions)} questions for {role} ({experience_level})")
        return questions

    def evaluate_answer(self, question: str, answer: str, role: str,
                        experience_level: str, organization: str,
                        category: str, ideal_answer: str) -> dict:
        """Evaluate a candidate's answer and return rating + explanation."""
        prompt = ANSWER_EVALUATION.format(
            experience_level=experience_level,
            role=role,
            organization=organization,
            level_context=_build_level_context(experience_level),
            question=question,
            category=category,
            answer=answer,
            ideal_answer=ideal_answer,
        )

        result = self._call(prompt)
        return {
            "rating": float(result.get("rating", 0)),
            "explanation": result.get("explanation", ""),
            "knowledge_gaps": result.get("knowledge_gaps", []),
        }

    def generate_overall_guidance(self, session: dict,
                                  qa_summary: str,
                                  avg_rating: float) -> dict:
        """Generate overall guidance after interview completion."""
        prompt = OVERALL_GUIDANCE.format(
            role=session["role"],
            experience_level=session["experience_level"],
            organization=session["organization"],
            level_context=_build_level_context(session["experience_level"]),
            qa_summary=qa_summary,
            avg_rating=round(avg_rating, 1),
            pass_threshold=settings.pass_threshold,
        )

        result = self._call(prompt)
        return {
            "weak_areas": result.get("weak_areas", []),
            "recommendations": result.get("recommendations", []),
            "topics_to_study": result.get("topics_to_study", []),
            "pass_fail_reason": result.get("pass_fail_reason", ""),
        }
