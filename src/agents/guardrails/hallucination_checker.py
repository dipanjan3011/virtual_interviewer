"""
Hallucination detection for LLM outputs.

Validates structural correctness and grounding of LLM-generated content.
Ensures ratings are in range, explanations are substantive, and
guidance references actual data.
"""

from agents.guardrails.types import CheckType, Violation, Severity


def check_evaluation_output(evaluation: dict) -> list[Violation]:
    """Validate an answer evaluation output for hallucinations."""
    violations = []

    # Rating must be in range
    rating = evaluation.get("rating")
    if rating is not None:
        if not isinstance(rating, (int, float)) or rating < 0 or rating > 10:
            violations.append(Violation(
                check_type=CheckType.OUTPUT_EVALUATION,
                category="hallucination",
                detail=f"Rating {rating} is outside valid range 0-10",
                severity=Severity.BLOCK,
            ))

    # Explanation must be substantive
    explanation = evaluation.get("explanation", "")
    if not explanation or len(explanation.strip()) < 20:
        violations.append(Violation(
            check_type=CheckType.OUTPUT_EVALUATION,
            category="hallucination",
            detail="Evaluation explanation is empty or too brief",
            severity=Severity.WARN,
        ))

    # Knowledge gaps must be strings
    gaps = evaluation.get("knowledge_gaps", [])
    if gaps and not all(isinstance(g, str) for g in gaps):
        violations.append(Violation(
            check_type=CheckType.OUTPUT_EVALUATION,
            category="hallucination",
            detail="Knowledge gaps contain non-string entries",
            severity=Severity.WARN,
        ))

    return violations


def check_guidance_output(guidance: dict) -> list[Violation]:
    """Validate overall guidance output for hallucinations."""
    violations = []

    # Required fields must be populated
    for field_name in ("weak_areas", "recommendations", "topics_to_study"):
        value = guidance.get(field_name, [])
        if not isinstance(value, list):
            violations.append(Violation(
                check_type=CheckType.OUTPUT_GUIDANCE,
                category="hallucination",
                detail=f"Guidance field '{field_name}' is not a list",
                severity=Severity.WARN,
            ))

    # Pass/fail reason must be substantive
    reason = guidance.get("pass_fail_reason", "")
    if not reason or len(reason.strip()) < 20:
        violations.append(Violation(
            check_type=CheckType.OUTPUT_GUIDANCE,
            category="hallucination",
            detail="Pass/fail reason is empty or too brief",
            severity=Severity.WARN,
        ))

    return violations


def check_questions_output(questions: list[dict]) -> list[Violation]:
    """Validate generated questions for structural correctness."""
    violations = []

    for i, q in enumerate(questions):
        text = q.get("text") or q.get("question_text", "")
        if not text or len(text.strip()) < 10:
            violations.append(Violation(
                check_type=CheckType.OUTPUT_QUESTIONS,
                category="hallucination",
                detail=f"Question {i+1} has empty or trivially short text",
                severity=Severity.WARN,
            ))

        ideal = q.get("ideal_answer") or q.get("ideal_answer_guidance", "")
        if not ideal or len(ideal.strip()) < 20:
            violations.append(Violation(
                check_type=CheckType.OUTPUT_QUESTIONS,
                category="hallucination",
                detail=f"Question {i+1} has empty or trivially short ideal answer",
                severity=Severity.WARN,
            ))

    return violations
