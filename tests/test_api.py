"""
Tests for FastAPI endpoints.

Tests the API layer (session creation, health check) without requiring LLM keys.
"""

import os
import tempfile

# Override database path before importing app
_tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
os.environ["DATABASE_PATH"] = _tmp.name
_tmp.close()

import pytest
from fastapi.testclient import TestClient

from api.app import app
from db.database import init_db

# Initialize DB tables before creating client
init_db()

client = TestClient(app)


class TestHealth:
    def test_health_check(self):
        response = client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"
        assert data["database"] == "ok"


class TestSessions:
    def test_create_session(self):
        response = client.post("/sessions", json={
            "role": "Backend Engineer",
            "organization": "Test Corp",
            "experience_level": "Senior",
            "job_description": "Build REST APIs",
        })
        assert response.status_code == 201
        data = response.json()
        assert data["role"] == "Backend Engineer"
        assert data["status"] == "setup"

    def test_create_session_without_jd(self):
        response = client.post("/sessions", json={
            "role": "Frontend Developer",
            "organization": "Test Corp",
            "experience_level": "Junior",
        })
        assert response.status_code == 201
        data = response.json()
        assert data["job_description"] is None

    def test_create_session_with_resume(self):
        response = client.post("/sessions", json={
            "role": "Data Engineer",
            "organization": "Data Corp",
            "experience_level": "Senior",
            "resume_text": "10 years experience in Python, Spark, Kafka...",
            "resume_weightage": 30,
            "jd_weightage": 70,
        })
        assert response.status_code == 201
        data = response.json()
        assert data["resume_weightage"] == 30
        assert data["jd_weightage"] == 70

    def test_list_sessions(self):
        client.post("/sessions", json={
            "role": "Data Scientist",
            "organization": "ML Corp",
            "experience_level": "Mid",
        })
        response = client.get("/sessions")
        assert response.status_code == 200
        data = response.json()
        assert data["count"] >= 1

    def test_get_session_not_found(self):
        response = client.get("/sessions/nonexistent")
        assert response.status_code == 404

    def test_get_session_by_id(self):
        create_resp = client.post("/sessions", json={
            "role": "DevOps Engineer",
            "organization": "Cloud Corp",
            "experience_level": "Senior",
        })
        session_id = create_resp.json()["id"]

        response = client.get(f"/sessions/{session_id}")
        assert response.status_code == 200
        assert response.json()["id"] == session_id


class TestResumeUpload:
    def test_upload_resume_pdf(self):
        # Create session first
        create_resp = client.post("/sessions", json={
            "role": "Engineer",
            "organization": "Corp",
            "experience_level": "Mid",
        })
        sid = create_resp.json()["id"]

        # Upload a text file as resume (PDF would need actual PDF bytes)
        resp = client.post(
            f"/sessions/{sid}/upload-resume",
            files={"file": ("resume.txt", b"Python developer with 5 years experience", "text/plain")},
        )
        assert resp.status_code == 200
        assert "resume_text" in resp.json()

    def test_upload_resume_session_not_found(self):
        resp = client.post(
            "/sessions/nonexistent/upload-resume",
            files={"file": ("resume.txt", b"content", "text/plain")},
        )
        assert resp.status_code == 404


class TestStats:
    def test_stats(self):
        response = client.get("/stats")
        assert response.status_code == 200
        data = response.json()
        assert "total_sessions" in data
        assert "pass_rate" in data
        assert "question_bank_size" in data


class TestInterviewFlowGuards:
    """Test that flow guards prevent invalid operations."""

    def test_cannot_answer_before_generating(self):
        resp = client.post("/sessions", json={
            "role": "Engineer",
            "organization": "Corp",
            "experience_level": "Mid",
        })
        sid = resp.json()["id"]
        resp = client.post(f"/sessions/{sid}/answer", json={
            "answer_text": "some answer",
        })
        assert resp.status_code == 400

    def test_cannot_generate_twice(self):
        """This test would need LLM keys, so we just verify the guard logic."""
        resp = client.post("/sessions", json={
            "role": "Engineer",
            "organization": "Corp",
            "experience_level": "Mid",
        })
        sid = resp.json()["id"]
        from db import crud
        crud.update_session(sid, status="in_progress")

        resp = client.post(f"/sessions/{sid}/generate")
        assert resp.status_code == 400
