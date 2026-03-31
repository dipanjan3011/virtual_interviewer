"""
FastAPI route handlers for the Virtual Interviewer API.

Endpoints:
    POST /sessions                      — Create a new interview session
    GET  /sessions                      — List all sessions
    GET  /sessions/{id}                 — Get a session
    POST /sessions/{id}/generate        — Generate interview questions
    GET  /sessions/{id}/current-question — Get the current question
    POST /sessions/{id}/answer          — Submit an answer
    POST /sessions/{id}/skip            — Skip current question
    POST /sessions/{id}/end             — End interview early
    GET  /sessions/{id}/guidance        — Get full guidance report
    POST /sessions/{id}/validate        — Human validation
    GET  /health                        — Health check
    GET  /stats                         — Statistics
"""

import logging

from fastapi import APIRouter, File, HTTPException, UploadFile
from fastapi.responses import JSONResponse

from agents.orchestrator import SessionOrchestrator, GuardrailBlockError
from api.schemas import (
    AnswerSubmit,
    EvaluationResponse,
    FinalResultResponse,
    GenerateResponse,
    GuidanceResponse,
    HealthResponse,
    QuestionResponse,
    SessionCreate,
    SessionListResponse,
    SessionResponse,
    SkipResponse,
    StatsResponse,
    ValidationSubmit,
)
from db import crud

logger = logging.getLogger(__name__)

router = APIRouter()
orchestrator = SessionOrchestrator()


# ---------------------------------------------------------------------------
# Sessions
# ---------------------------------------------------------------------------

@router.post("/sessions", response_model=SessionResponse, status_code=201)
def create_session(body: SessionCreate):
    """Create a new interview session."""
    session_id = crud.create_session(
        role=body.role,
        organization=body.organization,
        experience_level=body.experience_level,
        job_description=body.job_description,
        resume_text=body.resume_text,
        resume_weightage=body.resume_weightage,
        jd_weightage=body.jd_weightage,
        max_questions=body.max_questions,
    )
    return crud.get_session(session_id)


@router.get("/sessions", response_model=SessionListResponse)
def list_sessions():
    """List all sessions, most recent first."""
    sessions = crud.list_sessions()
    return {"sessions": sessions, "count": len(sessions)}


@router.get("/sessions/{session_id}", response_model=SessionResponse)
def get_session(session_id: str):
    """Get a session by ID."""
    session = crud.get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail=f"Session '{session_id}' not found")
    return session


@router.post("/sessions/{session_id}/upload-resume")
def upload_resume(session_id: str, file: UploadFile = File(...)):
    """Upload a resume file (PDF, DOCX, or text) and extract text content."""
    session = crud.get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail=f"Session '{session_id}' not found")

    content = file.file.read()
    filename = file.filename or ""

    try:
        result = orchestrator.parse_resume(file_bytes=content, filename=filename)
    except GuardrailBlockError as e:
        return JSONResponse(status_code=422, content={
            "detail": str(e),
            "violations": [v.detail for v in e.result.violations],
        })
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    resume_text = result["resume_text"]
    crud.update_session(session_id, resume_text=resume_text)

    response = {
        "resume_text": resume_text[:500] + "..." if len(resume_text) > 500 else resume_text,
        "length": len(resume_text),
    }
    if result.get("guardrail_warnings"):
        response["guardrail_warnings"] = result["guardrail_warnings"]
    return response


# ---------------------------------------------------------------------------
# Interview Flow
# ---------------------------------------------------------------------------

@router.post("/sessions/{session_id}/generate", response_model=GenerateResponse)
def generate_questions(session_id: str):
    """Generate interview questions for the session."""
    session = crud.get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail=f"Session '{session_id}' not found")
    if session["status"] != "setup":
        raise HTTPException(status_code=400, detail="Questions already generated for this session")

    try:
        result = orchestrator.generate_questions(session_id)
    except GuardrailBlockError as e:
        return JSONResponse(status_code=422, content={
            "detail": str(e),
            "violations": [v.detail for v in e.result.violations],
        })
    return result


@router.get("/sessions/{session_id}/current-question", response_model=QuestionResponse)
def get_current_question(session_id: str):
    """Get the current question for the session."""
    session = crud.get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail=f"Session '{session_id}' not found")
    if session["status"] != "in_progress":
        raise HTTPException(status_code=400, detail="Interview not in progress")

    question = crud.get_question_by_index(session_id, session["current_question_index"])
    if not question:
        raise HTTPException(status_code=404, detail="No more questions")
    return question


@router.post("/sessions/{session_id}/answer", response_model=EvaluationResponse)
def submit_answer(session_id: str, body: AnswerSubmit):
    """Submit an answer to the current question and get evaluation."""
    session = crud.get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail=f"Session '{session_id}' not found")
    if session["status"] != "in_progress":
        raise HTTPException(status_code=400, detail="Interview not in progress")

    try:
        result = orchestrator.evaluate_answer(
            session_id=session_id,
            answer_text=body.answer_text,
            input_method=body.input_method,
        )
    except GuardrailBlockError as e:
        return JSONResponse(status_code=422, content={
            "detail": str(e),
            "violations": [v.detail for v in e.result.violations],
        })
    return result


@router.post("/sessions/{session_id}/skip", response_model=SkipResponse)
def skip_question(session_id: str):
    """Skip the current question."""
    session = crud.get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail=f"Session '{session_id}' not found")
    if session["status"] != "in_progress":
        raise HTTPException(status_code=400, detail="Interview not in progress")

    return orchestrator.skip_question(session_id)


@router.post("/sessions/{session_id}/end", response_model=FinalResultResponse)
def end_interview(session_id: str):
    """End the interview and get final results."""
    session = crud.get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail=f"Session '{session_id}' not found")
    if session["status"] not in ("in_progress", "setup"):
        raise HTTPException(status_code=400, detail="Interview already ended")

    return orchestrator.finalize_session(session_id)


# ---------------------------------------------------------------------------
# Guidance & Validation
# ---------------------------------------------------------------------------

@router.get("/sessions/{session_id}/guidance", response_model=GuidanceResponse)
def get_guidance(session_id: str):
    """Get the full guidance report for a completed session."""
    session = crud.get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail=f"Session '{session_id}' not found")

    questions = crud.list_questions(session_id)
    answers = crud.list_answers(session_id)

    return {
        "session": session,
        "questions": questions,
        "answers": answers,
    }


@router.post("/sessions/{session_id}/validate", response_model=SessionResponse)
def validate_session(session_id: str, body: ValidationSubmit):
    """Human interviewer validates or overrides the result."""
    session = crud.get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail=f"Session '{session_id}' not found")
    if session["status"] not in ("completed", "validated"):
        raise HTTPException(status_code=400, detail="Interview must be completed before validation")

    try:
        return orchestrator.validate_session(
            session_id=session_id,
            decision=body.decision,
            notes=body.notes,
            override_rating=body.override_rating,
        )
    except GuardrailBlockError as e:
        return JSONResponse(status_code=422, content={
            "detail": str(e),
            "violations": [v.detail for v in e.result.violations],
        })


# ---------------------------------------------------------------------------
# Health & Stats
# ---------------------------------------------------------------------------

@router.get("/health", response_model=HealthResponse)
def health_check():
    """Check API health."""
    db_status = "ok"
    try:
        crud.list_sessions(limit=1)
    except Exception:
        db_status = "error"

    overall = "healthy" if db_status == "ok" else "degraded"
    return {"status": overall, "database": db_status}


@router.get("/stats", response_model=StatsResponse)
def get_stats():
    """Get aggregate statistics."""
    return crud.get_stats()
