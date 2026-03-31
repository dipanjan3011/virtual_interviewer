# AI-Powered Virtual Interviewer

### A Complete Guide — From Concepts to Production-Ready Deployment

---

## Table of Contents

1. [Introduction: Why This Matters](#1-introduction-why-this-matters)
2. [Core Concepts You Need to Know](#2-core-concepts-you-need-to-know)
   - 2.1 What Is an "Agent" in AI?
   - 2.2 The Agentic Pattern in This Project: Orchestrator + Focused Agents
   - 2.3 Agent vs. Chatbot — What's the Difference?
   - 2.4 Dual-LLM Architecture: Primary + Validator
   - 2.5 Question Bank Caching — How to Minimize LLM Costs
   - 2.6 Guardrails — Keeping AI Safe and Honest
   - 2.7 Human-in-the-Loop Validation
   - 2.8 LLM API Calls — Structured JSON Prompting
3. [System Architecture](#3-system-architecture)
   - 3.1 High-Level Architecture Diagram
   - 3.2 Component Overview
   - 3.3 The Agentic Architecture — Every Agent Explained
   - 3.4 Why Some Functions Are NOT Agents
   - 3.5 Data Flow: Life of an Interview
4. [Project Structure — Every File Explained](#4-project-structure--every-file-explained)
5. [Step-by-Step Build Guide](#5-step-by-step-build-guide)
   - Phase 1: Environment Setup
   - Phase 2: Configuration & Database
   - Phase 3: LLM Clients (OpenAI + Gemini)
   - Phase 4: The Agent Core (8 Agents)
   - Phase 5: Guardrails (Safety Layer)
   - Phase 6: API Layer (FastAPI)
   - Phase 7: Dashboard (Streamlit)
   - Phase 8: Docker Compose Deployment
6. [Testing the System](#6-testing-the-system)
7. [Running the Full Demo](#7-running-the-full-demo)
8. [How to Demo This to a Client](#8-how-to-demo-this-to-a-client)
9. [ROI & Business Impact](#9-roi--business-impact)
10. [Troubleshooting](#10-troubleshooting)
11. [What to Build Next](#11-what-to-build-next)

---

## 1. Introduction: Why This Matters

Technical interviews are broken. Companies spend enormous time and money screening candidates — a typical interview loop costs $500-$1,000 per candidate in interviewer time. Interviewers are inconsistent: the same answer gets a 6/10 from one person and an 8/10 from another. Questions are recycled, scoring is subjective, and candidates get no actionable feedback.

**This project builds an AI-powered virtual interviewer that conducts consistent, role-calibrated technical interviews in under 15 minutes.**

The system doesn't just ask generic questions (that's a chatbot). It **generates** questions tailored to the role, experience level, resume, and job description. It **evaluates** answers in real-time with detailed feedback. It **cross-validates** ratings using a second LLM. And it **enforces safety guardrails** at every boundary — checking for bias, toxicity, and hallucination.

By the end of this guide, you will have:
- A fully working interview simulator processing candidates end-to-end
- A REST API for managing interview sessions
- A live dashboard for conducting interviews with real-time ratings
- A question bank that caches questions locally to minimize LLM costs
- Guardrails that catch bias, toxicity, and hallucinated outputs
- Human validation to approve or override AI assessments
- Everything containerized with Docker Compose (one command to run)
- A clear understanding of every concept and every line of code

**Tech stack:** Python, OpenAI API, Google Gemini API, FastAPI, Streamlit, SQLite, Docker Compose — all open source except the LLM APIs.

---

## 2. Core Concepts You Need to Know

### 2.1 What Is an "Agent" in AI?

An AI agent is a program that **autonomously takes actions** to achieve a goal. Unlike a chatbot that only responds to prompts, an agent:

1. **Perceives** its environment (reads a resume, receives a candidate's answer)
2. **Reasons** about what to do (generates appropriate questions, evaluates answer quality)
3. **Decides** a course of action (rate the answer, identify knowledge gaps)
4. **Acts** on that decision (stores results, advances to next question, generates guidance)

The key word is **autonomously**. You don't tell the agent how to evaluate each answer — it figures it out based on the role, experience level, ideal answer, and the candidate's response.

**Analogy:** Think of a human interviewer vs. a quiz app. A quiz app shows pre-written questions and checks answers against a fixed key (chatbot). A human interviewer adapts questions to the candidate's experience, evaluates nuanced answers, identifies knowledge gaps, and provides personalized feedback (agent). Our system is that human interviewer — automated.

### 2.2 The Agentic Pattern in This Project: Orchestrator + Focused Agents

Most agent frameworks (LangGraph, CrewAI, AutoGen) are designed for systems where the LLM decides *which* step to execute next. Our interview system is different — the flow is predictable (generate questions → evaluate answers → produce guidance), but each step is complex.

We use a simpler, more transparent pattern: **Orchestrator + Focused Agents**.

```
                        ┌──────────────────┐
                        │  SessionOrchestrator │
                        │  (coordinator)       │
                        └──────┬───────────────┘
                               │
        ┌──────────┬───────────┼────────────┬──────────────┐
        │          │           │            │              │
   ┌────▼───┐ ┌───▼────┐ ┌───▼────┐  ┌───▼────┐    ┌───▼────┐
   │Resume  │ │Question│ │Answer  │  │Session │    │Guardrail│
   │Parser  │ │Generator│ │Evaluator│  │Finalizer│    │Agent   │
   └────────┘ └────────┘ └────────┘  └───┬────┘    └────────┘
                                          │
                                     ┌───▼────┐
                                     │Guidance │
                                     │Agent    │
                                     └────────┘
```

**How it works:**
- The **Orchestrator** is the single entry point called by the API. It coordinates all other agents and enforces guardrails at every boundary.
- Each **Focused Agent** has exactly one responsibility (e.g., generate questions, evaluate answers, parse resumes). This is the Single Responsibility Principle (SRP).
- The **Guardrail Agent** is cross-cutting — it checks content at every input/output boundary.

**Why not LangGraph?** LangGraph excels when the agent needs to dynamically decide which tool to call next (like our helpdesk agent that chooses between resolving and escalating). Here, the flow is fixed: setup → questions → answers → guidance. There's no conditional branching that the LLM needs to decide. Plain Python classes with a coordinator are simpler, faster, and easier to debug.

**Why not a monolithic class?** We started with a single `InterviewEngine` class that did everything. It grew to 500+ lines and became hard to test and modify. Splitting into focused agents means:
- Each agent is independently testable
- You can swap out one agent (e.g., replace OpenAI with Anthropic for evaluation) without touching the others
- New team members can understand one agent without reading the whole system

### 2.3 Agent vs. Chatbot — What's the Difference?

| Feature | Chatbot | Agent (Our System) |
|---------|---------|---------|
| Interaction | Waits for user input | Orchestrates a full interview autonomously |
| Questions | Pre-written or random | Generated by AI based on role, JD, resume, level |
| Evaluation | None or simple keyword matching | Deep evaluation with rating, explanation, and gap analysis |
| Cross-validation | None | Second LLM independently validates ratings |
| Safety | None | Guardrails check every input/output for bias, toxicity, hallucination |
| State | Conversation history only | Rich state across DB tables (sessions, questions, answers) |
| Learning | None | Question bank caches and reuses validated Q&A |

### 2.4 Dual-LLM Architecture: Primary + Validator

This system uses **two different LLMs** for reliability:

```
                    ┌──────────────┐
                    │   OpenAI     │  ← PRIMARY
                    │  GPT-4o-mini │
                    └──────┬───────┘
                           │
              Generates questions, evaluates answers,
              produces guidance
                           │
                    ┌──────▼───────┐
                    │   Gemini     │  ← VALIDATOR
                    │  1.5-flash   │
                    └──────────────┘
              Validates ideal answers,
              independently re-rates answers
```

**Why two LLMs?**
1. **Cross-validation reduces hallucination.** If OpenAI rates an answer 9/10 but Gemini rates it 5/10, that discrepancy signals a problem.
2. **Validated ideal answers are higher quality.** OpenAI generates the initial ideal answer, then Gemini reviews and refines it — catching factual errors, missing key points, or inappropriate depth.
3. **Resilience.** Gemini is **best-effort** — if it's unavailable, the system proceeds with OpenAI-only results and flags a warning. The interview never breaks because Gemini is down.

**Cost implications:** GPT-4o-mini is ~$0.15/1M input tokens. Gemini 1.5 Flash has a generous free tier. For a 15-question interview, total LLM cost is ~$0.05-0.10.

### 2.5 Question Bank Caching — How to Minimize LLM Costs

The most expensive LLM operation is **question generation** — it produces 15 questions with detailed ideal answers in a single call. If you interview 10 candidates for "Senior Backend Engineer," that's 10 identical calls.

The **question bank** solves this:

```
Interview Request → Check question_bank table
                    │
                    ├── CACHE HIT (same role + level, < 30 days old, no resume)
                    │   → Return cached questions (ZERO LLM calls)
                    │
                    └── CACHE MISS (new role, expired, or resume present)
                        → Generate via OpenAI → Validate via Gemini → Store in bank
```

**Cache key:** `(role, experience_level, question_text)` — unique constraint in SQLite.
**TTL:** 30 days (configurable). After 30 days, questions are regenerated to stay fresh.
**Resume bypass:** When a resume is uploaded, questions are always generated fresh because they're personalized to the candidate's specific experience.

**Impact:** After the first interview for a role+level, subsequent interviews cost $0 for question generation. Only answer evaluation costs money.

### 2.6 Guardrails — Keeping AI Safe and Honest

LLMs can produce biased, toxic, or structurally invalid outputs. In an interview system, this is especially dangerous — biased questions can expose companies to legal liability.

Our guardrails operate at **every boundary**:

```
User Input ──▶ [GUARDRAIL CHECK] ──▶ Agent Processing ──▶ [GUARDRAIL CHECK] ──▶ User Output
   (JD, resume,                        (questions,                    (ratings,
    answers, notes)                      evaluations)                  guidance)
```

**Three checkers:**

| Checker | What it catches | How | Latency |
|---------|----------------|-----|---------|
| **Moderation** | Toxicity, hate, harassment, violence, sexual content | OpenAI's free Moderation API | ~200ms |
| **Bias** | Gender, age, race, religion, disability discrimination | Regex pattern matching | ~0ms |
| **Hallucination** | Out-of-range ratings, empty explanations, malformed outputs | Structural validation | ~0ms |

**Severity levels:**
- **BLOCK** — stops the operation, returns HTTP 422 with violation details
- **WARN** — logs the issue, proceeds with a warning to the user

### 2.7 Human-in-the-Loop Validation

AI ratings are not the final word. After the interview, a human interviewer reviews the results and can:
- **Approve** — confirm the AI's assessment as accurate
- **Override** — provide their own rating and change the pass/fail outcome

This creates an audit trail: `validator_decision`, `validator_notes`, `validated_at` — all stored in the database.

### 2.8 LLM API Calls — Structured JSON Prompting

Every LLM call in this system uses **JSON mode** — the LLM is forced to return valid JSON objects, not free-form text. This makes parsing reliable.

**Example — Answer Evaluation:**
```
Prompt:
"You are evaluating a Senior-level candidate interviewing for Backend Engineer at Google.
 Question: Explain how you would design a rate limiter.
 Candidate's Answer: I would use a token bucket algorithm...
 Ideal Answer: A comprehensive answer would cover...
 Rate from 0 to 10.
 Return JSON: {"rating": 7.5, "explanation": "...", "knowledge_gaps": ["...", "..."]}"

Response (JSON mode guarantees valid JSON):
{"rating": 7.5, "explanation": "Good understanding of token bucket...",
 "knowledge_gaps": ["distributed rate limiting", "sliding window approach"]}
```

**Why JSON mode?** Without it, the LLM might return `"I'd rate this a 7.5 because..."` — and your code has to parse that with regex. With JSON mode, `json.loads()` always works.

---

## 3. System Architecture

### 3.1 High-Level Architecture Diagram

```
┌──────────────────────────────────────────────────────────────────────────┐
│                           DOCKER COMPOSE                                  │
│                                                                           │
│  ┌──────────────┐     ┌────────────────────────────┐     ┌─────────────┐ │
│  │  Streamlit    │────▶│      FastAPI Server         │────▶│  SQLite DB  │ │
│  │  Dashboard    │     │                            │     │ (interviews │ │
│  │  :8501        │     │  ┌──────────────────────┐  │     │  .db)       │ │
│  └──────────────┘     │  │ SessionOrchestrator   │  │     └─────────────┘ │
│                        │  │ ┌────────┬─────────┐ │  │                     │
│                        │  │ │6 agents│guardrail│ │  │                     │
│                        │  │ └────────┴─────────┘ │  │                     │
│                        │  └──────────────────────┘  │                     │
│                        │  :8000                     │                     │
│                        └─────────────┬──────────────┘                     │
│                                      │                                    │
│                         ┌────────────┼────────────┐                       │
│                         ▼                         ▼                       │
│                ┌──────────────┐          ┌──────────────┐                 │
│                │  OpenAI API  │          │  Gemini API  │  (external)     │
│                │ (GPT-4o-mini)│          │ (1.5-flash)  │                 │
│                └──────────────┘          └──────────────┘                 │
└───────────────────────────────────────────────────────────────────────────┘
```

### 3.2 Component Overview

| Component | Technology | Role | Port |
|-----------|-----------|------|------|
| **Orchestrator** | Plain Python | Coordinates agents, enforces guardrails | — |
| **Primary LLM** | OpenAI GPT-4o-mini | Question generation, answer evaluation, guidance | — |
| **Validator LLM** | Google Gemini 1.5 Flash | Cross-validates ideal answers and ratings | — |
| **API Server** | FastAPI | REST API for all interview operations | 8000 |
| **Database** | SQLite | Stores sessions, questions, answers, question bank | — |
| **Dashboard** | Streamlit | Interactive interview UI | 8501 |
| **Deployment** | Docker Compose | Runs both services with one command | — |

### 3.3 The Agentic Architecture — Every Agent Explained

This project has **8 agents** (7 focused agents + 1 orchestrator). Each agent is a Python class that inherits from `BaseAgent` and implements a single `execute()` method.

#### Agent 1: `BaseAgent` (Abstract Base Class)
- **File:** `src/agents/base.py`
- **Purpose:** Defines the interface all agents must follow
- **Methods:** `execute(**kwargs)` [abstract], `_handle_error(e, context)`
- **Why it exists:** Enforces a consistent interface across all agents. Every agent gets a logger and a standard error format. Without this, each agent would define its own method names and error handling.
- **LLM calls:** None
- **DB operations:** None

#### Agent 2: `SessionOrchestrator` (The Coordinator)
- **File:** `src/agents/orchestrator.py`
- **Purpose:** Single entry point for all interview operations. Coordinates agents and enforces guardrails.
- **Methods:**
  - `parse_resume(file_bytes, filename)` → delegates to ResumeParsingAgent + guardrails
  - `generate_questions(session_id)` → delegates to QuestionGenerationAgent + guardrails on input/output
  - `evaluate_answer(session_id, answer_text)` → delegates to AnswerEvaluationAgent + guardrails
  - `skip_question(session_id)` → no agent needed (simple DB operation)
  - `finalize_session(session_id)` → delegates to SessionFinalizer + guardrails
  - `validate_session(session_id, decision, notes)` → human validation + guardrails
- **LLM calls:** None directly — it delegates to other agents
- **DB operations:** Creates questions, creates answers, updates session state
- **Why it exists:** The orchestrator is the **guardrail enforcement point**. Every input is checked before processing, and every output is checked before returning to the user. Without a central coordinator, guardrail checks would be scattered across individual agents (easy to miss one).

#### Agent 3: `GuardrailAgent` (Safety Enforcer)
- **File:** `src/agents/guardrail_agent.py`
- **Purpose:** Validates content for safety and correctness at every boundary
- **Methods:**
  - `check_input(text)` — checks user text (JD, resume, answers, notes) for toxicity and bias
  - `check_output_questions(questions)` — checks generated questions for bias and structural issues
  - `check_output_evaluation(evaluation)` — checks ratings for hallucination (out of range, empty)
  - `check_output_guidance(guidance)` — checks guidance for structural completeness
- **Composes three checkers:** Moderation API, Bias Checker (regex), Hallucination Checker (structural)
- **LLM calls:** One call to OpenAI's free Moderation API (not the chat API)
- **DB operations:** None
- **Why it exists:** Content safety is a **cross-cutting concern** — it touches every operation. Making it a separate agent means:
  - It's independently testable (you can test bias detection without running an interview)
  - It's consistently applied (the orchestrator calls it at every boundary)
  - It's easy to extend (add a new checker without modifying other agents)

#### Agent 4: `ResumeParsingAgent` (Document Extractor)
- **File:** `src/agents/resume_parsing_agent.py`
- **Purpose:** Convert resume files (PDF, DOCX, TXT) into plain text
- **Methods:**
  - `execute(file_bytes, filename)` — routes to the appropriate parser
  - `_parse_pdf(file_bytes)` — uses PyPDF2
  - `_parse_docx(file_bytes)` — uses python-docx (paragraphs + table content)
  - `_parse_text(file_bytes)` — UTF-8 decode with error handling
- **LLM calls:** None — purely file processing
- **DB operations:** None — the orchestrator stores the extracted text
- **Why it exists:** Resume parsing is a **distinct, testable concern**. It supports multiple formats, handles edge cases (empty PDFs, non-UTF-8 text), and is completely independent of the interview logic. If you later want to add OCR support for scanned PDFs, you only modify this one agent.

#### Agent 5: `QuestionGenerationAgent` (Question Creator)
- **File:** `src/agents/question_generation_agent.py`
- **Purpose:** Generate interview questions with intelligent caching and Gemini validation
- **Workflow:**
  1. Check question bank cache (if no resume present)
  2. If cache hit → return cached questions (zero LLM calls)
  3. If cache miss → generate fresh questions via OpenAI
  4. Validate each ideal answer with Gemini in parallel (5 concurrent workers)
  5. Store results in question bank for future reuse
- **LLM calls:**
  - OpenAI: `generate_questions()` — generates N questions with ideal answers
  - Gemini: `validate_ideal_answer()` — validates/refines each ideal answer (parallel, best-effort)
- **DB operations:** `get_cached_questions()`, `upsert_question_bank()`
- **Why it exists:** Question generation is the most complex step in the system. It involves caching logic, weightage distribution (resume vs. JD), parallel Gemini validation with error handling, and question bank storage. Isolating this into a dedicated agent keeps the orchestrator clean and makes the caching logic independently testable.

#### Agent 6: `AnswerEvaluationAgent` (Answer Grader)
- **File:** `src/agents/answer_evaluation_agent.py`
- **Purpose:** Evaluate a single candidate answer with dual-LLM rating
- **Workflow:**
  1. Use Gemini-validated ideal answer if available, otherwise fall back to OpenAI's version
  2. Primary evaluation via OpenAI: rating (0-10), explanation, knowledge gaps
  3. Secondary revalidation via Gemini: independent rating check (best-effort)
- **LLM calls:**
  - OpenAI: `evaluate_answer()` — rating, explanation, knowledge gaps
  - Gemini: `revalidate_rating()` — independent rating and explanation
- **DB operations:** None — the orchestrator stores the answer
- **Why it exists:** Answer evaluation involves two LLM calls and complex fallback logic (use Gemini-validated ideal or OpenAI ideal? Did Gemini revalidation succeed?). Separating this from the orchestrator keeps each agent focused and testable.

#### Agent 7: `GuidanceAgent` (Post-Interview Advisor)
- **File:** `src/agents/guidance_agent.py`
- **Purpose:** Generate comprehensive post-interview guidance
- **Output:** Weak areas, recommendations, topics to study, pass/fail reason
- **LLM calls:** OpenAI: `generate_overall_guidance()` (one call with full Q&A summary)
- **DB operations:** None
- **Why it exists:** Guidance generation requires a different prompt structure than evaluation — it takes the entire Q&A summary and produces a different output format. Keeping it separate means you can modify guidance prompts without affecting evaluation logic.

#### Agent 8: `SessionFinalizer` (Result Calculator)
- **File:** `src/agents/session_finalizer.py`
- **Purpose:** Finalize an interview — compute the score, build Q&A summary, trigger guidance
- **Workflow:**
  1. Fetch all answers from DB
  2. Calculate average rating from non-skipped answers
  3. Determine pass/fail against threshold (default 6.0/10)
  4. Build Q&A summary text
  5. Delegate to GuidanceAgent for guidance generation
- **LLM calls:** None directly — delegates to GuidanceAgent
- **DB operations:** Reads sessions, questions, answers (does NOT write — orchestrator does)
- **Why it exists:** Finalization coordinates multiple DB reads, scoring calculations, and a sub-agent call (GuidanceAgent). Without a separate agent, this logic would bloat the orchestrator.

### 3.4 Why Some Functions Are NOT Agents

Not everything needs to be an agent. Here are the functions that are **not agents** and why:

#### Guardrail Sub-modules (`src/agents/guardrails/`)

| Module | What it does | Why NOT an agent |
|--------|-------------|-----------------|
| `types.py` | Defines `Violation`, `GuardrailResult`, `Severity`, `CheckType` | Pure data types — no behavior, no state, no LLM calls |
| `moderation.py` | Wraps OpenAI Moderation API | Pure function (stateless). One input → one output. Called by GuardrailAgent. |
| `bias_checker.py` | Regex pattern matching for discriminatory language | Pure function with zero latency. No LLM, no state, no IO. |
| `hallucination_checker.py` | Structural validation (rating range, explanation length) | Pure validation functions. Instant execution. |

**Rule of thumb:** If a function is stateless, has no side effects, and takes less than 1ms to execute, it doesn't need to be an agent. Making it an agent would add overhead (class instantiation, logger setup) for no benefit.

#### Scoring Logic (`src/interview/scoring.py`)

| Function | What it does | Why NOT an agent |
|--------|-------------|-----------------|
| `calculate_final_rating(ratings)` | Averages a list of floats | One line of math |
| `determine_pass_fail(final_rating)` | Compares to threshold | One line comparison |

These are utility functions — making them agents would be like making a `+` operator into an agent.

#### CRUD Operations (`src/db/crud.py`)

Database read/write functions are not agents. They're the data access layer. Agents use them, but they don't need agent structure (inheritance, logging, error formatting).

### 3.5 Data Flow: Life of an Interview

Let's follow a complete interview from setup to validation:

```
1. USER fills out the setup form in Streamlit dashboard
   └─▶ POST /sessions → FastAPI creates session in SQLite (status: "setup")
   └─▶ POST /sessions/{id}/upload-resume → Orchestrator:
       ├── ResumeParsingAgent extracts text from PDF/DOCX/TXT
       ├── GuardrailAgent checks resume text for bias/toxicity
       └── Stores resume_text in session

2. USER clicks "Start Interview"
   └─▶ POST /sessions/{id}/generate → Orchestrator:
       ├── GuardrailAgent checks JD text for bias/toxicity
       ├── GuardrailAgent checks resume text for bias/toxicity
       ├── QuestionGenerationAgent:
       │   ├── Checks question bank cache (skip if resume present)
       │   ├── If miss: OpenAI generates 15 questions with ideal answers
       │   ├── Gemini validates each ideal answer (5 parallel workers)
       │   └── Stores in question bank for future reuse
       ├── GuardrailAgent checks generated questions for bias/hallucination
       ├── Stores questions in DB
       └── Updates session status → "in_progress"

3. USER answers each question (repeat for all questions)
   └─▶ POST /sessions/{id}/answer → Orchestrator:
       ├── GuardrailAgent checks answer text for toxicity
       ├── AnswerEvaluationAgent:
       │   ├── OpenAI evaluates: rating (0-10), explanation, knowledge gaps
       │   └── Gemini revalidates: independent rating (best-effort)
       ├── GuardrailAgent checks evaluation output for hallucination
       ├── Stores answer + ratings in DB
       └── Advances question index

4. USER ends interview (or all questions answered)
   └─▶ POST /sessions/{id}/end → Orchestrator:
       ├── SessionFinalizer:
       │   ├── Calculates average rating from non-skipped answers
       │   ├── Determines pass/fail (threshold: 6.0/10)
       │   ├── Builds Q&A summary text
       │   └── GuidanceAgent → OpenAI generates weak areas, recommendations, topics
       ├── GuardrailAgent checks guidance output
       └── Updates session: status → "completed", stores final_rating + guidance

5. HUMAN INTERVIEWER reviews results in dashboard
   └─▶ POST /sessions/{id}/validate → Orchestrator:
       ├── GuardrailAgent checks validator notes
       ├── If "approved" → stores decision
       └── If "overridden" → stores new rating, recalculates pass/fail
```

**Total time:** ~30 seconds for question generation, ~5 seconds per answer evaluation
**Total cost:** ~$0.05-0.10 per interview (GPT-4o-mini + Gemini Flash)

---

## 4. Project Structure — Every File Explained

```
virtual_interviewer/
├── Makefile                              # One-line commands for common tasks
├── requirements.txt                      # Python dependencies
├── .env.example                          # Template for API keys (safe to commit)
├── .env                                  # Your actual API keys (never commit this!)
├── .gitignore                            # Files excluded from git
│
├── docker-compose.yml                    # Defines 2 services: api + streamlit
├── docker/
│   ├── Dockerfile.api                    # Container for the FastAPI server
│   └── Dockerfile.streamlit              # Container for the Streamlit dashboard
│
├── src/                                  # All source code
│   ├── config.py                         # Central config (reads .env, experience levels)
│   │
│   ├── agents/                           # THE CORE — the agentic system
│   │   ├── base.py                       # Abstract base class (interface + logging)
│   │   ├── orchestrator.py               # Coordinator: delegates + guardrails
│   │   ├── guardrail_agent.py            # Content safety checks
│   │   ├── resume_parsing_agent.py       # PDF/DOCX/TXT → text
│   │   ├── question_generation_agent.py  # Generates + caches + validates questions
│   │   ├── answer_evaluation_agent.py    # Rates answers (OpenAI + Gemini)
│   │   ├── guidance_agent.py             # Post-interview guidance
│   │   ├── session_finalizer.py          # Score calculation + guidance trigger
│   │   │
│   │   └── guardrails/                   # Safety sub-modules
│   │       ├── types.py                  # Violation, Severity, GuardrailResult
│   │       ├── moderation.py             # OpenAI Moderation API wrapper
│   │       ├── bias_checker.py           # Regex-based bias detection
│   │       └── hallucination_checker.py  # Structural output validation
│   │
│   ├── llm/                              # LLM client wrappers
│   │   ├── openai_client.py              # OpenAI: questions, evaluation, guidance
│   │   ├── gemini_client.py              # Gemini: validation, revalidation
│   │   └── prompts.py                    # All prompt templates
│   │
│   ├── db/                               # Database layer
│   │   ├── models.py                     # SQLite table schemas (4 tables)
│   │   ├── database.py                   # Connection management
│   │   └── crud.py                       # Create/Read/Update operations
│   │
│   ├── api/                              # REST API layer
│   │   ├── app.py                        # FastAPI application setup
│   │   ├── routes.py                     # 13 endpoint handlers
│   │   └── schemas.py                    # Pydantic v2 request/response models
│   │
│   ├── interview/
│   │   └── scoring.py                    # Rating calculation + pass/fail logic
│   │
│   └── dashboard/
│       └── app.py                        # Streamlit UI (setup, interview, results)
│
├── data/
│   └── interviews.db                     # SQLite database (created on first run)
│
└── tests/
    ├── test_agents.py                    # Agent unit tests (no LLM keys needed)
    ├── test_guardrails.py                # Guardrail checker tests
    ├── test_api.py                       # API endpoint tests
    ├── test_crud.py                      # Database CRUD tests
    └── test_engine.py                    # Legacy engine tests
```

---

## 5. Step-by-Step Build Guide

### Phase 1: Environment Setup

**What we're doing:** Setting up Python, creating a virtual environment, and installing dependencies.

**Step 1.1 — Verify Python version**

This project requires Python 3.11 or newer (Pydantic v2 and modern type hints need it).

```bash
python3 --version
# Should show 3.11+
```

If your system Python is older, install a newer version via your package manager (e.g., `brew install python@3.13` on macOS).

**Step 1.2 — Create the project directory**

```bash
mkdir virtual_interviewer
cd virtual_interviewer
```

**Step 1.3 — Create a virtual environment**

A virtual environment isolates this project's packages from your system Python.

```bash
python3 -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate
```

**Step 1.4 — Create requirements.txt**

```
# LLM
openai>=1.0.0
google-generativeai>=0.5.0

# API
fastapi>=0.108.0
uvicorn>=0.25.0
pydantic>=2.5.0
pydantic-settings>=2.1.0
python-multipart>=0.0.6

# Dashboard
streamlit>=1.30.0

# HTTP client (for Streamlit -> API calls, and tests)
httpx>=0.26.0
requests>=2.31.0

# Testing
pytest>=7.4.0

# Document parsing
PyPDF2>=3.0.0
python-docx>=1.0.0

# Utilities
python-dotenv>=1.0.0
```

**What each package does:**
- `openai` — Official Python client for the OpenAI API (GPT-4o-mini)
- `google-generativeai` — Google's Gemini API client for validation
- `fastapi` — Modern async web framework for building the REST API
- `uvicorn` — ASGI server that runs FastAPI
- `pydantic` / `pydantic-settings` — Data validation and settings management
- `python-multipart` — Required for file uploads (resume parsing)
- `streamlit` — Framework for the dashboard UI
- `httpx` — HTTP client (used by FastAPI's test client)
- `requests` — HTTP client (used by Streamlit to call the API)
- `pytest` — Test framework
- `PyPDF2` — PDF text extraction
- `python-docx` — DOCX text extraction
- `python-dotenv` — Loads `.env` files into environment variables

**Step 1.5 — Install dependencies**

```bash
pip install -r requirements.txt
```

**Step 1.6 — Create .env file**

Environment variables keep secrets (API keys) out of your code.

Create `.env.example` (safe to commit):
```
# OpenAI API Key (required — primary LLM for question generation and evaluation)
# Get yours at https://platform.openai.com/api-keys
OPENAI_API_KEY=your-openai-api-key-here

# OpenAI model (gpt-4o-mini is fast and cheap for demos)
OPENAI_MODEL=gpt-4o-mini

# Google Gemini API Key (optional — used for revalidation of ideal answers and ratings)
# Get yours at https://aistudio.google.com/app/apikey
GEMINI_API_KEY=your-gemini-api-key-here

# Gemini model
GEMINI_MODEL=gemini-1.5-flash

# Interview settings
MAX_QUESTIONS=15
PASS_THRESHOLD=6.0
```

Copy to `.env` and fill in your API keys:
```bash
cp .env.example .env
# Edit .env with your actual keys
```

**Step 1.7 — Create .gitignore**

```
.venv/
__pycache__/
*.pyc
.env
*.egg-info/
.pytest_cache/
```

**Step 1.8 — Create Makefile**

```makefile
.PHONY: setup docker-up docker-down docker-logs docker-ps serve dashboard test clean clean-all

# --- Setup ---
setup:
	cp -n .env.example .env || true
	pip install -r requirements.txt
	PYTHONPATH=src python -c "from db.database import init_db; init_db()"
	@echo "Setup complete. Edit .env with your OPENAI_API_KEY and optionally GEMINI_API_KEY."

# --- Docker ---
docker-up:
	docker compose up -d --build

docker-down:
	docker compose down

docker-logs:
	docker compose logs -f

docker-ps:
	docker compose ps

# --- Local Development ---
serve:
	PYTHONPATH=src uvicorn api.app:app --host 0.0.0.0 --port 8000 --reload

dashboard:
	streamlit run src/dashboard/app.py

# --- Testing ---
test:
	PYTHONPATH=src pytest tests/ -v

# --- Cleanup (preserves database) ---
clean:
	docker compose down
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	@echo "Cleaned up (database preserved)."

# --- Full cleanup (deletes everything including database) ---
clean-all:
	docker compose down -v
	rm -f data/interviews.db
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	@echo "Full cleanup done (database deleted)."
```

**Key commands:**

| Command | What it does |
|---------|-------------|
| `make setup` | Install dependencies, create `.env` from template, initialize DB |
| `make docker-up` | Build and start Docker containers |
| `make serve` | Run API server locally (for development) |
| `make dashboard` | Run Streamlit dashboard locally |
| `make test` | Run all tests |
| `make clean` | Stop containers, clear caches. **Preserves your database.** |
| `make clean-all` | Full wipe including database (for fresh start) |

**Why `PYTHONPATH=src`?** Our source code is in `src/`, but Python doesn't know that by default. Setting `PYTHONPATH=src` lets Python find `from config import settings`, `from agents.orchestrator import ...`, etc.

---

### Phase 2: Configuration & Database

**What we're doing:** Building the central config system, database schema, and data access layer.

**Step 2.1 — Create the source directory structure**

```bash
mkdir -p src/agents/guardrails src/api src/db src/llm src/interview src/dashboard

# Create __init__.py files (required for Python to treat directories as packages)
touch src/__init__.py src/agents/__init__.py src/agents/guardrails/__init__.py
touch src/api/__init__.py src/db/__init__.py src/llm/__init__.py
touch src/interview/__init__.py
```

These files can be empty. Without them, Python won't recognize the directories as importable packages, and you'll get `ModuleNotFoundError`.

**Step 2.2 — Central configuration: `src/config.py`**

This file uses Pydantic's `BaseSettings` to load configuration from environment variables. It also defines the experience level profiles — the single source of truth for what "Senior" or "Lead" means.

```python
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
```

**How it works:**
- `BaseSettings` automatically maps environment variables to fields. `OPENAI_API_KEY` → `openai_api_key`.
- `EXPERIENCE_LEVELS` is a dict used by the LLM prompts to calibrate question difficulty and evaluation standards. When the prompt says "evaluate for a Senior-level candidate," it includes the Senior profile (8-12 years, system design depth, etc.).
- `question_bank_ttl_days = 30` controls how long cached questions remain valid.

**Step 2.3 — Database schema: `src/db/models.py`**

Four tables capture the complete interview lifecycle:

```python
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
```

**Key design choices:**
- **`sessions`** tracks the full lifecycle: setup → in_progress → completed → validated
- **`questions`** stores both OpenAI's ideal answer and Gemini's validated version
- **`answers`** stores both OpenAI's rating and Gemini's independent rating
- **`question_bank`** has a `UNIQUE(role, experience_level, question_text)` constraint — this is the cache key
- **`overall_guidance`** is stored as JSON text in the session — keeps things simple
- **No ORM** — raw SQL is transparent, testable, and there's no learning curve beyond SQL itself

**Step 2.4 — Database connection: `src/db/database.py`**

```python
"""
SQLite database connection management.

Provides a context manager for database access and handles initialization.
The database file is created automatically on first use.
"""

import os
import sqlite3
from contextlib import contextmanager

from config import settings
from db.models import ALL_TABLES


def _get_db_path() -> str:
    """Resolve the database path and ensure the parent directory exists."""
    db_path = settings.database_path
    os.makedirs(os.path.dirname(db_path) if os.path.dirname(db_path) else ".", exist_ok=True)
    return db_path


def init_db():
    """Create tables if they don't exist. Safe to call multiple times."""
    with get_db() as conn:
        for table_sql in ALL_TABLES:
            conn.execute(table_sql)


@contextmanager
def get_db():
    """
    Yield a database connection with dict-like row access.

    Auto-commits on success, rolls back on error, always closes.
    """
    conn = sqlite3.connect(_get_db_path())
    conn.row_factory = sqlite3.Row  # Access columns by name
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
```

**Key details:**
- `row_factory = sqlite3.Row` lets you access columns by name: `row["role"]` instead of `row[0]`
- `PRAGMA foreign_keys = ON` enforces foreign key constraints (SQLite disables them by default)
- `init_db()` uses `CREATE TABLE IF NOT EXISTS` — safe to call repeatedly

**Step 2.5 — CRUD operations: `src/db/crud.py`**

This file contains all database read/write functions.

```python
"""
CRUD operations for the Virtual Interviewer database.

Simple functions that read/write to SQLite.
Each function opens its own connection via get_db() — fine for a demo.
"""

import json
import uuid
from datetime import datetime, timezone
from typing import Optional

from db.database import get_db


# ---------------------------------------------------------------------------
# Sessions
# ---------------------------------------------------------------------------

def create_session(role: str, organization: str, experience_level: str,
                   job_description: Optional[str] = None,
                   resume_text: Optional[str] = None,
                   resume_weightage: int = 50,
                   jd_weightage: int = 50,
                   max_questions: int = 15) -> str:
    """Insert a new interview session. Returns the generated session ID."""
    session_id = str(uuid.uuid4())[:8]
    with get_db() as conn:
        conn.execute(
            """
            INSERT INTO sessions (id, role, job_description, organization,
                                  experience_level, resume_text,
                                  resume_weightage, jd_weightage,
                                  max_questions, status)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'setup')
            """,
            (session_id, role, job_description, organization,
             experience_level, resume_text, resume_weightage, jd_weightage,
             max_questions),
        )
    return session_id


def get_session(session_id: str) -> Optional[dict]:
    """Fetch a single session by ID. Returns None if not found."""
    with get_db() as conn:
        row = conn.execute(
            "SELECT * FROM sessions WHERE id = ?", (session_id,)
        ).fetchone()
    if row is None:
        return None
    session = dict(row)
    if session.get("overall_guidance"):
        session["overall_guidance"] = json.loads(session["overall_guidance"])
    return session


def list_sessions(limit: int = 50) -> list[dict]:
    """List sessions, most recent first."""
    with get_db() as conn:
        rows = conn.execute(
            "SELECT * FROM sessions ORDER BY created_at DESC LIMIT ?",
            (limit,),
        ).fetchall()
    sessions = []
    for row in rows:
        session = dict(row)
        if session.get("overall_guidance"):
            session["overall_guidance"] = json.loads(session["overall_guidance"])
        sessions.append(session)
    return sessions


def update_session(session_id: str, **fields) -> None:
    """Update specific fields on a session."""
    if not fields:
        return
    if "overall_guidance" in fields and isinstance(fields["overall_guidance"], dict):
        fields["overall_guidance"] = json.dumps(fields["overall_guidance"])
    set_clause = ", ".join(f"{key} = ?" for key in fields)
    values = list(fields.values()) + [session_id]
    with get_db() as conn:
        conn.execute(
            f"UPDATE sessions SET {set_clause} WHERE id = ?",
            values,
        )


# ---------------------------------------------------------------------------
# Questions
# ---------------------------------------------------------------------------

def create_question(session_id: str, question_index: int, question_text: str,
                    category: str, difficulty: str, ideal_answer_guidance: str,
                    gemini_validated_ideal: Optional[str] = None,
                    validation_status: str = "pending",
                    source: str = "general",
                    question_bank_id: Optional[str] = None) -> str:
    """Insert a question for a session. Returns the question ID."""
    question_id = str(uuid.uuid4())[:8]
    with get_db() as conn:
        conn.execute(
            """
            INSERT INTO questions (id, session_id, question_index, question_text,
                                   category, difficulty, ideal_answer_guidance,
                                   gemini_validated_ideal, ideal_answer_validation_status,
                                   source, question_bank_id)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (question_id, session_id, question_index, question_text,
             category, difficulty, ideal_answer_guidance,
             gemini_validated_ideal, validation_status, source, question_bank_id),
        )
    return question_id


def get_question_by_index(session_id: str, index: int) -> Optional[dict]:
    """Fetch a question by session ID and index."""
    with get_db() as conn:
        row = conn.execute(
            "SELECT * FROM questions WHERE session_id = ? AND question_index = ?",
            (session_id, index),
        ).fetchone()
    return dict(row) if row else None


def list_questions(session_id: str) -> list[dict]:
    """List all questions for a session, ordered by index."""
    with get_db() as conn:
        rows = conn.execute(
            "SELECT * FROM questions WHERE session_id = ? ORDER BY question_index",
            (session_id,),
        ).fetchall()
    return [dict(row) for row in rows]


# ---------------------------------------------------------------------------
# Answers
# ---------------------------------------------------------------------------

def create_answer(question_id: str, session_id: str, answer_text: str,
                  input_method: str = "text", rating: Optional[float] = None,
                  rating_explanation: Optional[str] = None,
                  gemini_rating: Optional[float] = None,
                  gemini_explanation: Optional[str] = None,
                  knowledge_gaps: Optional[list] = None) -> str:
    """Insert an answer. Returns the answer ID."""
    answer_id = str(uuid.uuid4())[:8]
    gaps_json = json.dumps(knowledge_gaps) if knowledge_gaps else None
    with get_db() as conn:
        conn.execute(
            """
            INSERT INTO answers (id, question_id, session_id, answer_text, input_method,
                                 rating, rating_explanation, gemini_rating,
                                 gemini_explanation, knowledge_gaps)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (answer_id, question_id, session_id, answer_text, input_method,
             rating, rating_explanation, gemini_rating, gemini_explanation, gaps_json),
        )
    return answer_id


def get_answer_for_question(question_id: str) -> Optional[dict]:
    """Fetch the answer for a specific question."""
    with get_db() as conn:
        row = conn.execute(
            "SELECT * FROM answers WHERE question_id = ?", (question_id,)
        ).fetchone()
    if row is None:
        return None
    answer = dict(row)
    if answer.get("knowledge_gaps"):
        answer["knowledge_gaps"] = json.loads(answer["knowledge_gaps"])
    return answer


def list_answers(session_id: str) -> list[dict]:
    """List all answers for a session."""
    with get_db() as conn:
        rows = conn.execute(
            "SELECT * FROM answers WHERE session_id = ? ORDER BY created_at",
            (session_id,),
        ).fetchall()
    answers = []
    for row in rows:
        answer = dict(row)
        if answer.get("knowledge_gaps"):
            answer["knowledge_gaps"] = json.loads(answer["knowledge_gaps"])
        answers.append(answer)
    return answers


# ---------------------------------------------------------------------------
# Question Bank
# ---------------------------------------------------------------------------

def get_cached_questions(role: str, experience_level: str,
                         ttl_days: int = 30) -> list[dict]:
    """
    Fetch cached questions from the question bank for a role+level.
    Only returns entries updated within ttl_days.
    """
    with get_db() as conn:
        rows = conn.execute(
            """
            SELECT * FROM question_bank
            WHERE role = ? AND experience_level = ?
              AND julianday('now') - julianday(updated_at) <= ?
            ORDER BY created_at
            """,
            (role, experience_level, ttl_days),
        ).fetchall()
    return [dict(row) for row in rows]


def upsert_question_bank(role: str, experience_level: str, question_text: str,
                          category: str, difficulty: str,
                          ideal_answer_openai: str,
                          ideal_answer_gemini_validated: Optional[str] = None,
                          validation_status: str = "pending",
                          validation_error: Optional[str] = None) -> str:
    """
    Insert or update a question in the bank.
    Uses the (role, experience_level, question_text) unique constraint.
    Returns the question bank ID.
    """
    bank_id = str(uuid.uuid4())[:8]
    now = datetime.now(timezone.utc).isoformat()
    with get_db() as conn:
        # Try update first
        cursor = conn.execute(
            """
            UPDATE question_bank
            SET category = ?, difficulty = ?, ideal_answer_openai = ?,
                ideal_answer_gemini_validated = ?, validation_status = ?,
                validation_error = ?, updated_at = ?
            WHERE role = ? AND experience_level = ? AND question_text = ?
            """,
            (category, difficulty, ideal_answer_openai,
             ideal_answer_gemini_validated, validation_status,
             validation_error, now,
             role, experience_level, question_text),
        )
        if cursor.rowcount > 0:
            # Return existing ID
            row = conn.execute(
                "SELECT id FROM question_bank WHERE role = ? AND experience_level = ? AND question_text = ?",
                (role, experience_level, question_text),
            ).fetchone()
            return row["id"]
        else:
            conn.execute(
                """
                INSERT INTO question_bank (id, role, experience_level, question_text,
                                           category, difficulty, ideal_answer_openai,
                                           ideal_answer_gemini_validated, validation_status,
                                           validation_error, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (bank_id, role, experience_level, question_text,
                 category, difficulty, ideal_answer_openai,
                 ideal_answer_gemini_validated, validation_status,
                 validation_error, now, now),
            )
            return bank_id


def get_stats() -> dict:
    """Get aggregate statistics."""
    with get_db() as conn:
        total_sessions = conn.execute("SELECT COUNT(*) FROM sessions").fetchone()[0]
        completed = conn.execute(
            "SELECT COUNT(*) FROM sessions WHERE status IN ('completed', 'validated')"
        ).fetchone()[0]
        passed = conn.execute(
            "SELECT COUNT(*) FROM sessions WHERE pass_fail = 'PASS'"
        ).fetchone()[0]
        avg_rating = conn.execute(
            "SELECT AVG(final_rating) FROM sessions WHERE final_rating IS NOT NULL"
        ).fetchone()[0]
        total_bank = conn.execute("SELECT COUNT(*) FROM question_bank").fetchone()[0]

    return {
        "total_sessions": total_sessions,
        "completed_sessions": completed,
        "passed": passed,
        "failed": completed - passed,
        "pass_rate": round((passed / completed * 100) if completed > 0 else 0, 1),
        "avg_rating": round(avg_rating, 1) if avg_rating else 0,
        "question_bank_size": total_bank,
    }
```

**Notable patterns:**
- `uuid.uuid4()[:8]` generates short, readable IDs like `a1b2c3d4`
- `knowledge_gaps` is stored as JSON text, deserialized on read
- `upsert_question_bank` uses an update-then-insert pattern instead of SQLite's `INSERT OR REPLACE` to preserve the existing ID
- `get_cached_questions` uses `julianday()` for date arithmetic — only returns questions updated within the TTL window

---

### Phase 3: LLM Clients (OpenAI + Gemini)

**What we're doing:** Building wrapper classes that abstract away the raw API calls to OpenAI and Gemini.

**Step 3.1 — Prompt templates: `src/llm/prompts.py`**

All prompts live in one file. This makes it easy to review, tweak, and A/B test them.

```python
"""
Prompt templates for the Virtual Interviewer.

All prompts are designed to return structured JSON for reliable parsing.
"""

QUESTION_GENERATION = """You are an expert interviewer at {organization}.
Generate exactly {max_questions} interview questions for a {experience_level}-level {role} position.

{level_context}

{jd_section}

{resume_section}

{weightage_section}

IMPORTANT: Adjust the question type mix based on the role:
- For technical/engineering roles: ~60% Technical, ~20% Behavioral, ~20% Strategic/System Design
- For management/leadership roles: ~40% Strategic, ~30% Behavioral, ~30% Technical
- For product/business roles: ~35% Strategic, ~35% Behavioral, ~30% Technical

Question categories: Technical, Behavioral, System Design, Problem-Solving, Strategic

Requirements:
- ALL questions MUST be at {experience_level} level difficulty and depth
- For each question provide the ideal answer (3-5 key points)
- Indicate source: resume, jd, or general

Return JSON: {{"questions": [{{"text": "...", "category": "...", "difficulty": "...",
              "ideal_answer": "...", "source": "resume|jd|general"}}]}}"""

ANSWER_EVALUATION = """You are evaluating a {experience_level}-level candidate
interviewing for {role} at {organization}.

{level_context}

Question: {question}
Category: {category}

Candidate's Answer: {answer}

Reference Ideal Answer: {ideal_answer}

Rate from 0 to 10 considering: accuracy, depth for level, communication, practical
understanding, relevance.

Return JSON: {{"rating": 7.5, "explanation": "...", "knowledge_gaps": ["...", "..."]}}"""

GEMINI_VALIDATE_IDEAL_ANSWER = """Review and refine this ideal answer.
Role: {role}, Level: {experience_level}, Org: {organization}
Question: {question_text} ({category})
OpenAI's Ideal Answer: {ideal_answer}

Consider: accuracy, completeness, depth appropriateness, factual correctness.

Return JSON: {{"validated_answer": "...", "changes_made": "..."}}"""

GEMINI_REVALIDATE_RATING = """Provide your independent assessment.
Role: {role} ({experience_level} level)
Question: {question} ({category})
Candidate's Answer: {answer}
Original Rating: {openai_rating}/10
Original Explanation: {openai_explanation}

Return JSON: {{"rating": 7.5, "explanation": "..."}}"""

OVERALL_GUIDANCE = """Based on this complete interview for {role}
({experience_level} level) at {organization}:

{level_context}

{qa_summary}

Overall Score: {avg_rating}/10

Provide: weak areas, recommendations, study topics, pass/fail justification
(threshold: {pass_threshold}/10).

Return JSON: {{"weak_areas": ["..."], "recommendations": ["..."],
              "topics_to_study": ["..."], "pass_fail_reason": "..."}}"""
```

**Design notes:**
- Double braces `{{` escape to single braces `{` in `.format()` — needed for the JSON examples
- `{level_context}` is injected by the client — it includes years of experience, question depth, and expected scope
- Each prompt ends with an explicit JSON structure — this, combined with JSON mode, ensures reliable parsing

**Step 3.2 — OpenAI client: `src/llm/openai_client.py`**

```python
"""
OpenAI client wrapper for the Virtual Interviewer.

Handles question generation, answer evaluation, and overall guidance.
All responses use JSON mode for reliable parsing.
"""

import json
import logging

from openai import OpenAI

from config import settings, EXPERIENCE_LEVELS
from llm.prompts import QUESTION_GENERATION, ANSWER_EVALUATION, OVERALL_GUIDANCE

logger = logging.getLogger(__name__)


def _build_level_context(experience_level: str) -> str:
    """Build a context block describing what is expected at this experience level."""
    level = EXPERIENCE_LEVELS.get(experience_level)
    if not level:
        return f"Experience Level: {experience_level}"
    return (
        f"EXPERIENCE LEVEL CONTEXT — {experience_level} ({level['years']} years):\n"
        f"- Profile: {level['description']}\n"
        f"- Question depth: {level['question_depth']}\n"
        f"- Expected scope: {level['expected_scope']}"
    )


class OpenAIClient:
    """Wrapper around OpenAI API for interview operations."""

    def __init__(self):
        self.client = OpenAI(api_key=settings.openai_api_key)
        self.model = settings.openai_model

    def _call(self, prompt: str) -> dict:
        """Make an OpenAI API call with JSON response format."""
        response = self.client.chat.completions.create(
            model=self.model,
            messages=[{"role": "user", "content": prompt}],
            response_format={"type": "json_object"},
            temperature=0.7,
        )
        return json.loads(response.choices[0].message.content)

    def generate_questions(self, role: str, experience_level: str,
                           organization: str, job_description: str = None,
                           resume_text: str = None,
                           resume_weightage: int = 50,
                           jd_weightage: int = 50,
                           max_questions: int = 15) -> list[dict]:
        """Generate interview questions with ideal answers, distributed by weightage."""
        jd_section = f"Job Description:\n{job_description}" if job_description else "No specific job description provided."

        resume_section = ""
        if resume_text:
            resume_section = f"Candidate's Resume:\n{resume_text}"
        else:
            resume_section = "No resume provided."

        # Build weightage instruction
        if resume_text and job_description:
            resume_q = round(max_questions * resume_weightage / 100)
            jd_q = max_questions - resume_q
            weightage_section = (
                f"QUESTION DISTRIBUTION: Generate approximately {resume_q} questions "
                f"based on the candidate's resume (testing their claimed skills and experience) "
                f"and approximately {jd_q} questions based on the job description requirements. "
                f"This reflects a {resume_weightage}% resume / {jd_weightage}% JD weightage."
            )
        elif resume_text:
            resume_q = round(max_questions * resume_weightage / 100)
            role_q = max_questions - resume_q
            weightage_section = (
                f"QUESTION DISTRIBUTION: Generate approximately {resume_q} questions "
                f"based on the candidate's resume (testing their claimed skills and experience) "
                f"and approximately {role_q} questions based on the role description and general expectations "
                f"for a {experience_level}-level {role}. "
                f"This reflects a {resume_weightage}% resume / {100 - resume_weightage}% role description weightage."
            )
        elif job_description:
            weightage_section = (
                "Focus questions primarily on the job description requirements."
            )
        else:
            weightage_section = (
                "Generate general interview questions appropriate for the role and level."
            )

        prompt = QUESTION_GENERATION.format(
            organization=organization,
            max_questions=max_questions,
            experience_level=experience_level,
            role=role,
            level_context=_build_level_context(experience_level),
            jd_section=jd_section,
            resume_section=resume_section,
            weightage_section=weightage_section,
        )

        result = self._call(prompt)
        questions = result.get("questions", [])
        logger.info(f"Generated {len(questions)} questions for {role} ({experience_level})")
        return questions

    def evaluate_answer(self, question: str, answer: str, role: str,
                        experience_level: str, organization: str,
                        category: str, ideal_answer: str) -> dict:
        """Evaluate a candidate's answer and return rating + explanation."""
        prompt = ANSWER_EVALUATION.format(
            experience_level=experience_level,
            role=role,
            organization=organization,
            level_context=_build_level_context(experience_level),
            question=question,
            category=category,
            answer=answer,
            ideal_answer=ideal_answer,
        )

        result = self._call(prompt)
        return {
            "rating": float(result.get("rating", 0)),
            "explanation": result.get("explanation", ""),
            "knowledge_gaps": result.get("knowledge_gaps", []),
        }

    def generate_overall_guidance(self, session: dict,
                                  qa_summary: str,
                                  avg_rating: float) -> dict:
        """Generate overall guidance after interview completion."""
        prompt = OVERALL_GUIDANCE.format(
            role=session["role"],
            experience_level=session["experience_level"],
            organization=session["organization"],
            level_context=_build_level_context(session["experience_level"]),
            qa_summary=qa_summary,
            avg_rating=round(avg_rating, 1),
            pass_threshold=settings.pass_threshold,
        )

        result = self._call(prompt)
        return {
            "weak_areas": result.get("weak_areas", []),
            "recommendations": result.get("recommendations", []),
            "topics_to_study": result.get("topics_to_study", []),
            "pass_fail_reason": result.get("pass_fail_reason", ""),
        }
```

**Key design details:**
- `response_format={"type": "json_object"}` forces OpenAI to return valid JSON — no regex parsing or code fence stripping needed
- `_build_level_context()` is a module-level function (not a method) because it's pure logic with no state — used by all three LLM operations
- The weightage distribution logic in `generate_questions()` handles four cases: resume+JD, resume-only, JD-only, and neither — calculating exact question counts per source
- `temperature=0.7` gives creative but consistent question generation

**Step 3.3 — Gemini client: `src/llm/gemini_client.py`**

```python
"""
Google Gemini client wrapper for the Virtual Interviewer.

Handles two validation roles:
1. Validate/refine ideal answers generated by OpenAI
2. Revalidate candidate answer ratings

All Gemini operations are best-effort — if unavailable, the system
proceeds with OpenAI-only results and flags the issue.
"""

import json
import logging
from typing import Optional

from config import settings
from llm.prompts import GEMINI_VALIDATE_IDEAL_ANSWER, GEMINI_REVALIDATE_RATING

logger = logging.getLogger(__name__)


class GeminiValidationResult:
    """Result of a Gemini validation attempt."""

    def __init__(self, success: bool, data: Optional[dict] = None,
                 error: Optional[str] = None):
        self.success = success
        self.data = data or {}
        self.error = error

    @property
    def resolution_guidance(self) -> str:
        """Return user-facing guidance for resolving Gemini issues."""
        if not self.error:
            return ""
        if "api_key" in self.error.lower() or "invalid" in self.error.lower():
            return (
                "Check that GEMINI_API_KEY is set correctly in your .env file. "
                "Get a key at https://aistudio.google.com/app/apikey"
            )
        if "quota" in self.error.lower() or "rate" in self.error.lower():
            return (
                "Gemini API quota exceeded. Check your usage at "
                "https://console.cloud.google.com and wait or upgrade your plan."
            )
        return (
            "Check your network connectivity and verify the Gemini API key "
            "in your .env file. Key: https://aistudio.google.com/app/apikey"
        )


class GeminiClient:
    """Wrapper around Google Gemini API for validation operations."""

    def __init__(self):
        self.api_key = settings.gemini_api_key
        self.model_name = settings.gemini_model
        self._client = None

    def _get_client(self):
        """Lazy-initialize the Gemini client."""
        if self._client is None:
            if not self.api_key:
                raise ValueError(
                    "GEMINI_API_KEY not configured. "
                    "Set it in .env to enable Gemini validation."
                )
            import google.generativeai as genai
            genai.configure(api_key=self.api_key)
            self._client = genai.GenerativeModel(self.model_name)
        return self._client

    def _call(self, prompt: str) -> dict:
        """Make a Gemini API call and parse JSON response."""
        model = self._get_client()
        response = model.generate_content(
            prompt,
            generation_config={"response_mime_type": "application/json"},
        )
        return json.loads(response.text)

    def validate_ideal_answer(self, role: str, experience_level: str,
                              organization: str, question_text: str,
                              category: str,
                              ideal_answer: str) -> GeminiValidationResult:
        """
        Validate and refine an ideal answer generated by OpenAI.

        Returns a GeminiValidationResult with the validated answer or error info.
        """
        try:
            prompt = GEMINI_VALIDATE_IDEAL_ANSWER.format(
                role=role,
                experience_level=experience_level,
                organization=organization,
                question_text=question_text,
                category=category,
                ideal_answer=ideal_answer,
            )
            result = self._call(prompt)
            validated = result.get("validated_answer", ideal_answer)
            logger.info(f"Gemini validated ideal answer. Changes: {result.get('changes_made', 'N/A')}")
            return GeminiValidationResult(success=True, data={"validated_answer": validated})

        except Exception as e:
            error_msg = str(e)
            logger.warning(f"Gemini ideal answer validation failed: {error_msg}")
            return GeminiValidationResult(success=False, error=error_msg)

    def revalidate_rating(self, role: str, experience_level: str,
                          question: str, category: str, answer: str,
                          openai_rating: float,
                          openai_explanation: str) -> GeminiValidationResult:
        """
        Independently revalidate an answer rating from OpenAI.

        Returns a GeminiValidationResult with Gemini's independent rating.
        """
        try:
            prompt = GEMINI_REVALIDATE_RATING.format(
                role=role,
                experience_level=experience_level,
                question=question,
                category=category,
                answer=answer,
                openai_rating=openai_rating,
                openai_explanation=openai_explanation,
            )
            result = self._call(prompt)
            return GeminiValidationResult(
                success=True,
                data={
                    "rating": float(result.get("rating", 0)),
                    "explanation": result.get("explanation", ""),
                },
            )

        except Exception as e:
            error_msg = str(e)
            logger.warning(f"Gemini rating revalidation failed: {error_msg}")
            return GeminiValidationResult(success=False, error=error_msg)
```

**Key design patterns:**
- **`GeminiValidationResult`** wraps every Gemini call. On success, it contains data. On failure, it contains an error message and resolution guidance. The calling code never needs try/except — it just checks `result.success`
- **Lazy initialization** (`_get_client`) — the Gemini SDK is only imported and configured when the first call is made. If Gemini is never used (no API key), no resources are wasted
- **`response_mime_type: "application/json"`** — Gemini's equivalent of OpenAI's JSON mode. Forces structured JSON output without code fences
- **Best-effort pattern** — every method catches all exceptions and returns a `GeminiValidationResult` with `success=False` instead of crashing the interview flow

---

### Phase 4: The Agent Core (8 Agents)

**What we're doing:** Building the agentic system — one class per responsibility.

Each agent inherits from `BaseAgent`, implements `execute()`, and focuses on one task. The orchestrator coordinates them all.

**Step 4.1 — Base agent: `src/agents/base.py`**

```python
"""Base agent class. All agents inherit from this."""

import logging
from abc import ABC, abstractmethod


class BaseAgent(ABC):
    """Abstract base for all interview agents."""

    def __init__(self):
        self.logger = logging.getLogger(self.__class__.__name__)

    @abstractmethod
    def execute(self, **kwargs):
        """Execute the agent's single responsibility. Subclasses must implement."""
        ...

    def _handle_error(self, e: Exception, context: str = "") -> dict:
        """Consistent error formatting across agents."""
        msg = f"{self.__class__.__name__} error"
        if context:
            msg += f" ({context})"
        msg += f": {str(e)}"
        self.logger.error(msg)
        return {"error": msg}
```

**Step 4.2 — Orchestrator: `src/agents/orchestrator.py`**

The orchestrator is the largest agent (265 lines). It coordinates all other agents and enforces guardrails at every boundary. Every method follows the pattern: **check input → delegate to agent → check output → store in DB**.

```python
"""
SessionOrchestrator — coordinates all agents and enforces guardrails at every boundary.

This is the single entry point called by routes.py. It replaces the monolithic
InterviewEngine with a pipeline of focused agents.
"""

from datetime import datetime, timezone

from agents.base import BaseAgent
from agents.guardrail_agent import GuardrailAgent
from agents.resume_parsing_agent import ResumeParsingAgent
from agents.question_generation_agent import QuestionGenerationAgent
from agents.answer_evaluation_agent import AnswerEvaluationAgent
from agents.session_finalizer import SessionFinalizer
from agents.guardrails.types import GuardrailResult
from db import crud
from interview.scoring import determine_pass_fail


class GuardrailBlockError(Exception):
    """Raised when a guardrail check blocks an operation."""

    def __init__(self, result: GuardrailResult):
        self.result = result
        details = "; ".join(v.detail for v in result.violations)
        super().__init__(f"Content blocked by guardrails: {details}")


class SessionOrchestrator(BaseAgent):
    """Coordinate all agents with guardrail enforcement at every boundary."""

    def __init__(self):
        super().__init__()
        self.guardrail = GuardrailAgent()
        self.resume_parser = ResumeParsingAgent()
        self.question_gen = QuestionGenerationAgent()
        self.answer_eval = AnswerEvaluationAgent()
        self.finalizer = SessionFinalizer()

    def execute(self, **kwargs):
        raise NotImplementedError("Use specific methods: generate_questions, evaluate_answer, etc.")

    def parse_resume(self, file_bytes: bytes, filename: str) -> dict:
        """
        Parse a resume file and check content for safety.

        Returns: {"resume_text": str, "guardrail_warnings": [str]}
        """
        # Parse
        text = self.resume_parser.execute(file_bytes=file_bytes, filename=filename)

        # Guardrail check on extracted text
        result = self.guardrail.check_input(text)
        if result.has_blocks:
            raise GuardrailBlockError(result)

        return {
            "resume_text": text,
            "guardrail_warnings": result.warning_messages,
        }

    def generate_questions(self, session_id: str) -> dict:
        """
        Generate questions with guardrail checks on inputs and outputs.

        Returns: {"questions": [...], "gemini_warnings": [...], "guardrail_warnings": [...]}
        """
        session = crud.get_session(session_id)
        if not session:
            raise ValueError(f"Session {session_id} not found")

        guardrail_warnings = []

        # Guardrail: check JD input
        if session.get("job_description"):
            result = self.guardrail.check_input(session["job_description"])
            if result.has_blocks:
                raise GuardrailBlockError(result)
            guardrail_warnings.extend(result.warning_messages)

        # Guardrail: check resume input
        if session.get("resume_text"):
            result = self.guardrail.check_input(session["resume_text"])
            if result.has_blocks:
                raise GuardrailBlockError(result)
            guardrail_warnings.extend(result.warning_messages)

        # Generate questions
        gen_result = self.question_gen.execute(session=session)

        # Guardrail: check generated questions
        result = self.guardrail.check_output_questions(gen_result["questions"])
        guardrail_warnings.extend(result.warning_messages)

        # Store questions in DB
        for i, q in enumerate(gen_result["questions"]):
            crud.create_question(
                session_id=session_id,
                question_index=i,
                question_text=q["text"],
                category=q["category"],
                difficulty=q["difficulty"],
                ideal_answer_guidance=q["ideal_answer"],
                gemini_validated_ideal=q.get("gemini_validated_ideal"),
                validation_status=q.get("validation_status", "pending"),
                source=q.get("source", "general"),
                question_bank_id=q.get("question_bank_id"),
            )

        total = len(gen_result["questions"])
        crud.update_session(session_id, status="in_progress", total_questions=total)

        return {
            "questions": crud.list_questions(session_id),
            "gemini_warnings": gen_result.get("gemini_warnings", []),
            "guardrail_warnings": guardrail_warnings,
        }

    def evaluate_answer(self, session_id: str, answer_text: str,
                        input_method: str = "text") -> dict:
        """
        Evaluate an answer with guardrail checks on input and output.

        Returns evaluation result with ratings, gaps, and warning info.
        """
        session = crud.get_session(session_id)
        if not session:
            raise ValueError(f"Session {session_id} not found")

        question = crud.get_question_by_index(session_id, session["current_question_index"])
        if not question:
            raise ValueError("No current question found")

        guardrail_warnings = []

        # Guardrail: check answer input
        result = self.guardrail.check_input(answer_text)
        if result.has_blocks:
            raise GuardrailBlockError(result)
        guardrail_warnings.extend(result.warning_messages)

        # Evaluate
        eval_result = self.answer_eval.execute(
            session=session,
            question=question,
            answer_text=answer_text,
        )

        # Guardrail: check evaluation output
        result = self.guardrail.check_output_evaluation(eval_result)
        guardrail_warnings.extend(result.warning_messages)

        # Store answer in DB
        crud.create_answer(
            question_id=question["id"],
            session_id=session_id,
            answer_text=answer_text,
            input_method=input_method,
            rating=eval_result["rating"],
            rating_explanation=eval_result["explanation"],
            gemini_rating=eval_result.get("gemini_rating"),
            gemini_explanation=eval_result.get("gemini_explanation"),
            knowledge_gaps=eval_result.get("knowledge_gaps", []),
        )

        # Advance question index
        next_index = session["current_question_index"] + 1
        is_last = next_index >= session["total_questions"]

        if not is_last:
            crud.update_session(session_id, current_question_index=next_index)

        return {
            "rating": eval_result["rating"],
            "explanation": eval_result["explanation"],
            "knowledge_gaps": eval_result.get("knowledge_gaps", []),
            "gemini_rating": eval_result.get("gemini_rating"),
            "gemini_explanation": eval_result.get("gemini_explanation"),
            "gemini_warning": eval_result.get("gemini_warning"),
            "is_last_question": is_last,
            "question_index": session["current_question_index"],
            "guardrail_warnings": guardrail_warnings,
        }

    def skip_question(self, session_id: str) -> dict:
        """Skip the current question — no LLM calls, no guardrails needed."""
        session = crud.get_session(session_id)
        if not session:
            raise ValueError(f"Session {session_id} not found")

        question = crud.get_question_by_index(session_id, session["current_question_index"])

        if question:
            crud.create_answer(
                question_id=question["id"],
                session_id=session_id,
                answer_text="[SKIPPED]",
                input_method="text",
                rating=0.0,
                rating_explanation="Question was skipped by the candidate.",
                knowledge_gaps=[],
            )

        next_index = session["current_question_index"] + 1
        is_last = next_index >= session["total_questions"]

        if not is_last:
            crud.update_session(session_id, current_question_index=next_index)

        return {"is_last_question": is_last, "skipped_index": session["current_question_index"]}

    def finalize_session(self, session_id: str) -> dict:
        """Finalize the interview with guardrail checks on guidance output."""
        # Compute scores and generate guidance
        final_result = self.finalizer.execute(session_id)

        guardrail_warnings = []

        # Guardrail: check guidance output
        if final_result.get("guidance"):
            result = self.guardrail.check_output_guidance(final_result["guidance"])
            guardrail_warnings.extend(result.warning_messages)

        # Update session in DB
        now = datetime.now(timezone.utc).isoformat()
        crud.update_session(
            session_id,
            status="completed",
            final_rating=final_result["final_rating"],
            pass_fail=final_result["pass_fail"],
            pass_fail_reason=final_result["guidance"].get("pass_fail_reason", ""),
            overall_guidance=final_result["guidance"],
            completed_at=now,
        )

        return final_result

    def validate_session(self, session_id: str, decision: str,
                         notes: str = "", override_rating: float = None) -> dict:
        """Human validation with guardrail check on notes."""
        session = crud.get_session(session_id)
        if not session:
            raise ValueError(f"Session {session_id} not found")

        # Guardrail: check validator notes
        if notes:
            result = self.guardrail.check_input(notes)
            if result.has_blocks:
                raise GuardrailBlockError(result)

        now = datetime.now(timezone.utc).isoformat()
        update_fields = {
            "validator_decision": decision,
            "validator_notes": notes,
            "validated_at": now,
            "status": "validated",
        }

        if decision == "overridden" and override_rating is not None:
            update_fields["final_rating"] = override_rating
            update_fields["pass_fail"] = determine_pass_fail(override_rating)

        crud.update_session(session_id, **update_fields)
        return crud.get_session(session_id)
```

**Step 4.3 — QuestionGenerationAgent: `src/agents/question_generation_agent.py`**

The most complex focused agent. Three key features: question bank cache check, fresh generation via OpenAI, and parallel Gemini validation using `ThreadPoolExecutor`.

```python
"""
QuestionGenerationAgent — generates interview questions with cache check + Gemini validation.

Single responsibility: given a session, produce a list of interview questions.
Handles question bank caching (check → generate → validate → store).
Does NOT write to the session's questions table (orchestrator does that).
"""

from concurrent.futures import ThreadPoolExecutor, as_completed

from agents.base import BaseAgent
from config import settings
from db import crud
from llm.openai_client import OpenAIClient
from llm.gemini_client import GeminiClient


class QuestionGenerationAgent(BaseAgent):
    """Generate interview questions from role/JD/resume/weightage."""

    def __init__(self):
        super().__init__()
        self.openai = OpenAIClient()
        self.gemini = GeminiClient()

    def execute(self, session: dict) -> dict:
        """
        Generate questions for the given session.

        Returns:
            {
                "questions": [{"text", "category", "difficulty", "ideal_answer",
                               "source", "gemini_validated_ideal", "validation_status",
                               "question_bank_id"}],
                "gemini_warnings": [{"message", "resolution"}]
            }
        """
        role = session["role"]
        level = session["experience_level"]
        org = session["organization"]
        jd = session["job_description"]
        resume = session.get("resume_text")
        resume_w = session.get("resume_weightage", 50)
        jd_w = session.get("jd_weightage", 50)
        max_q = session.get("max_questions") or settings.max_questions
        gemini_warnings = []

        # Step 1: Check question bank cache (skip if resume present —
        # resume-based questions are personalized)
        if not resume:
            cached = crud.get_cached_questions(role, level, settings.question_bank_ttl_days)
            if len(cached) >= max_q:
                self.logger.info(f"Cache hit: {max_q} questions for {role} ({level})")
                questions = []
                for q in cached[:max_q]:
                    questions.append({
                        "text": q["question_text"],
                        "category": q["category"],
                        "difficulty": q["difficulty"],
                        "ideal_answer": q["ideal_answer_openai"],
                        "source": "general",
                        "gemini_validated_ideal": q["ideal_answer_gemini_validated"],
                        "validation_status": q["validation_status"],
                        "question_bank_id": q["id"],
                    })
                return {"questions": questions, "gemini_warnings": []}

        # Step 2: Generate fresh via OpenAI
        self.logger.info(f"Generating fresh questions for {role} ({level}) "
                         f"[resume_w={resume_w}%, jd_w={jd_w}%]")
        raw_questions = self.openai.generate_questions(
            role=role,
            experience_level=level,
            organization=org,
            job_description=jd,
            resume_text=resume,
            resume_weightage=resume_w,
            jd_weightage=jd_w,
            max_questions=max_q,
        )

        # Step 3: Validate each ideal answer with Gemini in parallel + store in bank
        trimmed = raw_questions[:max_q]

        def _validate(q):
            return self.gemini.validate_ideal_answer(
                role=role,
                experience_level=level,
                organization=org,
                question_text=q["text"],
                category=q["category"],
                ideal_answer=q["ideal_answer"],
            )

        # Run Gemini validations concurrently (max 5 at a time)
        gemini_results = [None] * len(trimmed)
        with ThreadPoolExecutor(max_workers=5) as pool:
            future_to_idx = {pool.submit(_validate, q): i for i, q in enumerate(trimmed)}
            for future in as_completed(future_to_idx):
                gemini_results[future_to_idx[future]] = future.result()

        questions = []
        for q, gemini_result in zip(trimmed, gemini_results):
            gemini_validated = None
            validation_status = "pending"
            validation_error = None

            if gemini_result.success:
                gemini_validated = gemini_result.data.get("validated_answer")
                validation_status = "validated"
            else:
                validation_status = "failed"
                validation_error = gemini_result.error
                if not gemini_warnings:
                    gemini_warnings.append({
                        "message": f"Gemini validation unavailable: {gemini_result.error}",
                        "resolution": gemini_result.resolution_guidance,
                    })

            # Upsert into question bank
            bank_id = crud.upsert_question_bank(
                role=role,
                experience_level=level,
                question_text=q["text"],
                category=q["category"],
                difficulty=q["difficulty"],
                ideal_answer_openai=q["ideal_answer"],
                ideal_answer_gemini_validated=gemini_validated,
                validation_status=validation_status,
                validation_error=validation_error,
            )

            questions.append({
                "text": q["text"],
                "category": q["category"],
                "difficulty": q["difficulty"],
                "ideal_answer": q["ideal_answer"],
                "source": q.get("source", "general"),
                "gemini_validated_ideal": gemini_validated,
                "validation_status": validation_status,
                "question_bank_id": bank_id,
            })

        return {"questions": questions, "gemini_warnings": gemini_warnings}
```

**Key design detail:** `ThreadPoolExecutor(max_workers=5)` validates all 15 ideal answers in parallel instead of sequentially — reducing validation time from ~30s to ~6s. The `as_completed` loop preserves result ordering via the `future_to_idx` mapping.

**Step 4.4 — AnswerEvaluationAgent: `src/agents/answer_evaluation_agent.py`**

```python
"""
AnswerEvaluationAgent — evaluates a single candidate answer.

Single responsibility: given a question and answer, produce a rating,
explanation, knowledge gaps, and optional Gemini revalidation.
Does NOT store the answer or advance the question index (orchestrator does that).
"""

from agents.base import BaseAgent
from llm.openai_client import OpenAIClient
from llm.gemini_client import GeminiClient


class AnswerEvaluationAgent(BaseAgent):
    """Evaluate one candidate answer via OpenAI + Gemini."""

    def __init__(self):
        super().__init__()
        self.openai = OpenAIClient()
        self.gemini = GeminiClient()

    def execute(self, session: dict, question: dict, answer_text: str) -> dict:
        """
        Evaluate the answer against the question's ideal answer.

        Returns:
            {
                "rating": float,
                "explanation": str,
                "knowledge_gaps": [str],
                "gemini_rating": float | None,
                "gemini_explanation": str | None,
                "gemini_warning": dict | None,
            }
        """
        # Use Gemini-validated ideal answer if available
        ideal_answer = question.get("gemini_validated_ideal") or question["ideal_answer_guidance"]

        # Primary evaluation (OpenAI)
        evaluation = self.openai.evaluate_answer(
            question=question["question_text"],
            answer=answer_text,
            role=session["role"],
            experience_level=session["experience_level"],
            organization=session["organization"],
            category=question["category"],
            ideal_answer=ideal_answer,
        )

        # Secondary revalidation (Gemini)
        gemini_rating = None
        gemini_explanation = None
        gemini_warning = None

        gemini_result = self.gemini.revalidate_rating(
            role=session["role"],
            experience_level=session["experience_level"],
            question=question["question_text"],
            category=question["category"],
            answer=answer_text,
            openai_rating=evaluation["rating"],
            openai_explanation=evaluation["explanation"],
        )

        if gemini_result.success:
            gemini_rating = gemini_result.data.get("rating")
            gemini_explanation = gemini_result.data.get("explanation")
        else:
            gemini_warning = {
                "message": f"Gemini revalidation unavailable: {gemini_result.error}",
                "resolution": gemini_result.resolution_guidance,
            }

        return {
            "rating": evaluation["rating"],
            "explanation": evaluation["explanation"],
            "knowledge_gaps": evaluation.get("knowledge_gaps", []),
            "gemini_rating": gemini_rating,
            "gemini_explanation": gemini_explanation,
            "gemini_warning": gemini_warning,
        }
```

**Step 4.5 — GuidanceAgent: `src/agents/guidance_agent.py`**

The simplest agent — a thin wrapper that delegates entirely to the OpenAI client:

```python
"""
GuidanceAgent — generates post-interview guidance for the candidate.

Single responsibility: given a session's Q&A summary and average rating,
produce weak areas, recommendations, topics to study, and pass/fail reason.
"""

from agents.base import BaseAgent
from llm.openai_client import OpenAIClient


class GuidanceAgent(BaseAgent):
    """Generate comprehensive post-interview guidance."""

    def __init__(self):
        super().__init__()
        self.openai = OpenAIClient()

    def execute(self, session: dict, qa_summary: str, avg_rating: float) -> dict:
        """
        Generate overall guidance.

        Returns:
            {
                "weak_areas": [str],
                "recommendations": [str],
                "topics_to_study": [str],
                "pass_fail_reason": str,
            }
        """
        return self.openai.generate_overall_guidance(
            session=session,
            qa_summary=qa_summary,
            avg_rating=avg_rating,
        )
```

**Why is this an agent if it's so simple?** Because it maintains the consistent pattern (BaseAgent + execute) and keeps the orchestrator from knowing anything about LLM clients. If guidance generation ever needs Gemini cross-validation or multi-step reasoning, the change is contained here.

**Step 4.6 — SessionFinalizer: `src/agents/session_finalizer.py`**

Calculates the final score from all answered questions, builds a Q&A summary string, and triggers guidance generation:

```python
"""
SessionFinalizer — calculates final score, builds Q&A summary, triggers guidance.

Single responsibility: given a session_id, compute the final interview result
including rating, pass/fail, and overall guidance.
Does NOT update the session in DB (orchestrator does that).
"""

from agents.base import BaseAgent
from agents.guidance_agent import GuidanceAgent
from db import crud
from interview.scoring import calculate_final_rating, determine_pass_fail


class SessionFinalizer(BaseAgent):
    """Calculate final score and generate post-interview guidance."""

    def __init__(self):
        super().__init__()
        self.guidance_agent = GuidanceAgent()

    def execute(self, session_id: str) -> dict:
        """
        Finalize the interview session.

        Returns:
            {
                "final_rating": float,
                "pass_fail": str,
                "guidance": dict,
            }
        """
        session = crud.get_session(session_id)
        if not session:
            raise ValueError(f"Session {session_id} not found")

        answers = crud.list_answers(session_id)
        questions = crud.list_questions(session_id)

        # Calculate final rating from answered (non-skipped) questions
        ratings = [a["rating"] for a in answers if a["rating"] is not None]
        final_rating = calculate_final_rating(ratings)
        pass_fail = determine_pass_fail(final_rating)

        # Build Q&A summary for guidance generation
        qa_lines = []
        for q in questions:
            answer = crud.get_answer_for_question(q["id"])
            if answer and answer["answer_text"] != "[SKIPPED]":
                qa_lines.append(
                    f"Q{q['question_index']+1} [{q['category']}] ({q['difficulty']}): "
                    f"{q['question_text']}\n"
                    f"Answer: {answer['answer_text']}\n"
                    f"Rating: {answer['rating']}/10\n"
                    f"Feedback: {answer['rating_explanation']}\n"
                )
            elif answer:
                qa_lines.append(
                    f"Q{q['question_index']+1} [{q['category']}] ({q['difficulty']}): "
                    f"{q['question_text']}\n"
                    f"Answer: SKIPPED\n"
                )

        qa_summary = "\n".join(qa_lines)

        # Generate overall guidance
        guidance = self.guidance_agent.execute(
            session=session,
            qa_summary=qa_summary,
            avg_rating=final_rating,
        )

        return {
            "final_rating": final_rating,
            "pass_fail": pass_fail,
            "guidance": guidance,
        }
```

**Step 4.7 — ResumeParsingAgent: `src/agents/resume_parsing_agent.py`**

Extracts text from PDF, DOCX, and TXT files. Libraries are imported inside methods (lazy import) to avoid loading heavy dependencies if resumes aren't used:

```python
"""
ResumeParsingAgent — extracts text from PDF, DOCX, and TXT resume files.

Single responsibility: given raw file bytes and a filename, return extracted text.
"""

import io

from agents.base import BaseAgent


class ResumeParsingAgent(BaseAgent):
    """Extract text from resume files in various formats."""

    def execute(self, file_bytes: bytes, filename: str) -> str:
        """
        Parse a resume file and return extracted text.

        Supports: .pdf, .docx, .txt
        Raises ValueError for unsupported formats (.doc).
        """
        filename_lower = filename.lower()

        if filename_lower.endswith(".pdf"):
            return self._parse_pdf(file_bytes)
        elif filename_lower.endswith(".docx"):
            return self._parse_docx(file_bytes)
        elif filename_lower.endswith(".doc"):
            raise ValueError(
                "Legacy .doc format is not supported. "
                "Please save your resume as .docx (Word 2007+) and re-upload."
            )
        else:
            return self._parse_text(file_bytes)

    def _parse_pdf(self, file_bytes: bytes) -> str:
        """Extract text from a PDF file using PyPDF2."""
        from PyPDF2 import PdfReader

        reader = PdfReader(io.BytesIO(file_bytes))
        pages = [page.extract_text() or "" for page in reader.pages]
        text = "\n".join(pages).strip()

        if not text:
            self.logger.warning("PDF contained no extractable text (possibly scanned image)")

        return text

    def _parse_docx(self, file_bytes: bytes) -> str:
        """Extract text from a DOCX file using python-docx."""
        from docx import Document

        doc = Document(io.BytesIO(file_bytes))
        parts = []

        # Extract paragraphs
        for para in doc.paragraphs:
            text = para.text.strip()
            if text:
                parts.append(text)

        # Extract table content
        for table in doc.tables:
            for row in table.rows:
                row_text = " | ".join(cell.text.strip() for cell in row.cells if cell.text.strip())
                if row_text:
                    parts.append(row_text)

        text = "\n".join(parts)

        if not text:
            self.logger.warning("DOCX contained no extractable text")

        return text

    def _parse_text(self, file_bytes: bytes) -> str:
        """Decode plain text with UTF-8 fallback."""
        return file_bytes.decode("utf-8", errors="replace").strip()
```

**Step 4.8 — GuardrailAgent: `src/agents/guardrail_agent.py`**

Composes three checkers (moderation, bias, hallucination) and provides four check methods — one for each boundary type:

```python
"""
GuardrailAgent — checks text for toxicity, bias, hallucination, offensive content.

Composes three checkers:
1. OpenAI Moderation API (toxicity, hate, harassment, violence)
2. Bias Checker (gendered language, age, race, religion, disability)
3. Hallucination Checker (structural validation of LLM outputs)
"""

from agents.base import BaseAgent
from agents.guardrails.types import CheckType, GuardrailResult, Severity
from agents.guardrails.moderation import check_moderation
from agents.guardrails.bias_checker import check_bias
from agents.guardrails.hallucination_checker import (
    check_evaluation_output,
    check_guidance_output,
    check_questions_output,
)
from config import settings


class GuardrailAgent(BaseAgent):
    """Single responsibility: validate content for safety and correctness."""

    def execute(self, **kwargs):
        """Not used directly — use the specific check methods below."""
        raise NotImplementedError("Use check_input/check_output_* methods")

    def check_input(self, text: str) -> GuardrailResult:
        """Check user-provided text (JD, resume, answers, notes) for safety."""
        if not settings.guardrails_enabled or not text:
            return GuardrailResult(passed=True)

        all_violations = []

        # Moderation API check
        all_violations.extend(check_moderation(text, CheckType.INPUT))

        # Bias check on inputs (JD text may contain biased requirements)
        all_violations.extend(check_bias(text, CheckType.INPUT))

        return self._build_result(all_violations)

    def check_output_questions(self, questions: list[dict]) -> GuardrailResult:
        """Check generated questions for bias and hallucination."""
        if not settings.guardrails_enabled or not questions:
            return GuardrailResult(passed=True)

        all_violations = []

        # Structural hallucination checks
        all_violations.extend(check_questions_output(questions))

        # Bias check on each question text
        for q in questions:
            text = q.get("text") or q.get("question_text", "")
            all_violations.extend(check_bias(text, CheckType.OUTPUT_QUESTIONS))

        # Moderation check on combined question text
        combined = " ".join(
            q.get("text") or q.get("question_text", "") for q in questions
        )
        all_violations.extend(check_moderation(combined, CheckType.OUTPUT_QUESTIONS))

        return self._build_result(all_violations)

    def check_output_evaluation(self, evaluation: dict) -> GuardrailResult:
        """Check evaluation output for hallucination and offensive content."""
        if not settings.guardrails_enabled:
            return GuardrailResult(passed=True)

        all_violations = []

        # Hallucination checks
        all_violations.extend(check_evaluation_output(evaluation))

        # Moderation on explanation text
        explanation = evaluation.get("explanation", "")
        all_violations.extend(check_moderation(explanation, CheckType.OUTPUT_EVALUATION))

        return self._build_result(all_violations)

    def check_output_guidance(self, guidance: dict) -> GuardrailResult:
        """Check guidance output for hallucination and quality."""
        if not settings.guardrails_enabled:
            return GuardrailResult(passed=True)

        all_violations = []
        all_violations.extend(check_guidance_output(guidance))

        # Moderation on pass/fail reason
        reason = guidance.get("pass_fail_reason", "")
        all_violations.extend(check_moderation(reason, CheckType.OUTPUT_GUIDANCE))

        return self._build_result(all_violations)

    def _build_result(self, violations: list) -> GuardrailResult:
        """Build a GuardrailResult from a list of violations."""
        blocks = [v for v in violations if v.severity == Severity.BLOCK]
        warns = [v for v in violations if v.severity == Severity.WARN]

        if blocks:
            self.logger.warning(f"Guardrail BLOCKED: {[v.detail for v in blocks]}")

        return GuardrailResult(
            passed=len(blocks) == 0,
            violations=blocks,
            warnings=warns,
        )
```

---

### Phase 5: Guardrails (Safety Layer)

**What we're doing:** Building the safety sub-modules that the GuardrailAgent composes. These are plain functions (not agents) because they have no state and no LLM calls — just validation logic.

**Step 5.1 — Types: `src/agents/guardrails/types.py`**

```python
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
```

**Step 5.2 — Bias checker: `src/agents/guardrails/bias_checker.py`**

Regex-based pattern matching for discriminatory language. Zero latency cost (no LLM call). All bias violations are `Severity.WARN` — they don't block the operation, but the user sees a warning.

```python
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
```

**Step 5.3 — Hallucination checker: `src/agents/guardrails/hallucination_checker.py`**

Structural validation of LLM outputs — ensures the LLM didn't produce nonsensical data. Three separate functions for three output types:

```python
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
```

**Step 5.4 — Moderation: `src/agents/guardrails/moderation.py`**

Wraps OpenAI's free Moderation API. The `category_map` maps each flagged category to a violation category and severity:

```python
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
```

**Key detail:** The moderation endpoint is **free** — it doesn't count against your OpenAI usage. The `text[:10000]` truncation handles the API's input limit. If the API call fails (network issue, invalid key), it returns an empty list (best-effort — the interview continues).

---

### Phase 6: API Layer (FastAPI)

**What we're doing:** Building the REST API that the dashboard and external clients consume.

**Step 6.1 — FastAPI application: `src/api/app.py`**

```python
"""
FastAPI application for the Virtual Interviewer.

This is the main entry point for the API server.
It initializes the database on startup and mounts all route handlers.
"""

from contextlib import asynccontextmanager

from fastapi import FastAPI

from api.routes import router
from db.database import init_db


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize resources on startup, clean up on shutdown."""
    init_db()
    print("Database initialized.")
    yield
    print("Shutting down.")


app = FastAPI(
    title="Virtual Interviewer API",
    description=(
        "AI-powered interview simulator that generates role-specific questions, "
        "evaluates candidate answers in real-time using OpenAI and Gemini, "
        "and provides detailed guidance for improvement."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

app.include_router(router)
```

**Step 6.2 — Route handlers: `src/api/routes.py`**

13 endpoints organized by concern. All orchestrator calls are wrapped to catch `GuardrailBlockError` and return HTTP 422:

```python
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
```

**Step 6.3 — Pydantic schemas: `src/api/schemas.py`**

Request and response models using Pydantic v2. FastAPI uses these for automatic request validation (wrong types → 422 error), response serialization, and auto-generated API docs at `/docs` (Swagger UI):

```python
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
```

---

### Phase 7: Dashboard (Streamlit)

**What we're doing:** Building the three-phase interview UI (752 lines).

**Step 7.0 — Scoring logic: `src/interview/scoring.py`**

Before the dashboard, we need the scoring module that the SessionFinalizer uses:

```python
"""
Scoring and pass/fail logic for interviews.
"""

from config import settings


def calculate_final_rating(ratings: list[float]) -> float:
    """Calculate the average rating from all answered questions."""
    if not ratings:
        return 0.0
    return round(sum(ratings) / len(ratings), 1)


def determine_pass_fail(final_rating: float) -> str:
    """Determine PASS or FAIL based on the threshold."""
    return "PASS" if final_rating >= settings.pass_threshold else "FAIL"
```

**Why is this NOT an agent?** It's pure math with no LLM calls, no I/O, and no side effects. Making it an agent would add indirection with zero benefit. The orchestrator and SessionFinalizer import it directly.

**Step 7.1 — Dashboard: `src/dashboard/app.py`**

The full Streamlit dashboard with three phases, speech input, sidebar, and human validation:

```python
"""
Streamlit dashboard for the Virtual Interviewer.

Three-phase UI:
1. Setup — configure interview (role, Job Description, org, level)
2. Interview — answer questions one by one with real-time feedback
3. Results — final rating, pass/fail, guidance, human validation

Run locally:  streamlit run src/dashboard/app.py
"""

import os
import json

import requests
import streamlit as st

API_URL = os.environ.get("API_URL", "http://localhost:8000")


# ---------------------------------------------------------------------------
# Page config
# ---------------------------------------------------------------------------

st.set_page_config(
    page_title="Virtual Interviewer",
    page_icon="",
    layout="wide",
)


# ---------------------------------------------------------------------------
# Session state defaults
# ---------------------------------------------------------------------------

if "phase" not in st.session_state:
    st.session_state.phase = "setup"
if "session_id" not in st.session_state:
    st.session_state.session_id = None
if "last_evaluation" not in st.session_state:
    st.session_state.last_evaluation = None
if "gemini_warnings" not in st.session_state:
    st.session_state.gemini_warnings = []
if "guardrail_warnings" not in st.session_state:
    st.session_state.guardrail_warnings = []
if "view_session_id" not in st.session_state:
    st.session_state.view_session_id = None


# ---------------------------------------------------------------------------
# Helper
# ---------------------------------------------------------------------------

def api_call(method, path, **kwargs):
    """Make an API call and return JSON or raise."""
    try:
        resp = getattr(requests, method)(f"{API_URL}{path}", timeout=120, **kwargs)
        if resp.status_code == 422:
            data = resp.json()
            st.error(f"Content blocked by guardrails: {data.get('detail', 'Unknown violation')}")
            if data.get("violations"):
                for v in data["violations"]:
                    st.warning(f"Violation: {v}")
            return None
        if resp.status_code >= 400:
            st.error(f"API error {resp.status_code}: {resp.text}")
            return None
        return resp.json()
    except requests.exceptions.ConnectionError:
        st.error("Cannot connect to API. Is the server running? (`make serve`)")
        return None


def reset_interview():
    """Reset to setup phase."""
    st.session_state.phase = "setup"
    st.session_state.session_id = None
    st.session_state.last_evaluation = None
    st.session_state.gemini_warnings = []
    st.session_state.guardrail_warnings = []


# ---------------------------------------------------------------------------
# Speech input component (Web Speech API)
# ---------------------------------------------------------------------------

SPEECH_JS = """
<div id="speech-container">
    <button id="speech-btn" onclick="toggleSpeech()"
            style="background:#4CAF50;color:white;border:none;padding:12px 24px;
                   font-size:16px;border-radius:8px;cursor:pointer;margin:8px 0;">
        Start Recording
    </button>
    <p id="speech-status" style="color:#666;font-size:14px;margin:4px 0;"></p>
</div>
<script>
let recognition = null;
let isRecording = false;
let finalTranscript = '';

function toggleSpeech() {
    if (!('webkitSpeechRecognition' in window) && !('SpeechRecognition' in window)) {
        document.getElementById('speech-status').textContent =
            'Speech recognition not supported. Please use Chrome or Edge.';
        return;
    }

    if (isRecording) {
        recognition.stop();
        return;
    }

    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    recognition = new SpeechRecognition();
    recognition.continuous = true;
    recognition.interimResults = true;

    finalTranscript = '';

    recognition.onstart = function() {
        isRecording = true;
        document.getElementById('speech-btn').textContent = 'Stop Recording';
        document.getElementById('speech-btn').style.background = '#f44336';
        document.getElementById('speech-status').textContent = 'Listening...';
    };

    recognition.onresult = function(event) {
        let interimTranscript = '';
        for (let i = event.resultIndex; i < event.results.length; i++) {
            if (event.results[i].isFinal) {
                finalTranscript += event.results[i][0].transcript + ' ';
            } else {
                interimTranscript += event.results[i][0].transcript;
            }
        }
        document.getElementById('speech-status').textContent =
            finalTranscript + interimTranscript;
    };

    recognition.onend = function() {
        isRecording = false;
        document.getElementById('speech-btn').textContent = 'Start Recording';
        document.getElementById('speech-btn').style.background = '#4CAF50';
        if (finalTranscript.trim()) {
            // Send transcript back to Streamlit
            window.parent.postMessage({
                type: 'streamlit:setComponentValue',
                value: finalTranscript.trim()
            }, '*');
            document.getElementById('speech-status').textContent =
                'Transcript ready: ' + finalTranscript.trim().substring(0, 100) + '...';
        } else {
            document.getElementById('speech-status').textContent = 'No speech detected.';
        }
    };

    recognition.onerror = function(event) {
        document.getElementById('speech-status').textContent = 'Error: ' + event.error;
        isRecording = false;
        document.getElementById('speech-btn').textContent = 'Start Recording';
        document.getElementById('speech-btn').style.background = '#4CAF50';
    };

    recognition.start();
}
</script>
"""


# ---------------------------------------------------------------------------
# Sidebar: Past Sessions & Stats
# ---------------------------------------------------------------------------

with st.sidebar:
    st.header("Past Interviews")

    stats = api_call("get", "/stats")
    if stats:
        col1, col2 = st.columns(2)
        col1.metric("Total", stats["total_sessions"])
        col2.metric("Pass Rate", f"{stats['pass_rate']}%")
        col3, col4 = st.columns(2)
        col3.metric("Avg Rating", f"{stats['avg_rating']}/10")
        col4.metric("Q Bank", stats["question_bank_size"])

    st.divider()

    sessions_data = api_call("get", "/sessions")
    if sessions_data and sessions_data["count"] > 0:
        for s in sessions_data["sessions"][:20]:
            status_label = {
                "setup": "Setting up",
                "in_progress": "In Progress",
                "completed": "Completed",
                "validated": "Validated",
            }.get(s["status"], s["status"])

            rating_str = f" | {s['final_rating']}/10" if s.get("final_rating") is not None else ""
            pass_str = f" | {s['pass_fail']}" if s.get("pass_fail") else ""

            label = f"{s['role']} @ {s['organization']} ({s['experience_level']})"
            detail = f"{status_label}{rating_str}{pass_str}"

            if st.button(f"{label}\n{detail}", key=f"sidebar_{s['id']}", use_container_width=True):
                st.session_state.view_session_id = s["id"]
                if s["status"] == "in_progress":
                    st.session_state.session_id = s["id"]
                    st.session_state.phase = "interview"
                elif s["status"] in ("completed", "validated"):
                    st.session_state.session_id = s["id"]
                    st.session_state.phase = "results"
                st.rerun()
    else:
        st.caption("No interviews yet. Start one!")

    st.divider()
    if st.button("New Interview", type="primary", use_container_width=True):
        reset_interview()
        st.rerun()

    st.caption(f"API: {API_URL}")


# ---------------------------------------------------------------------------
# Main content
# ---------------------------------------------------------------------------

st.title("Virtual Interviewer")

# Show Gemini warnings if any
for warning in st.session_state.gemini_warnings:
    st.warning(
        f"**Gemini Validation Issue:** {warning['message']}\n\n"
        f"**To resolve:** {warning['resolution']}"
    )

# Show guardrail warnings if any
for warning in st.session_state.guardrail_warnings:
    st.warning(f"**Guardrail Warning:** {warning}")


# ===========================================================================
# PHASE 1: Setup
# ===========================================================================

if st.session_state.phase == "setup":
    st.subheader("Interview Setup")

    col_form, col_info = st.columns([2, 1])

    with col_form:
        with st.form("setup_form"):
            role = st.text_input(
                "Role",
                placeholder="e.g., Senior Backend Engineer, VP of Product, Data Scientist",
            )
            org = st.text_input(
                "Organization",
                placeholder="e.g., Google, Stripe, your company name",
            )
            # Experience levels loaded from central config
            from config import EXPERIENCE_LEVELS
            level_options = [
                f"{name} ({info['years']} yrs) — {info['description']}"
                for name, info in EXPERIENCE_LEVELS.items()
            ]
            level_names = list(EXPERIENCE_LEVELS.keys())
            level_selection = st.selectbox(
                "Experience Level",
                level_options,
                index=level_names.index("Senior"),
            )
            # Extract the level key from the formatted string
            level = level_selection.split(" (")[0]

            st.divider()
            st.markdown("**Job Description (optional)**")
            jd = st.text_area(
                "Paste job description",
                placeholder="Paste the job description here for more targeted questions...",
                height=120,
                label_visibility="collapsed",
            )

            st.divider()
            st.markdown("**Candidate Resume (optional)**")
            resume_file = st.file_uploader(
                "Upload resume",
                type=["pdf", "docx", "txt"],
                help="Upload a PDF, DOCX, or text file. The text will be extracted and used to generate personalized questions.",
                label_visibility="collapsed",
            )

            st.divider()
            st.markdown("**Number of Questions**")
            num_questions = st.number_input(
                "Total questions to generate",
                min_value=1,
                max_value=30,
                value=15,
                step=1,
                help="How many interview questions to generate (1-30)",
            )

            st.divider()
            st.markdown("**Question Distribution Weightage**")
            other_label = "Job Description (JD)" if jd else "Role Description"
            st.caption(f"Adjust how questions are split between resume and {other_label}. "
                       f"Only applies when a resume is provided.")

            resume_w = st.slider(
                "Resume Weightage (%)",
                min_value=0,
                max_value=100,
                value=0,
                step=5,
                help="Percentage of questions derived from the candidate's resume",
            )
            jd_w = 100 - resume_w
            st.markdown(f"**{other_label} Weightage:** {jd_w}%")

            # Contextual alerts
            if not jd and resume_file is None:
                st.info("No Job Description (JD) or resume attached — interview questions will be based on the role description only.")
            elif resume_file is not None and not jd:
                st.info(f"No JD provided — questions will be split between resume ({resume_w}%) and role description ({jd_w}%).")

            submitted = st.form_submit_button("Start Interview", type="primary")

        if submitted:
            if not role or not org:
                st.error("Please fill in at least the Role and Organization.")
            elif resume_file is not None and resume_w == 0:
                st.error("Resume is uploaded — please set a resume weightage greater than 0%.")
            else:
                # Resume text will be uploaded via API after session creation
                resume_text = None

                # Create session
                payload = {
                    "role": role,
                    "job_description": jd if jd else None,
                    "organization": org,
                    "experience_level": level,
                    "resume_text": resume_text,
                    "resume_weightage": resume_w,
                    "jd_weightage": jd_w,
                    "max_questions": num_questions,
                }

                session = api_call("post", "/sessions", json=payload)

                if session:
                    st.session_state.session_id = session["id"]

                    # Upload resume file via the API for parsing (PDF, DOCX, TXT)
                    if resume_file is not None:
                        with st.spinner("Extracting resume text..."):
                            resume_file.seek(0)
                            try:
                                mime = "application/octet-stream"
                                if resume_file.name.lower().endswith(".pdf"):
                                    mime = "application/pdf"
                                elif resume_file.name.lower().endswith(".docx"):
                                    mime = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
                                resp = requests.post(
                                    f"{API_URL}/sessions/{session['id']}/upload-resume",
                                    files={"file": (resume_file.name, resume_file.read(), mime)},
                                    timeout=30,
                                )
                                if resp.status_code == 422:
                                    data = resp.json()
                                    st.error(f"Resume blocked: {data.get('detail', 'Content violation')}")
                                    st.stop()
                                elif resp.status_code != 200:
                                    st.warning(f"Resume upload issue: {resp.text}. Proceeding without resume.")
                                else:
                                    upload_data = resp.json()
                                    if upload_data.get("guardrail_warnings"):
                                        st.session_state.guardrail_warnings.extend(upload_data["guardrail_warnings"])
                            except Exception as e:
                                st.warning(f"Resume upload failed: {e}. Proceeding without resume.")

                    # Generate questions
                    with st.spinner("Generating interview questions..."):
                        result = api_call("post", f"/sessions/{session['id']}/generate")

                    if result:
                        if result.get("gemini_warnings"):
                            st.session_state.gemini_warnings = result["gemini_warnings"]
                        if result.get("guardrail_warnings"):
                            st.session_state.guardrail_warnings.extend(result["guardrail_warnings"])
                        st.session_state.phase = "interview"
                        st.rerun()

    with col_info:
        st.info(
            "**How it works:**\n\n"
            "1. Fill in the interview details\n"
            "2. Optionally upload resume and/or Job Description (JD)\n"
            "3. Set weightage to control question distribution\n"
            "4. AI generates role-specific questions (you choose how many)\n"
            "5. Answer each question (type or speak)\n"
            "6. Get real-time ratings and feedback\n"
            "7. Review comprehensive guidance at the end\n"
            "8. Human interviewer validates the result"
        )

        st.divider()
        st.markdown("**Weightage Examples** (for 15 questions)**:**")
        st.markdown(
            "- **Resume 30% / JD 70%**: ~5 from resume, ~10 from JD\n"
            "- **Resume 50% / JD 50%**: Equal split between resume and JD\n"
            "- **Resume 40% / Role 60%** (no JD): ~6 from resume, ~9 from role description\n"
            "- **No resume, no JD**: All questions based on role description\n\n"
            "All questions are calibrated to the candidate's experience level."
        )


# ===========================================================================
# PHASE 2: Active Interview
# ===========================================================================

elif st.session_state.phase == "interview":
    session = api_call("get", f"/sessions/{st.session_state.session_id}")
    if not session:
        st.error("Session not found.")
        st.stop()

    question_data = api_call("get", f"/sessions/{st.session_state.session_id}/current-question")

    # Check if all questions answered
    if not question_data or session["current_question_index"] >= session["total_questions"]:
        with st.spinner("Finalizing interview..."):
            result = api_call("post", f"/sessions/{st.session_state.session_id}/end")
        if result:
            st.session_state.phase = "results"
            st.rerun()
        st.stop()

    # Header with progress
    st.subheader(f"{session['role']} @ {session['organization']} ({session['experience_level']})")
    progress = session["current_question_index"] / session["total_questions"]
    st.progress(progress, text=f"Question {session['current_question_index'] + 1} of {session['total_questions']}")

    col_interview, col_guidance = st.columns([3, 2])

    with col_interview:
        st.markdown(f"### Question {session['current_question_index'] + 1}")
        source_label = {"resume": "Resume-based", "jd": "JD-based", "general": "General"}.get(
            question_data.get("source", "general"), "General")
        st.markdown(f"**Category:** {question_data.get('category', 'General')} | "
                    f"**Difficulty:** {question_data.get('difficulty', 'Medium')} | "
                    f"**Source:** {source_label}")
        st.markdown(f"> {question_data['question_text']}")

        st.divider()

        # Answer input
        tab_text, tab_speech = st.tabs(["Type Answer", "Speak Answer"])

        with tab_text:
            answer = st.text_area(
                "Your answer:",
                height=200,
                key=f"answer_{session['current_question_index']}",
                placeholder="Type your answer here...",
            )

            # Show buttons based on whether we're viewing feedback or awaiting answer
            if st.session_state.last_evaluation:
                # Already submitted — show feedback and Next/End buttons
                ev = st.session_state.last_evaluation
                st.divider()
                st.markdown("#### Answer Feedback")
                col_r1, col_r2 = st.columns(2)
                col_r1.metric("OpenAI Rating", f"{ev['rating']}/10")
                if ev.get("gemini_rating") is not None:
                    col_r2.metric("Gemini Rating", f"{ev['gemini_rating']}/10")
                st.markdown(f"**Feedback:** {ev['explanation']}")
                if ev.get("knowledge_gaps"):
                    st.markdown("**Knowledge Gaps:** " + ", ".join(ev["knowledge_gaps"]))

                col_next, col_end = st.columns([2, 1])
                with col_next:
                    if ev.get("is_last_question"):
                        if st.button("View Results", type="primary", use_container_width=True):
                            with st.spinner("Finalizing interview..."):
                                api_call("post", f"/sessions/{st.session_state.session_id}/end")
                            st.session_state.last_evaluation = None
                            st.session_state.phase = "results"
                            st.rerun()
                    else:
                        if st.button("Next Question", type="primary", use_container_width=True):
                            st.session_state.last_evaluation = None
                            st.rerun()
                with col_end:
                    if not ev.get("is_last_question"):
                        if st.button("End Interview", type="secondary", use_container_width=True):
                            with st.spinner("Finalizing..."):
                                api_call("post", f"/sessions/{st.session_state.session_id}/end")
                            st.session_state.last_evaluation = None
                            st.session_state.phase = "results"
                            st.rerun()
            else:
                # Awaiting answer — show Submit, Skip, End buttons
                col_submit, col_skip, col_end = st.columns([2, 1, 1])

                with col_submit:
                    if st.button("Submit Answer", type="primary", disabled=not answer):
                        with st.spinner("Evaluating your answer..."):
                            result = api_call("post",
                                              f"/sessions/{st.session_state.session_id}/answer",
                                              json={"answer_text": answer, "input_method": "text"})
                        if result:
                            st.session_state.last_evaluation = result
                            if result.get("gemini_warning"):
                                st.session_state.gemini_warnings = [result["gemini_warning"]]
                            if result.get("guardrail_warnings"):
                                st.session_state.guardrail_warnings = result["guardrail_warnings"]
                            st.rerun()

                with col_skip:
                    if st.button("Skip", help="Mark as unanswered and move to next question"):
                        result = api_call("post", f"/sessions/{st.session_state.session_id}/skip")
                        if result:
                            st.session_state.last_evaluation = None
                            if result["is_last_question"]:
                                with st.spinner("Finalizing interview..."):
                                    api_call("post", f"/sessions/{st.session_state.session_id}/end")
                                st.session_state.phase = "results"
                            st.rerun()

                with col_end:
                    if st.button("End Interview", type="secondary"):
                        with st.spinner("Finalizing..."):
                            api_call("post", f"/sessions/{st.session_state.session_id}/end")
                        st.session_state.last_evaluation = None
                        st.session_state.phase = "results"
                        st.rerun()

        with tab_speech:
            st.components.v1.html(SPEECH_JS, height=120)
            st.caption(
                "Click 'Start Recording' to use your microphone. "
                "Works best in Chrome or Edge. After recording, copy the "
                "transcript to the text tab and submit."
            )

    with col_guidance:
        st.markdown("### Interviewer Guidance")

        # Ideal answer — collapsed by default, only revealed on click
        with st.expander("Ideal Answer (click to reveal)", expanded=False):
            ideal = question_data.get("gemini_validated_ideal") or question_data.get("ideal_answer_guidance", "")
            validation_status = question_data.get("ideal_answer_validation_status", "pending")
            if validation_status == "failed":
                st.caption("(Gemini validation failed — showing OpenAI answer only)")
            elif validation_status == "validated":
                st.caption("(Gemini validated)")
            st.write(ideal)

        # Accumulated knowledge gaps from all answers so far
        guidance_data = api_call("get", f"/sessions/{st.session_state.session_id}/guidance")
        if guidance_data:
            all_gaps = []
            ratings_so_far = []
            for ans in guidance_data.get("answers", []):
                if ans.get("knowledge_gaps"):
                    gaps = ans["knowledge_gaps"]
                    if isinstance(gaps, str):
                        gaps = json.loads(gaps)
                    all_gaps.extend(gaps)
                if ans.get("rating") is not None:
                    ratings_so_far.append(ans["rating"])

            if all_gaps:
                with st.expander("Knowledge Gaps Identified", expanded=False):
                    for gap in set(all_gaps):
                        st.markdown(f"- {gap}")

            if ratings_so_far:
                with st.expander("Ratings So Far", expanded=False):
                    for i, r in enumerate(ratings_so_far):
                        bar_color = "green" if r >= 7 else "orange" if r >= 5 else "red"
                        st.markdown(f"Q{i+1}: **{r}/10**")


# ===========================================================================
# PHASE 3: Results & Validation
# ===========================================================================

elif st.session_state.phase == "results":
    session = api_call("get", f"/sessions/{st.session_state.session_id}")
    if not session:
        st.error("Session not found.")
        st.stop()

    guidance_data = api_call("get", f"/sessions/{st.session_state.session_id}/guidance")

    st.subheader(f"{session['role']} @ {session['organization']} ({session['experience_level']})")

    col_results, col_validation = st.columns([3, 2])

    with col_results:
        st.markdown("### Interview Results")

        # Final metrics
        col_m1, col_m2, col_m3 = st.columns(3)
        col_m1.metric("Final Rating", f"{session.get('final_rating', 0)}/10")

        pass_fail = session.get("pass_fail", "N/A")
        col_m2.metric("Result", pass_fail)

        answered = len(guidance_data.get("answers", [])) if guidance_data else 0
        col_m3.metric("Questions Answered", f"{answered}/{session['total_questions']}")

        if session.get("pass_fail_reason"):
            st.markdown(f"**Reason:** {session['pass_fail_reason']}")

        # Overall guidance
        overall = session.get("overall_guidance")
        if overall:
            st.divider()
            st.markdown("### Areas for Improvement")

            if overall.get("weak_areas"):
                st.markdown("**Weak Areas:**")
                for area in overall["weak_areas"]:
                    st.markdown(f"- {area}")

            if overall.get("recommendations"):
                st.markdown("**Recommendations:**")
                for rec in overall["recommendations"]:
                    st.markdown(f"- {rec}")

            if overall.get("topics_to_study"):
                st.markdown("**Topics to Study:**")
                for topic in overall["topics_to_study"]:
                    st.markdown(f"- {topic}")

        # Detailed Q&A breakdown
        st.divider()
        st.markdown("### Question-by-Question Breakdown")

        if guidance_data:
            questions = guidance_data.get("questions", [])
            answers = guidance_data.get("answers", [])

            # Build answer lookup by question_id
            answer_map = {}
            for a in answers:
                answer_map[a["question_id"]] = a

            for q in questions:
                ans = answer_map.get(q["id"])
                rating_str = f"{ans['rating']}/10" if ans and ans.get("rating") is not None else "N/A"
                skipped = ans and ans.get("answer_text") == "[SKIPPED]"

                source_tag = {"resume": "Resume", "jd": "JD", "general": ""}.get(
                    q.get("source", ""), "")
                source_str = f" [{source_tag}]" if source_tag else ""
                label = (f"Q{q['question_index']+1} [{q.get('category', '')}] "
                         f"({q.get('difficulty', '')}){source_str} — {rating_str}"
                         f"{' [SKIPPED]' if skipped else ''}")

                with st.expander(label):
                    st.markdown(f"**Question:** {q['question_text']}")

                    if ans and not skipped:
                        st.markdown(f"**Candidate's Answer:** {ans['answer_text']}")
                        st.markdown(f"**OpenAI Rating:** {ans.get('rating', 'N/A')}/10")
                        st.markdown(f"**Feedback:** {ans.get('rating_explanation', '')}")

                        if ans.get("gemini_rating") is not None:
                            st.markdown(f"**Gemini Rating:** {ans['gemini_rating']}/10")
                            st.markdown(f"**Gemini Feedback:** {ans.get('gemini_explanation', '')}")

                        gaps = ans.get("knowledge_gaps")
                        if gaps:
                            if isinstance(gaps, str):
                                gaps = json.loads(gaps)
                            if gaps:
                                st.markdown("**Knowledge Gaps:** " + ", ".join(gaps))

                    st.divider()
                    ideal = q.get("gemini_validated_ideal") or q.get("ideal_answer_guidance", "")
                    validation_status = q.get("ideal_answer_validation_status", "pending")
                    status_label = ""
                    if validation_status == "validated":
                        status_label = " (Gemini validated)"
                    elif validation_status == "failed":
                        status_label = " (Gemini validation failed)"
                    st.markdown(f"**Ideal Answer{status_label}:** {ideal}")

    with col_validation:
        st.markdown("### Human Validation")

        if session.get("validator_decision"):
            st.success(
                f"**Decision:** {session['validator_decision'].upper()}\n\n"
                f"**Notes:** {session.get('validator_notes', 'None')}\n\n"
                f"**Validated at:** {session.get('validated_at', 'N/A')}"
            )
            if session["validator_decision"] == "overridden":
                st.info(f"**Overridden Rating:** {session['final_rating']}/10")
        else:
            st.info("The interview is complete. Please review the results and validate.")

            with st.form("validation_form"):
                decision = st.radio(
                    "Decision",
                    ["Approve", "Override"],
                    help="Approve the AI's assessment or override with your own rating",
                )

                override_rating = None
                if decision == "Override":
                    override_rating = st.slider(
                        "Override Rating",
                        min_value=0.0,
                        max_value=10.0,
                        value=float(session.get("final_rating", 5.0)),
                        step=0.5,
                    )

                notes = st.text_area(
                    "Validation Notes",
                    placeholder="Add any notes about your assessment...",
                    height=100,
                )

                validate_btn = st.form_submit_button("Submit Validation", type="primary")

            if validate_btn:
                decision_val = "approved" if decision == "Approve" else "overridden"
                payload = {"decision": decision_val, "notes": notes}
                if override_rating is not None and decision_val == "overridden":
                    payload["override_rating"] = override_rating

                result = api_call("post",
                                  f"/sessions/{st.session_state.session_id}/validate",
                                  json=payload)
                if result:
                    st.success("Validation submitted!")
                    st.rerun()

        st.divider()
        if st.button("Start New Interview", use_container_width=True):
            reset_interview()
            st.rerun()
```

---

### Phase 8: Docker Compose Deployment

**What we're doing:** Containerizing the API and dashboard for one-command deployment.

**`docker-compose.yml`:**

```yaml
services:
  # --- FastAPI Backend ---
  api:
    build:
      context: .
      dockerfile: docker/Dockerfile.api
    ports:
      - "8000:8000"
    env_file: .env
    environment:
      DATABASE_PATH: data/interviews.db
    volumes:
      - ./data:/app/data          # Persist SQLite database on host
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8000/health"]
      interval: 15s
      timeout: 10s
      retries: 5
      start_period: 15s
    restart: unless-stopped

  # --- Streamlit Dashboard ---
  streamlit:
    build:
      context: .
      dockerfile: docker/Dockerfile.streamlit
    ports:
      - "8501:8501"
    environment:
      API_URL: http://api:8000     # Docker service name resolution
    depends_on:
      api:
        condition: service_healthy  # Wait for API before starting
    restart: unless-stopped
```

**Key concepts:**
- `volumes: ./data:/app/data` — mounts the host's `data/` directory into the container. Your SQLite database persists across container restarts.
- `API_URL: http://api:8000` — inside Docker, containers reference each other by service name, not `localhost`
- `depends_on: {api: {condition: service_healthy}}` — Streamlit waits for the API's health check to pass before starting

**`docker/Dockerfile.api`:**

```dockerfile
FROM python:3.11-slim
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends curl && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY src/ ./src/
RUN mkdir -p data
ENV PYTHONPATH=/app/src
EXPOSE 8000
CMD ["uvicorn", "api.app:app", "--host", "0.0.0.0", "--port", "8000"]
```

**`docker/Dockerfile.streamlit`:**

```dockerfile
FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY src/ ./src/
ENV PYTHONPATH=/app/src
EXPOSE 8501
CMD ["streamlit", "run", "src/dashboard/app.py", "--server.address", "0.0.0.0", "--server.port", "8501", "--server.headless", "true"]
```

`--server.headless=true` prevents Streamlit from trying to open a browser inside the container.

---

## 6. Testing the System

**Tests are in `tests/` and require no LLM API keys** (except for integration tests that hit external APIs).

### Test Structure

| Test File | What it tests | LLM keys needed? |
|-----------|--------------|-------------------|
| `test_agents.py` | BaseAgent, ResumeParsingAgent, GuardrailAgent, Orchestrator | No (moderation API is best-effort) |
| `test_guardrails.py` | GuardrailResult, BiasChecker, HallucinationChecker | No |
| `test_api.py` | FastAPI endpoints (sessions, health, stats, flow guards) | No |
| `test_crud.py` | Database CRUD operations | No |

### Running Tests

```bash
PYTHONPATH=src pytest tests/ -v
```

### Test Code

**`tests/test_agents.py`** — Tests for agent classes (unit-level, no LLM calls):

```python
"""Tests for agent classes (unit-level, no LLM calls)."""

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import pytest

from agents.base import BaseAgent
from agents.guardrail_agent import GuardrailAgent
from agents.guardrails.types import GuardrailResult
from agents.resume_parsing_agent import ResumeParsingAgent
from agents.orchestrator import SessionOrchestrator, GuardrailBlockError


# ---------------------------------------------------------------------------
# BaseAgent
# ---------------------------------------------------------------------------

class TestBaseAgent:
    def test_cannot_instantiate_directly(self):
        with pytest.raises(TypeError):
            BaseAgent()


# ---------------------------------------------------------------------------
# ResumeParsingAgent
# ---------------------------------------------------------------------------

class TestResumeParsingAgent:
    def setup_method(self):
        self.parser = ResumeParsingAgent()

    def test_parse_txt(self):
        text = self.parser.execute(file_bytes=b"Python developer", filename="resume.txt")
        assert text == "Python developer"

    def test_parse_txt_utf8_errors(self):
        # Binary data should be handled gracefully
        text = self.parser.execute(file_bytes=b"\xff\xfeHello", filename="resume.txt")
        assert "Hello" in text

    def test_parse_unknown_extension(self):
        text = self.parser.execute(file_bytes=b"Some content", filename="resume.md")
        assert text == "Some content"

    def test_doc_format_rejected(self):
        with pytest.raises(ValueError, match="Legacy .doc format"):
            self.parser.execute(file_bytes=b"binary", filename="resume.doc")

    def test_empty_filename_treated_as_text(self):
        text = self.parser.execute(file_bytes=b"content", filename="")
        assert text == "content"


# ---------------------------------------------------------------------------
# GuardrailAgent
# ---------------------------------------------------------------------------

class TestGuardrailAgent:
    def setup_method(self):
        self.agent = GuardrailAgent()

    def test_check_input_empty(self):
        result = self.agent.check_input("")
        assert result.passed

    def test_check_input_clean_text(self):
        result = self.agent.check_input("Looking for a software engineer with Python experience.")
        assert result.passed

    def test_check_input_biased(self):
        result = self.agent.check_input("He should be young and energetic.")
        # Should have warnings (bias is WARN severity, not BLOCK)
        assert result.passed  # bias doesn't block
        assert len(result.warnings) > 0

    def test_check_output_questions_valid(self):
        questions = [
            {"text": "Explain REST APIs", "ideal_answer": "REST uses HTTP methods for CRUD operations on resources."},
        ]
        result = self.agent.check_output_questions(questions)
        assert result.passed

    def test_check_output_evaluation_valid(self):
        evaluation = {
            "rating": 7.0,
            "explanation": "The candidate provided a solid answer with good examples.",
            "knowledge_gaps": ["caching strategies"],
        }
        result = self.agent.check_output_evaluation(evaluation)
        assert result.passed

    def test_check_output_evaluation_bad_rating(self):
        evaluation = {
            "rating": 15.0,
            "explanation": "Good answer.",
            "knowledge_gaps": [],
        }
        result = self.agent.check_output_evaluation(evaluation)
        # Hallucination checker should flag the out-of-range rating
        assert len(result.warnings) > 0 or not result.passed

    def test_check_output_guidance_valid(self):
        guidance = {
            "weak_areas": ["System Design"],
            "recommendations": ["Practice design patterns"],
            "topics_to_study": ["SOLID principles"],
            "pass_fail_reason": "Candidate scored 7.5/10 which is above the threshold of 6.0.",
        }
        result = self.agent.check_output_guidance(guidance)
        assert result.passed


# ---------------------------------------------------------------------------
# SessionOrchestrator
# ---------------------------------------------------------------------------

class TestOrchestrator:
    def test_instantiation(self):
        orch = SessionOrchestrator()
        assert orch.guardrail is not None
        assert orch.resume_parser is not None
        assert orch.question_gen is not None
        assert orch.answer_eval is not None
        assert orch.finalizer is not None

    def test_execute_raises(self):
        orch = SessionOrchestrator()
        with pytest.raises(NotImplementedError):
            orch.execute()

    def test_parse_resume_txt(self):
        orch = SessionOrchestrator()
        result = orch.parse_resume(b"Python developer with 5 years experience", "resume.txt")
        assert result["resume_text"] == "Python developer with 5 years experience"

    def test_parse_resume_doc_rejected(self):
        orch = SessionOrchestrator()
        with pytest.raises(ValueError, match="Legacy .doc format"):
            orch.parse_resume(b"binary", "resume.doc")


# ---------------------------------------------------------------------------
# GuardrailBlockError
# ---------------------------------------------------------------------------

class TestGuardrailBlockError:
    def test_error_message(self):
        from agents.guardrails.types import Violation, Severity, CheckType
        v = Violation(check_type=CheckType.INPUT, category="toxicity",
                      detail="Toxic content detected", severity=Severity.BLOCK)
        result = GuardrailResult(passed=False, violations=[v])
        error = GuardrailBlockError(result)
        assert "Toxic content detected" in str(error)
        assert error.result is result
```

**`tests/test_guardrails.py`** — Tests for guardrail checkers:

```python
"""Tests for guardrail checkers."""

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from agents.guardrails.types import CheckType, Severity, Violation, GuardrailResult
from agents.guardrails.bias_checker import check_bias
from agents.guardrails.hallucination_checker import (
    check_evaluation_output,
    check_guidance_output,
    check_questions_output,
)


# ---------------------------------------------------------------------------
# GuardrailResult
# ---------------------------------------------------------------------------

class TestGuardrailResult:
    def test_empty_result(self):
        r = GuardrailResult(passed=True)
        assert r.passed
        assert not r.has_blocks
        assert r.warning_messages == []

    def test_result_with_block(self):
        v = Violation(check_type=CheckType.INPUT, category="toxicity",
                      detail="Toxic content", severity=Severity.BLOCK)
        r = GuardrailResult(passed=False, violations=[v])
        assert not r.passed
        assert r.has_blocks

    def test_result_with_warnings(self):
        w = Violation(check_type=CheckType.INPUT, category="bias",
                      detail="Possible gender bias", severity=Severity.WARN)
        r = GuardrailResult(passed=True, warnings=[w])
        assert r.passed
        assert r.warning_messages == ["Possible gender bias"]


# ---------------------------------------------------------------------------
# Bias Checker
# ---------------------------------------------------------------------------

class TestBiasChecker:
    def test_no_bias(self):
        violations = check_bias("Looking for a software engineer with 5 years of Python experience.",
                                CheckType.INPUT)
        assert violations == []

    def test_gender_bias(self):
        violations = check_bias("He should have strong leadership skills.",
                                CheckType.OUTPUT_QUESTIONS)
        assert len(violations) > 0
        assert any("gender" in v.detail for v in violations)
        assert all(v.severity == Severity.WARN for v in violations)

    def test_age_bias(self):
        violations = check_bias("We need young and energetic candidates only.",
                                CheckType.INPUT)
        assert len(violations) > 0
        assert any("age" in v.detail for v in violations)

    def test_empty_text(self):
        assert check_bias("", CheckType.INPUT) == []

    def test_multiple_bias_patterns(self):
        text = "She must be a young and energetic professional with Christian values"
        violations = check_bias(text, CheckType.INPUT)
        bias_types = {v.detail.split("(")[-1].rstrip(")") for v in violations}
        assert len(bias_types) >= 2  # at least gender + age or religion


# ---------------------------------------------------------------------------
# Hallucination Checker — Evaluation
# ---------------------------------------------------------------------------

class TestEvaluationHallucination:
    def test_valid_evaluation(self):
        evaluation = {
            "rating": 7.5,
            "explanation": "The answer demonstrates good understanding of microservices architecture.",
            "knowledge_gaps": ["container orchestration", "service mesh"],
        }
        violations = check_evaluation_output(evaluation)
        assert violations == []

    def test_rating_out_of_range(self):
        evaluation = {
            "rating": 15.0,
            "explanation": "Good answer with detailed examples.",
            "knowledge_gaps": [],
        }
        violations = check_evaluation_output(evaluation)
        assert len(violations) > 0
        assert any("rating" in v.detail.lower() for v in violations)

    def test_missing_explanation(self):
        evaluation = {
            "rating": 5.0,
            "explanation": "",
            "knowledge_gaps": [],
        }
        violations = check_evaluation_output(evaluation)
        assert len(violations) > 0

    def test_short_explanation(self):
        evaluation = {
            "rating": 5.0,
            "explanation": "OK",
            "knowledge_gaps": [],
        }
        violations = check_evaluation_output(evaluation)
        assert len(violations) > 0

    def test_invalid_gap_types(self):
        evaluation = {
            "rating": 5.0,
            "explanation": "The answer shows basic understanding but lacks depth.",
            "knowledge_gaps": [{"topic": "databases"}],  # should be strings
        }
        violations = check_evaluation_output(evaluation)
        assert len(violations) > 0


# ---------------------------------------------------------------------------
# Hallucination Checker — Guidance
# ---------------------------------------------------------------------------

class TestGuidanceHallucination:
    def test_valid_guidance(self):
        guidance = {
            "weak_areas": ["System design", "Concurrency"],
            "recommendations": ["Practice distributed systems design"],
            "topics_to_study": ["CAP theorem", "Event sourcing"],
            "pass_fail_reason": "The candidate scored 6.5/10 which is above the threshold.",
        }
        violations = check_guidance_output(guidance)
        assert violations == []

    def test_missing_required_fields(self):
        guidance = {"weak_areas": ["Design"]}
        violations = check_guidance_output(guidance)
        assert len(violations) > 0

    def test_short_reason(self):
        guidance = {
            "weak_areas": ["Design"],
            "recommendations": ["Study more"],
            "topics_to_study": ["Design patterns"],
            "pass_fail_reason": "Pass",
        }
        violations = check_guidance_output(guidance)
        assert len(violations) > 0


# ---------------------------------------------------------------------------
# Hallucination Checker — Questions
# ---------------------------------------------------------------------------

class TestQuestionsHallucination:
    def test_valid_questions(self):
        questions = [
            {"text": "Explain the difference between REST and GraphQL APIs.",
             "ideal_answer": "REST uses fixed endpoints while GraphQL allows clients to request specific data."},
        ]
        violations = check_questions_output(questions)
        assert violations == []

    def test_empty_question_text(self):
        questions = [
            {"text": "", "ideal_answer": "Some answer"},
        ]
        violations = check_questions_output(questions)
        assert len(violations) > 0

    def test_short_ideal_answer(self):
        questions = [
            {"text": "What is microservices architecture?", "ideal_answer": "Micro"},
        ]
        violations = check_questions_output(questions)
        assert len(violations) > 0
```

**`tests/test_api.py`** — Tests for FastAPI endpoints:

```python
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
```

**Key testing pattern:** `test_api.py` creates a temporary SQLite database (`tempfile.NamedTemporaryFile`) before importing the app, so tests are isolated from your real interview data. No LLM keys are needed for any of these tests.

---

## 7. Running the Full Demo

### Option A: Docker Compose (recommended)

```bash
# 1. Start all services
docker compose up -d --build

# 2. Wait for health checks (~30 seconds)
docker compose ps   # Both should show "healthy"

# 3. Open the dashboard
open http://localhost:8501
```

### Option B: Local Development

```bash
# Terminal 1: Start API
source .venv/bin/activate
PYTHONPATH=src uvicorn api.app:app --host 0.0.0.0 --port 8000 --reload

# Terminal 2: Start dashboard
source .venv/bin/activate
streamlit run src/dashboard/app.py
```

### What to Expect

1. **Setup phase:** Fill in role (e.g., "Senior Backend Engineer"), organization ("Google"), experience level ("Senior"), optionally paste a JD and upload a resume, set number of questions and weightage
2. **Question generation:** Takes ~15-30 seconds. You'll see questions with categories (Technical, Behavioral, System Design), difficulty levels, and source labels (Resume, JD, General)
3. **Interview phase:** Answer each question via text or speech. After submitting, you'll see:
   - OpenAI rating (always present)
   - Gemini rating (if Gemini API key is configured)
   - Explanation of the rating
   - Knowledge gaps identified
4. **Results phase:** Final rating, pass/fail, weak areas, recommendations, study topics
5. **Validation:** Approve the AI's assessment or override with your own rating

---

## 8. How to Demo This to a Client

### Demo Script (5-10 minutes)

**Opening (1 min):**
"Let me show you an AI-powered interview system that generates role-specific questions, evaluates answers in real-time, and provides detailed candidate assessments — all with built-in safety guardrails and human oversight."

**Live demo (5 min):**

1. Open the dashboard at `http://localhost:8501`
2. Create an interview:
   - Role: "Senior Backend Engineer"
   - Organization: "Your Company"
   - Level: "Senior"
   - Paste a real job description
3. Show the generated questions:
   - "Notice how questions are split between Technical, Behavioral, and System Design — calibrated for Senior level"
   - "Each question has an ideal answer that was cross-validated by a second AI"
4. Answer 2-3 questions:
   - Give one strong answer → show the high rating + positive feedback
   - Give one weak answer → show the low rating + knowledge gaps
   - Show both OpenAI and Gemini ratings → "Two independent AIs evaluated the same answer"
5. End the interview:
   - Show the final results: rating, pass/fail, weak areas, recommendations
   - Show the human validation panel: "The AI doesn't have the final word — a human interviewer can approve or override"

**Close (2 min):**
"This system reduces a 2-hour interview to 15 minutes, ensures consistency across all candidates, and costs $0.05-0.10 per interview. The question bank means repeat interviews for the same role cost nothing for question generation."

### Key Talking Points

- **Consistency:** Every candidate for the same role gets questions at the same difficulty level
- **Dual-LLM validation:** Two independent AIs reduce rating bias
- **Cost savings:** Question bank caching means only the first interview costs for question generation
- **Safety:** Guardrails check for bias in questions and toxicity in content
- **Human oversight:** AI assessment is a recommendation, not the final decision
- **Customization:** Upload a resume → get personalized questions based on claimed experience

---

## 9. ROI & Business Impact

### Quantified Impact

| Metric | Before (Manual) | After (AI-Assisted) | Improvement |
|--------|-----------------|---------------------|-------------|
| Interviews conducted/month | 50 | 50 | Same volume |
| Interviewer hours/interview | 2 hrs | 15 min review | 88% reduction |
| Total interviewer hours/month | 100 hrs | 12.5 hrs | 87.5 hrs saved |
| Interviewer cost/month | $6,250 | $780 | $5,470 saved |
| LLM API cost/month | $0 | ~$5 | — |
| **Net monthly savings** | — | — | **~$5,465** |
| **Annual savings** | — | — | **~$65,580** |

### Additional Benefits (Not Easily Quantified)

- **Consistency:** Eliminates interviewer-to-interviewer variation
- **Speed:** Candidates get results in minutes, not days
- **Feedback quality:** Detailed, actionable feedback with specific knowledge gaps
- **Audit trail:** Every question, answer, and rating is recorded and traceable
- **Scalability:** Can process 100 candidates simultaneously (humans can't)

---

## 10. Troubleshooting

### "OpenAI API error"
- Check your API key in `.env`
- Verify you have credits: `curl https://api.openai.com/v1/models -H "Authorization: Bearer $OPENAI_API_KEY"`
- GPT-4o-mini is very cheap (~$0.15 per 1M input tokens)

### "Gemini validation failed" warnings
- This is normal if `GEMINI_API_KEY` is not set — the system proceeds without Gemini
- To enable: get a key at https://aistudio.google.com/app/apikey and add to `.env`
- Check rate limits if you see "quota" errors

### "Cannot connect to API" in Streamlit
- Is the API running? `curl http://localhost:8000/health`
- If using Docker: `docker compose ps` — check if both services are healthy
- If running locally: make sure the API is running in a separate terminal

### "Tests fail with ModuleNotFoundError"
- Set PYTHONPATH: `PYTHONPATH=src pytest tests/ -v`
- Make sure you're in the virtual environment: `source .venv/bin/activate`

### "Database is empty after restart"
- If using Docker: make sure `volumes: ./data:/app/data` is in docker-compose.yml
- Never use `docker compose down -v` unless you want to delete the database
- Use `make clean` (preserves DB) instead of `make clean-all` (deletes DB)

### "Questions seem stale / not updating"
- The question bank caches questions for 30 days (configurable via `QUESTION_BANK_TTL_DAYS`)
- Upload a resume to force fresh question generation
- Or clear the cache: `sqlite3 data/interviews.db "DELETE FROM question_bank"`

---

## 11. What to Build Next

### Short-term (1-2 days each)
- **Coding challenges:** Add a code editor component for live coding questions
- **More question categories:** Domain-specific categories (e.g., "Cloud Architecture" for DevOps roles)
- **Export reports:** PDF export of interview results for HR records
- **Batch interviews:** Run the same interview for multiple candidates without the dashboard

### Medium-term (1 week each)
- **Multi-turn follow-ups:** If the candidate gives a vague answer, ask a follow-up question
- **Candidate history:** Track a candidate across multiple interviews to show improvement
- **Custom scoring rubrics:** Let the organization define what each rating means
- **Analytics dashboard:** Trends in pass rates, common knowledge gaps, question effectiveness

### Long-term (production readiness)
- **Switch to PostgreSQL:** For concurrent access and production reliability
- **Add authentication:** API keys for the API, SSO for the dashboard
- **Observability:** Structured logging, OpenTelemetry traces, Prometheus metrics
- **Rate limiting:** Protect against cost overruns on LLM APIs
- **Fine-tuned evaluation model:** Train a custom model on past interview evaluations for more consistent ratings

---

*This system demonstrates the power of focused AI agents: not just generating questions, but evaluating answers with dual-LLM validation, enforcing safety guardrails at every boundary, caching results for cost efficiency, and keeping humans in the loop for the final decision — all in under 15 minutes per interview.*
