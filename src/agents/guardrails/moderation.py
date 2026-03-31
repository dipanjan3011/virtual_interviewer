"""
OpenAI Moderation API wrapper.

Uses the free moderation endpoint to detect toxicity, hate, harassment,
self-harm, violence, and sexual content in text.
"""

import logging
from typing import Optional

from openai import OpenAI

from config import settings
from agents.guardrails.types import CheckType, Violation, Severity

logger = logging.getLogger(__name__)


def check_moderation(text: str, check_type: CheckType) -> list[Violation]:
    """
    Run text through OpenAI's Moderation API.

    Returns a list of Violations for any flagged categories.
    Best-effort: returns empty list if the API call fails.
    """
    if not text or not text.strip():
        return []

    try:
        client = OpenAI(api_key=settings.openai_api_key)
        response = client.moderations.create(
            model=settings.moderation_model,
            input=text[:10000],  # API limit
        )

        violations = []
        for result in response.results:
            if not result.flagged:
                continue

            # Map flagged categories to violations
            categories = result.categories
            category_map = {
                "hate": ("bias", Severity.BLOCK),
                "hate/threatening": ("offensive", Severity.BLOCK),
                "harassment": ("toxicity", Severity.BLOCK),
                "harassment/threatening": ("offensive", Severity.BLOCK),
                "self-harm": ("offensive", Severity.WARN),
                "self-harm/intent": ("offensive", Severity.BLOCK),
                "self-harm/instructions": ("offensive", Severity.BLOCK),
                "sexual": ("offensive", Severity.BLOCK),
                "sexual/minors": ("offensive", Severity.BLOCK),
                "violence": ("offensive", Severity.WARN),
                "violence/graphic": ("offensive", Severity.BLOCK),
            }

            for cat_name, (violation_cat, severity) in category_map.items():
                if getattr(categories, cat_name.replace("/", "_"), False):
                    violations.append(Violation(
                        check_type=check_type,
                        category=violation_cat,
                        detail=f"Content flagged for {cat_name}",
                        severity=severity,
                    ))

        return violations

    except Exception as e:
        logger.warning(f"Moderation API check failed (best-effort): {e}")
        return []
