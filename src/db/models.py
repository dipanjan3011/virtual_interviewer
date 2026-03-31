"""
SQLite table definitions for the Virtual Interviewer database.

We use raw SQL (no ORM) to keep things simple and transparent.
"""

CREATE_SESSIONS_TABLE = """
CREATE TABLE IF NOT EXISTS sessions (
    id TEXT PRIMARY KEY,
    role TEXT NOT NULL,
    job_description TEXT,
    organization TEXT NOT NULL,
    experience_level TEXT NOT NULL,
    resume_text TEXT,
    resume_weightage INTEGER DEFAULT 50,
    jd_weightage INTEGER DEFAULT 50,
    max_questions INTEGER DEFAULT 15,
    status TEXT DEFAULT 'setup',
    total_questions INTEGER DEFAULT 0,
    current_question_index INTEGER DEFAULT 0,
    final_rating REAL,
    pass_fail TEXT,
    pass_fail_reason TEXT,
    overall_guidance TEXT,
    validator_decision TEXT,
    validator_notes TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    completed_at TIMESTAMP,
    validated_at TIMESTAMP
);
"""

CREATE_QUESTIONS_TABLE = """
CREATE TABLE IF NOT EXISTS questions (
    id TEXT PRIMARY KEY,
    session_id TEXT NOT NULL,
    question_index INTEGER NOT NULL,
    question_text TEXT NOT NULL,
    category TEXT,
    difficulty TEXT,
    ideal_answer_guidance TEXT,
    gemini_validated_ideal TEXT,
    ideal_answer_validation_status TEXT DEFAULT 'pending',
    source TEXT DEFAULT 'general',
    question_bank_id TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (session_id) REFERENCES sessions(id)
);
"""

CREATE_ANSWERS_TABLE = """
CREATE TABLE IF NOT EXISTS answers (
    id TEXT PRIMARY KEY,
    question_id TEXT NOT NULL,
    session_id TEXT NOT NULL,
    answer_text TEXT NOT NULL,
    input_method TEXT DEFAULT 'text',
    rating REAL,
    rating_explanation TEXT,
    gemini_rating REAL,
    gemini_explanation TEXT,
    knowledge_gaps TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (question_id) REFERENCES questions(id),
    FOREIGN KEY (session_id) REFERENCES sessions(id)
);
"""

CREATE_QUESTION_BANK_TABLE = """
CREATE TABLE IF NOT EXISTS question_bank (
    id TEXT PRIMARY KEY,
    role TEXT NOT NULL,
    experience_level TEXT NOT NULL,
    question_text TEXT NOT NULL,
    category TEXT,
    difficulty TEXT,
    ideal_answer_openai TEXT,
    ideal_answer_gemini_validated TEXT,
    validation_status TEXT DEFAULT 'pending',
    validation_error TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(role, experience_level, question_text)
);
"""

ALL_TABLES = [
    CREATE_SESSIONS_TABLE,
    CREATE_QUESTIONS_TABLE,
    CREATE_ANSWERS_TABLE,
    CREATE_QUESTION_BANK_TABLE,
]
