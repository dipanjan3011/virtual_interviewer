"""
Central configuration for the Virtual Interviewer.

All settings are loaded from environment variables with sensible defaults.
Copy .env.example to .env and fill in your API keys to get started.
"""

from pydantic_settings import BaseSettings, SettingsConfigDict


# ---------------------------------------------------------------------------
# Experience Levels — single source of truth
# ---------------------------------------------------------------------------

EXPERIENCE_LEVELS = {
    "Junior": {
        "description": "Early-career professional building foundational skills under guidance.",
        "years": "0-3",
        "question_depth": "Core concepts, standard patterns, straightforward implementation",
        "expected_scope": "Works on well-defined tasks, asks good questions, growing independence",
    },
    "Mid": {
        "description": "Independent contributor who owns features end-to-end with moderate complexity.",
        "years": "3-8",
        "question_depth": "Design trade-offs, debugging strategies, cross-component awareness",
        "expected_scope": "Owns features independently, mentors juniors, contributes to design discussions",
    },
    "Senior": {
        "description": "Seasoned professional who drives technical decisions and mentors the team.",
        "years": "8-12",
        "question_depth": "System design, architectural trade-offs, scalability, production experience",
        "expected_scope": "Leads projects, shapes technical direction, unblocks others, handles ambiguity",
    },
    "Lead": {
        "description": "Technical leader responsible for a team's output, architecture, and growth.",
        "years": "12-15",
        "question_depth": "Cross-team architecture, organizational impact, technical strategy, people leadership",
        "expected_scope": "Owns team roadmap, balances tech debt vs. delivery, drives hiring and culture",
    },
    "Principal": {
        "description": "Top-level contributor shaping company-wide technical strategy and long-term vision.",
        "years": "15-20",
        "question_depth": "Industry-level thinking, multi-year technical bets, business-technology alignment",
        "expected_scope": "Defines technical vision, sets standards across teams, represents company externally",
    },
    "Director & Above": {
        "description": "Executive leader managing orgs, strategy, P&L, and company-wide decisions.",
        "years": "20+",
        "question_depth": "Org design, business strategy, stakeholder management, market positioning",
        "expected_scope": "Owns department/company outcomes, builds and scales organizations, board-level accountability",
    },
}


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # --- OpenAI (primary LLM) ---
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"

    # --- Google Gemini (secondary validator) ---
    gemini_api_key: str = ""
    gemini_model: str = "gemini-1.5-flash"

    # --- SQLite ---
    database_path: str = "data/interviews.db"

    # --- API ---
    api_host: str = "0.0.0.0"
    api_port: int = 8000

    # --- Interview ---
    max_questions: int = 15
    pass_threshold: float = 6.0  # out of 10
    question_bank_ttl_days: int = 30  # cache validity

    # --- Guardrails ---
    guardrails_enabled: bool = True
    moderation_model: str = "omni-moderation-latest"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


# Singleton settings instance — import this everywhere
settings = Settings()
