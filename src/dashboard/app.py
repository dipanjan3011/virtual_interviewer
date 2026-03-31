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
