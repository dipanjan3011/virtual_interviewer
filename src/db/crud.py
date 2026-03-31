"""
CRUD operations for the Virtual Interviewer database.

Simple functions that read/write to SQLite.
Each function opens its own connection via get_db() — fine for a demo.
"""

import json
import uuid
from datetime import datetime, timezone
from typing import Optional

from db.database import get_db


# ---------------------------------------------------------------------------
# Sessions
# ---------------------------------------------------------------------------

def create_session(role: str, organization: str, experience_level: str,
                   job_description: Optional[str] = None,
                   resume_text: Optional[str] = None,
                   resume_weightage: int = 50,
                   jd_weightage: int = 50,
                   max_questions: int = 15) -> str:
    """Insert a new interview session. Returns the generated session ID."""
    session_id = str(uuid.uuid4())[:8]
    with get_db() as conn:
        conn.execute(
            """
            INSERT INTO sessions (id, role, job_description, organization,
                                  experience_level, resume_text,
                                  resume_weightage, jd_weightage,
                                  max_questions, status)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'setup')
            """,
            (session_id, role, job_description, organization,
             experience_level, resume_text, resume_weightage, jd_weightage,
             max_questions),
        )
    return session_id


def get_session(session_id: str) -> Optional[dict]:
    """Fetch a single session by ID. Returns None if not found."""
    with get_db() as conn:
        row = conn.execute(
            "SELECT * FROM sessions WHERE id = ?", (session_id,)
        ).fetchone()
    if row is None:
        return None
    session = dict(row)
    if session.get("overall_guidance"):
        session["overall_guidance"] = json.loads(session["overall_guidance"])
    return session


def list_sessions(limit: int = 50) -> list[dict]:
    """List sessions, most recent first."""
    with get_db() as conn:
        rows = conn.execute(
            "SELECT * FROM sessions ORDER BY created_at DESC LIMIT ?",
            (limit,),
        ).fetchall()
    sessions = []
    for row in rows:
        session = dict(row)
        if session.get("overall_guidance"):
            session["overall_guidance"] = json.loads(session["overall_guidance"])
        sessions.append(session)
    return sessions


def update_session(session_id: str, **fields) -> None:
    """Update specific fields on a session."""
    if not fields:
        return
    if "overall_guidance" in fields and isinstance(fields["overall_guidance"], dict):
        fields["overall_guidance"] = json.dumps(fields["overall_guidance"])
    set_clause = ", ".join(f"{key} = ?" for key in fields)
    values = list(fields.values()) + [session_id]
    with get_db() as conn:
        conn.execute(
            f"UPDATE sessions SET {set_clause} WHERE id = ?",
            values,
        )


# ---------------------------------------------------------------------------
# Questions
# ---------------------------------------------------------------------------

def create_question(session_id: str, question_index: int, question_text: str,
                    category: str, difficulty: str, ideal_answer_guidance: str,
                    gemini_validated_ideal: Optional[str] = None,
                    validation_status: str = "pending",
                    source: str = "general",
                    question_bank_id: Optional[str] = None) -> str:
    """Insert a question for a session. Returns the question ID."""
    question_id = str(uuid.uuid4())[:8]
    with get_db() as conn:
        conn.execute(
            """
            INSERT INTO questions (id, session_id, question_index, question_text,
                                   category, difficulty, ideal_answer_guidance,
                                   gemini_validated_ideal, ideal_answer_validation_status,
                                   source, question_bank_id)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (question_id, session_id, question_index, question_text,
             category, difficulty, ideal_answer_guidance,
             gemini_validated_ideal, validation_status, source, question_bank_id),
        )
    return question_id


def get_question_by_index(session_id: str, index: int) -> Optional[dict]:
    """Fetch a question by session ID and index."""
    with get_db() as conn:
        row = conn.execute(
            "SELECT * FROM questions WHERE session_id = ? AND question_index = ?",
            (session_id, index),
        ).fetchone()
    return dict(row) if row else None


def list_questions(session_id: str) -> list[dict]:
    """List all questions for a session, ordered by index."""
    with get_db() as conn:
        rows = conn.execute(
            "SELECT * FROM questions WHERE session_id = ? ORDER BY question_index",
            (session_id,),
        ).fetchall()
    return [dict(row) for row in rows]


# ---------------------------------------------------------------------------
# Answers
# ---------------------------------------------------------------------------

def create_answer(question_id: str, session_id: str, answer_text: str,
                  input_method: str = "text", rating: Optional[float] = None,
                  rating_explanation: Optional[str] = None,
                  gemini_rating: Optional[float] = None,
                  gemini_explanation: Optional[str] = None,
                  knowledge_gaps: Optional[list] = None) -> str:
    """Insert an answer. Returns the answer ID."""
    answer_id = str(uuid.uuid4())[:8]
    gaps_json = json.dumps(knowledge_gaps) if knowledge_gaps else None
    with get_db() as conn:
        conn.execute(
            """
            INSERT INTO answers (id, question_id, session_id, answer_text, input_method,
                                 rating, rating_explanation, gemini_rating,
                                 gemini_explanation, knowledge_gaps)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (answer_id, question_id, session_id, answer_text, input_method,
             rating, rating_explanation, gemini_rating, gemini_explanation, gaps_json),
        )
    return answer_id


