# Virtual Interviewer

AI-powered interview simulator that generates role-specific questions, evaluates answers using OpenAI + Gemini, and provides detailed candidate guidance.

## Quick Reference

```bash
make setup          # Install deps, create .env, init DB
make serve          # Run API locally (port 8000)
make dashboard      # Run Streamlit UI (port 8501)
make docker-up      # Start all services (API + Streamlit)
make docker-down    # Stop everything
make test           # Run all tests
make clean          # Clean up containers, DB, caches
```

## Docker Services

| Service | Port | Purpose |
|---------|------|---------|
| api | 8000 | FastAPI backend |
| streamlit | 8501 | Interview UI |

## Source Layout

- `src/agents/` — Agentic architecture (7 agents + orchestrator)
  - `orchestrator.py` — SessionOrchestrator: coordinates all agents, enforces guardrails at every boundary
  - `guardrail_agent.py` — Content safety (moderation, bias, hallucination checks)
  - `resume_parsing_agent.py` — PDF/DOCX/TXT extraction
  - `question_generation_agent.py` — Generate questions (with cache + Gemini validation)
  - `answer_evaluation_agent.py` — Evaluate answers via OpenAI + Gemini
  - `guidance_agent.py` — Post-interview guidance generation
  - `session_finalizer.py` — Score calculation + Q&A summary
  - `guardrails/` — Moderation API, bias checker, hallucination checker
- `src/api/` — FastAPI endpoints (routes.py, schemas.py)
- `src/db/` — SQLite database layer (4 tables: sessions, questions, answers, question_bank)
- `src/llm/` — LLM clients (openai_client.py, gemini_client.py, prompts.py)
- `src/interview/` — Scoring logic (scoring.py)
- `src/dashboard/` — Streamlit UI (3-phase: setup, interview, results)

## Interview Flow

```
setup (role + JD + resume + weightage) → generate questions → ask one-by-one → evaluate answers → finalize → human validation
```

Orchestrator enforces guardrails at every boundary (input/output checks). Violations with BLOCK severity return HTTP 422. WARN severity proceeds with warnings in response.

## Guardrails

- **OpenAI Moderation API**: Toxicity, hate, harassment, violence (best-effort)
- **Bias Checker**: Regex-based detection of gender, age, race, religion, disability, marital status bias
- **Hallucination Checker**: Structural validation of LLM outputs (rating range, explanation length, required fields)
- Config: `guardrails_enabled` in settings, `moderation_model` for moderation endpoint

## Resume & Weightage

- Candidates can upload resume (PDF, DOCX, or TXT) in the setup form
- Resume/JD weightage sliders control question distribution (e.g., 30/70 = ~4 resume + ~11 JD questions)
- All questions are calibrated to the stated experience level regardless of source
- Resume-based questions are always freshly generated (not cached)

## LLM Usage

- **OpenAI** (primary): Question generation, answer evaluation, overall guidance
- **Gemini** (secondary): Validates ideal answers, revalidates ratings (best-effort)

## Question Bank Caching

- Questions cached in `question_bank` table by role + experience_level
- Reused if < 30 days old, regenerated if stale
- Gemini validation failures are flagged in the UI

## Conventions

- Python 3.11+
- Pydantic v2 for schemas
- Raw sqlite3 (no ORM)
- PYTHONPATH=src for all commands
- All LLM responses use JSON mode
