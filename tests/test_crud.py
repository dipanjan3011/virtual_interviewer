"""
Tests for database CRUD operations.

Uses a temporary in-memory database for isolation.
"""

import json
import os
import tempfile

import pytest

# Override database path before importing anything else
_tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
os.environ["DATABASE_PATH"] = _tmp.name
_tmp.close()

from db.database import init_db, get_db
from db import crud


@pytest.fixture(autouse=True)
def setup_db():
    """Initialize a fresh database for each test."""
    init_db()
    yield
    # Clean up tables between tests
    with get_db() as conn:
        conn.execute("DELETE FROM answers")
        conn.execute("DELETE FROM questions")
        conn.execute("DELETE FROM sessions")
        conn.execute("DELETE FROM question_bank")


class TestSessions:
    def test_create_and_get_session(self):
        sid = crud.create_session(
            role="Backend Engineer",
            organization="Acme Corp",
            experience_level="Senior",
            job_description="Build APIs",
        )
        assert sid is not None

        session = crud.get_session(sid)
        assert session["role"] == "Backend Engineer"
        assert session["organization"] == "Acme Corp"
        assert session["experience_level"] == "Senior"
        assert session["job_description"] == "Build APIs"
        assert session["status"] == "setup"

    def test_list_sessions(self):
        crud.create_session("Role A", "Org A", "Junior")
        crud.create_session("Role B", "Org B", "Senior")
        sessions = crud.list_sessions()
        assert len(sessions) == 2

    def test_update_session(self):
        sid = crud.create_session("Role", "Org", "Mid")
        crud.update_session(sid, status="in_progress", total_questions=10)
        session = crud.get_session(sid)
        assert session["status"] == "in_progress"
        assert session["total_questions"] == 10

    def test_update_session_with_json_guidance(self):
        sid = crud.create_session("Role", "Org", "Mid")
        guidance = {"weak_areas": ["SQL"], "recommendations": ["Study more"]}
        crud.update_session(sid, overall_guidance=guidance)
        session = crud.get_session(sid)
        assert session["overall_guidance"]["weak_areas"] == ["SQL"]


class TestQuestions:
    def test_create_and_get_question(self):
        sid = crud.create_session("Role", "Org", "Mid")
        qid = crud.create_question(
            session_id=sid,
            question_index=0,
            question_text="What is REST?",
            category="Technical",
            difficulty="Easy",
            ideal_answer_guidance="REST is...",
        )
        question = crud.get_question_by_index(sid, 0)
        assert question["question_text"] == "What is REST?"
        assert question["category"] == "Technical"

    def test_list_questions(self):
        sid = crud.create_session("Role", "Org", "Mid")
        crud.create_question(sid, 0, "Q1", "Technical", "Easy", "A1")
        crud.create_question(sid, 1, "Q2", "Behavioral", "Medium", "A2")
        questions = crud.list_questions(sid)
        assert len(questions) == 2
        assert questions[0]["question_index"] == 0
        assert questions[1]["question_index"] == 1


class TestAnswers:
    def test_create_and_get_answer(self):
        sid = crud.create_session("Role", "Org", "Mid")
        qid = crud.create_question(sid, 0, "Q1", "Tech", "Easy", "Ideal")
        aid = crud.create_answer(
            question_id=qid,
            session_id=sid,
            answer_text="My answer",
            rating=8.0,
            rating_explanation="Good answer",
            knowledge_gaps=["gap1"],
        )
        answer = crud.get_answer_for_question(qid)
        assert answer["answer_text"] == "My answer"
        assert answer["rating"] == 8.0
        assert answer["knowledge_gaps"] == ["gap1"]

    def test_list_answers(self):
        sid = crud.create_session("Role", "Org", "Mid")
        qid1 = crud.create_question(sid, 0, "Q1", "Tech", "Easy", "A1")
        qid2 = crud.create_question(sid, 1, "Q2", "Tech", "Easy", "A2")
        crud.create_answer(qid1, sid, "Answer 1", rating=7.0)
        crud.create_answer(qid2, sid, "Answer 2", rating=9.0)
        answers = crud.list_answers(sid)
        assert len(answers) == 2


class TestQuestionBank:
    def test_upsert_and_get_cached(self):
        bank_id = crud.upsert_question_bank(
            role="Backend Engineer",
            experience_level="Senior",
            question_text="What is a microservice?",
            category="Technical",
            difficulty="Medium",
            ideal_answer_openai="A microservice is...",
            ideal_answer_gemini_validated="A refined answer...",
            validation_status="validated",
        )
        assert bank_id is not None

        cached = crud.get_cached_questions("Backend Engineer", "Senior")
        assert len(cached) == 1
        assert cached[0]["question_text"] == "What is a microservice?"
        assert cached[0]["validation_status"] == "validated"

    def test_upsert_updates_existing(self):
        crud.upsert_question_bank(
            "Role", "Senior", "Q1", "Tech", "Easy", "Old answer"
        )
        crud.upsert_question_bank(
            "Role", "Senior", "Q1", "Tech", "Medium", "New answer"
        )
        cached = crud.get_cached_questions("Role", "Senior")
        assert len(cached) == 1
        assert cached[0]["ideal_answer_openai"] == "New answer"
        assert cached[0]["difficulty"] == "Medium"


class TestStats:
    def test_stats_empty(self):
        stats = crud.get_stats()
        assert stats["total_sessions"] == 0
        assert stats["pass_rate"] == 0
