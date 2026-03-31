"""
Pydantic v2 request/response schemas for the Virtual Interviewer API.
"""

from typing import Optional
from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Requests
# ---------------------------------------------------------------------------

class SessionCreate(BaseModel):
    """Request body for creating a new interview session."""

    role: str = Field(
        description="Role being interviewed for",
        examples=["Senior Backend Engineer"],
    )
    job_description: Optional[str] = Field(
        default=None,
        description="Job description (optional)",
        examples=["We are looking for a senior backend engineer with expertise in Python..."],
    )
    organization: str = Field(
        description="Organization name",
        examples=["Google"],
    )
    experience_level: str = Field(
        description="Candidate experience level",
        examples=["Senior"],
    )
    resume_text: Optional[str] = Field(
        default=None,
        description="Candidate resume text (extracted from uploaded file)",
    )
    resume_weightage: int = Field(
        default=50,
        ge=0,
        le=100,
        description="Percentage of questions based on resume (0-100)",
    )
    jd_weightage: int = Field(
        default=50,
        ge=0,
        le=100,
        description="Percentage of questions based on JD (0-100)",
    )
    max_questions: int = Field(
        default=15,
        ge=1,
        le=30,
        description="Total number of interview questions to generate (1-30)",
    )


class AnswerSubmit(BaseModel):
    """Request body for submitting an answer."""

    answer_text: str = Field(description="The candidate's answer")
    input_method: str = Field(default="text", description="text or speech")


class ValidationSubmit(BaseModel):
    """Request body for human validation."""

    decision: str = Field(description="approved or overridden")
    notes: str = Field(default="", description="Validator notes")
    override_rating: Optional[float] = Field(
        default=None,
        description="Override rating (only when decision is 'overridden')",
        ge=0,
        le=10,
    )


# ---------------------------------------------------------------------------
# Responses
# ---------------------------------------------------------------------------

class SessionResponse(BaseModel):
    """Full session state."""

    id: str
    role: str
    job_description: Optional[str] = None
    organization: str
    experience_level: str
    resume_text: Optional[str] = None
    resume_weightage: int = 50
    jd_weightage: int = 50
    status: str
    total_questions: int
    current_question_index: int
    final_rating: Optional[float] = None
    pass_fail: Optional[str] = None
    pass_fail_reason: Optional[str] = None
    overall_guidance: Optional[dict] = None
    validator_decision: Optional[str] = None
    validator_notes: Optional[str] = None
    created_at: Optional[str] = None
    completed_at: Optional[str] = None
    validated_at: Optional[str] = None


class SessionListResponse(BaseModel):
    """List of sessions."""

    sessions: list[SessionResponse]
    count: int


class QuestionResponse(BaseModel):
    """Question data."""

    id: str
    session_id: str
    question_index: int
    question_text: str
    category: Optional[str] = None
    difficulty: Optional[str] = None
    ideal_answer_guidance: Optional[str] = None
    gemini_validated_ideal: Optional[str] = None
    ideal_answer_validation_status: Optional[str] = None
    source: Optional[str] = None


class GeminiWarning(BaseModel):
    """Warning when Gemini validation is unavailable."""

    message: str
    resolution: str


class GenerateResponse(BaseModel):
    """Response from question generation."""

    questions: list[QuestionResponse]
    gemini_warnings: list[GeminiWarning] = []
    guardrail_warnings: list[str] = []


class EvaluationResponse(BaseModel):
    """Response from answer evaluation."""

    rating: float
    explanation: str
    knowledge_gaps: list[str] = []
    gemini_rating: Optional[float] = None
    gemini_explanation: Optional[str] = None
    gemini_warning: Optional[GeminiWarning] = None
    is_last_question: bool
    question_index: int
    guardrail_warnings: list[str] = []


class SkipResponse(BaseModel):
    """Response from skipping a question."""

    is_last_question: bool
    skipped_index: int


class FinalResultResponse(BaseModel):
    """Response after interview finalization."""

    final_rating: float
    pass_fail: str
    guidance: dict


class GuidanceResponse(BaseModel):
    """Full guidance report for a session."""

    session: SessionResponse
    questions: list[QuestionResponse]
    answers: list[dict]


class StatsResponse(BaseModel):
    """Aggregate statistics."""

    total_sessions: int
    completed_sessions: int
    passed: int
    failed: int
    pass_rate: float
    avg_rating: float
    question_bank_size: int


class GuardrailViolationResponse(BaseModel):
    """Response when content is blocked by guardrails."""

    detail: str
    violations: list[str] = []


class HealthResponse(BaseModel):
    """API health check response."""

    status: str
    database: str
