"""
Keyword/regex-based bias detection.

Catches common discriminatory language patterns in interview questions,
job descriptions, and evaluations. Zero latency cost (no LLM call).
"""

import re
from agents.guardrails.types import CheckType, Violation, Severity

# Patterns organized by bias category
BIAS_PATTERNS = {
    "gender": [
        (r"\b(he|his|him)\s+(should|must|needs to|is expected)\b", "Gendered pronoun assumption"),
        (r"\b(she|her|hers)\s+(should|must|needs to|is expected)\b", "Gendered pronoun assumption"),
        (r"\b(manpower|mankind|chairman|salesmen|fireman)\b", "Gendered job title"),
        (r"\b(woman|man|female|male)\s+(candidate|applicant|developer|engineer)\b", "Gender-specific candidate reference"),
    ],
    "age": [
        (r"\b(young|youthful)\s+(and\s+)?(energetic|dynamic|enthusiastic)\b", "Age-biased descriptor"),
        (r"\bfresh\s+graduate(s)?\s+only\b", "Age-discriminatory requirement"),
        (r"\b(digital\s+native|young\s+blood|recent\s+graduate)\b", "Age-biased language"),
        (r"\b(over\s+the\s+hill|too\s+old|too\s+young)\b", "Direct age discrimination"),
        (r"\bmaximum\s+age\b", "Age-discriminatory requirement"),
    ],
    "race_ethnicity": [
        (r"\b(native\s+english\s+speaker)\b", "Potentially discriminatory language requirement"),
        (r"\b(cultural\s+fit)\b", "Vague criterion that can mask racial bias"),
    ],
    "religion": [
        (r"\b(christian|muslim|hindu|jewish|buddhist)\s+(values|ethics|candidate)\b", "Religious bias"),
    ],
    "disability": [
        (r"\b(able[- ]bodied|physically\s+fit|no\s+disabilities)\b", "Disability-discriminatory language"),
        (r"\b(stand\s+for\s+long\s+hours|perfect\s+health)\b", "Potentially ableist requirement"),
    ],
    "marital_status": [
        (r"\b(single|married|unmarried|family\s+status)\b(?=.*\b(preferred|required|only)\b)", "Marital status discrimination"),
    ],
}


def check_bias(text: str, check_type: CheckType) -> list[Violation]:
    """
    Scan text for bias patterns.

    Returns violations with WARN severity (bias is flagged but doesn't block).
    """
    if not text:
        return []

    violations = []
    text_lower = text.lower()

    for bias_category, patterns in BIAS_PATTERNS.items():
        for pattern, description in patterns:
            matches = re.findall(pattern, text_lower)
            if matches:
                match_text = matches[0] if isinstance(matches[0], str) else " ".join(matches[0])
                violations.append(Violation(
                    check_type=check_type,
                    category="bias",
                    detail=f"{description}: found '{match_text}' ({bias_category} bias)",
                    severity=Severity.WARN,
                ))

    return violations
