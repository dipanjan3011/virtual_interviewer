"""
Guardrail types: results, violations, and check type enums.
"""

from dataclasses import dataclass, field
from enum import Enum


class CheckType(str, Enum):
    INPUT = "input"
    OUTPUT_QUESTIONS = "output_questions"
    OUTPUT_EVALUATION = "output_evaluation"
    OUTPUT_GUIDANCE = "output_guidance"


class Severity(str, Enum):
    BLOCK = "block"
    WARN = "warn"


@dataclass
class Violation:
    check_type: CheckType
    category: str  # "toxicity", "bias", "hallucination", "offensive"
    detail: str
    severity: Severity


@dataclass
class GuardrailResult:
    passed: bool
    violations: list[Violation] = field(default_factory=list)
    warnings: list[Violation] = field(default_factory=list)

    @property
    def has_blocks(self) -> bool:
        return any(v.severity == Severity.BLOCK for v in self.violations)

    @property
    def warning_messages(self) -> list[str]:
        return [v.detail for v in self.warnings]