def get_answer_for_question(question_id: str) -> Optional[dict]:
    """Fetch the answer for a specific question."""
    with get_db() as conn:
        row = conn.execute(
            "SELECT * FROM answers WHERE question_id = ?", (question_id,)
        ).fetchone()
    if row is None:
        return None
    answer = dict(row)
    if answer.get("knowledge_gaps"):
        answer["knowledge_gaps"] = json.loads(answer["knowledge_gaps"])
    return answer


def list_answers(session_id: str) -> list[dict]:
    """List all answers for a session."""
    with get_db() as conn:
        rows = conn.execute(
            "SELECT * FROM answers WHERE session_id = ? ORDER BY created_at",
            (session_id,),
        ).fetchall()
    answers = []
    for row in rows:
        answer = dict(row)
        if answer.get("knowledge_gaps"):
            answer["knowledge_gaps"] = json.loads(answer["knowledge_gaps"])
        answers.append(answer)
    return answers


# ---------------------------------------------------------------------------
# Question Bank
# ---------------------------------------------------------------------------

def get_cached_questions(role: str, experience_level: str,
                         ttl_days: int = 30) -> list[dict]:
    """
    Fetch cached questions from the question bank for a role+level.
    Only returns entries updated within ttl_days.
    """
    with get_db() as conn:
        rows = conn.execute(
            """
            SELECT * FROM question_bank
            WHERE role = ? AND experience_level = ?
              AND julianday('now') - julianday(updated_at) <= ?
            ORDER BY created_at
            """,
            (role, experience_level, ttl_days),
        ).fetchall()
    return [dict(row) for row in rows]


def upsert_question_bank(role: str, experience_level: str, question_text: str,
                          category: str, difficulty: str,
                          ideal_answer_openai: str,
                          ideal_answer_gemini_validated: Optional[str] = None,
                          validation_status: str = "pending",
                          validation_error: Optional[str] = None) -> str:
    """
    Insert or update a question in the bank.
    Uses the (role, experience_level, question_text) unique constraint.
    Returns the question bank ID.
    """
    bank_id = str(uuid.uuid4())[:8]
    now = datetime.now(timezone.utc).isoformat()
    with get_db() as conn:
        # Try update first
        cursor = conn.execute(
            """
            UPDATE question_bank
            SET category = ?, difficulty = ?, ideal_answer_openai = ?,
                ideal_answer_gemini_validated = ?, validation_status = ?,
                validation_error = ?, updated_at = ?
            WHERE role = ? AND experience_level = ? AND question_text = ?
            """,
            (category, difficulty, ideal_answer_openai,
             ideal_answer_gemini_validated, validation_status,
             validation_error, now,
             role, experience_level, question_text),
        )
        if cursor.rowcount > 0:
            # Return existing ID
            row = conn.execute(
                "SELECT id FROM question_bank WHERE role = ? AND experience_level = ? AND question_text = ?",
                (role, experience_level, question_text),
            ).fetchone()
            return row["id"]
        else:
            conn.execute(
                """
                INSERT INTO question_bank (id, role, experience_level, question_text,
                                           category, difficulty, ideal_answer_openai,
                                           ideal_answer_gemini_validated, validation_status,
                                           validation_error, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (bank_id, role, experience_level, question_text,
                 category, difficulty, ideal_answer_openai,
                 ideal_answer_gemini_validated, validation_status,
                 validation_error, now, now),
            )
            return bank_id


def get_stats() -> dict:
    """Get aggregate statistics."""
    with get_db() as conn:
        total_sessions = conn.execute("SELECT COUNT(*) FROM sessions").fetchone()[0]
        completed = conn.execute(
            "SELECT COUNT(*) FROM sessions WHERE status IN ('completed', 'validated')"
        ).fetchone()[0]
        passed = conn.execute(
            "SELECT COUNT(*) FROM sessions WHERE pass_fail = 'PASS'"
        ).fetchone()[0]
        avg_rating = conn.execute(
            "SELECT AVG(final_rating) FROM sessions WHERE final_rating IS NOT NULL"
        ).fetchone()[0]
        total_bank = conn.execute("SELECT COUNT(*) FROM question_bank").fetchone()[0]

    return {
        "total_sessions": total_sessions,
        "completed_sessions": completed,
        "passed": passed,
        "failed": completed - passed,
        "pass_rate": round((passed / completed * 100) if completed > 0 else 0, 1),
        "avg_rating": round(avg_rating, 1) if avg_rating else 0,
        "question_bank_size": total_bank,
    }
