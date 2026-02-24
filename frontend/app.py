import streamlit as st
import requests
import os
import base64
from streamlit_mic_recorder import mic_recorder

# --- Configuration ---
API_URL = os.getenv("API_URL", "http://localhost:8000")

# --- Page Config ---
st.set_page_config(
    page_title="AI Recruitment Portal",
    page_icon="🎯",
    layout="wide",
    initial_sidebar_state="collapsed"
)

# --- Initialize Session State ---
if "step" not in st.session_state:
    st.session_state.step = "input"  # steps: input, interview, results
if "screening_result" not in st.session_state:
    st.session_state.screening_result = None
if "final_result" not in st.session_state:
    st.session_state.final_result = None
if "job_description" not in st.session_state:
    st.session_state.job_description = ""
if "resume_content" not in st.session_state:
    st.session_state.resume_content = ""
if "answers" not in st.session_state:
    st.session_state.answers = []
if "interview_mode" not in st.session_state:
    st.session_state.interview_mode = "written" # written or verbal
if "current_question_index" not in st.session_state:
    st.session_state.current_question_index = 0
if "voice_feedback" not in st.session_state:
    st.session_state.voice_feedback = None

def get_voice_audio(text):
    """Fetch synthesized audio bytes from backend."""
    try:
        # OpenAI TTS limit is 4096 chars
        clean_text = " ".join(text.split())[:4000]
        
        response = requests.post(f"{API_URL}/synthesize", data={"text": clean_text}, timeout=60)
        if response.status_code == 200:
            return response.content
        else:
            # Return empty bytes to indicate a permanent failure for this session
            print(f"DEBUG: Synthesis failed for text: {clean_text[:50]}...")
            return b""
    except Exception as e:
        print(f"DEBUG: Voice synthesis exception: {e}")
        return b""

def play_audio(audio_bytes):
    """Play audio in the browser."""
    if audio_bytes:
        b64 = base64.b64encode(audio_bytes).decode()
        import time
        key = int(time.time() * 1000)
        md = f"""
            <div id="audio-player-{key}">
                <audio autoplay style="display:none" onplay="this.setAttribute('data-played', 'true')">
                    <source src="data:audio/mp3;base64,{b64}" type="audio/mp3">
                </audio>
            </div>
            <script>
                (function() {{
                    const audio = document.querySelector("#audio-player-{key} audio");
                    if (audio) {{
                        // Small delay to let the browser settle
                        setTimeout(() => {{
                            audio.play().catch(e => {{
                                console.log("Autoplay blocked, user interaction required");
                            }});
                        }}, 100);
                    }}
                }})();
            </script>
            """
        st.markdown(md, unsafe_allow_html=True)

def submit_answers(questions, result):
    with st.spinner("🤖 Evaluating interview performance..."):
        try:
            response = requests.post(
                f"{API_URL}/submit-answers",
                json={
                    "job_description": st.session_state.job_description,
                    "resume_content": st.session_state.resume_content,
                    "questions": questions,
                    "answers": st.session_state.answers,
                    "structured_jd_criteria": result.get("structured_jd_criteria"),
                    "candidate_profile": result.get("candidate_profile"),
                    "resume_score": result.get("resume_score"),
                    "score_breakdown": result.get("score_breakdown")
                },
                timeout=120
            )
            if response.status_code == 200:
                st.session_state.final_result = response.json()
                st.session_state.step = "results"
                st.rerun()
            else:
                st.error(f"API Error: {response.status_code}")
        except Exception as e:
            st.error(f"Error: {str(e)}")

# --- Custom CSS ---
st.markdown("""
<style>
    .main-header {
        font-size: 2.5rem;
        font-weight: 700;
        background: linear-gradient(90deg, #667eea 0%, #764ba2 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        margin-bottom: 0.5rem;
    }
    .sub-header {
        font-size: 1.1rem;
        color: #6b7280;
        margin-bottom: 2rem;
    }
    .score-card {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        border-radius: 16px;
        padding: 2rem;
        color: white;
        text-align: center;
    }
    .score-value {
        font-size: 4rem;
        font-weight: 700;
    }
    .stTextArea textarea {
        border-radius: 12px;
    }
    div[data-testid="stFileUploader"] {
        border-radius: 12px;
    }
</style>
""", unsafe_allow_html=True)

# --- Main Layout Logic ---
if st.session_state.step == "input":
    # --- Header ---
    st.markdown('<p class="main-header">🎯 AI Recruitment Portal</p>', unsafe_allow_html=True)
    st.markdown('<p class="sub-header">Powered by Multi-Agent AI to analyze candidate fit</p>', unsafe_allow_html=True)

    # --- Two Column Layout ---
    col1, col2 = st.columns(2)

    with col1:
        st.subheader("📋 Job Description")
        jd_input_option = st.radio(
            "Choose input method:",
            ["Paste Text", "Import from URL"],
            horizontal=True,
            key="jd_input_option"
        )
        
        job_description = ""
        
        if jd_input_option == "Paste Text":
            job_description = st.text_area(
                "Paste the job description here",
                height=250,
                placeholder="Enter the full job description including requirements, responsibilities, and qualifications..."
            )
        elif jd_input_option == "Import from URL":
            jd_url = st.text_input(
                "Enter job posting URL",
                placeholder="https://linkedin.com/jobs/view/... or https://indeed.com/..."
            )
            
            if st.button("🔗 Fetch JD", key="fetch_jd"):
                if jd_url.strip():
                    with st.spinner("Fetching job description..."):
                        try:
                            response = requests.post(
                                f"{API_URL}/scrape-jd",
                                json={"url": jd_url},
                                timeout=30
                            )
                            if response.status_code == 200:
                                result = response.json()
                                if result.get("success"):
                                    st.session_state["scraped_jd"] = result["job_description"]
                                    st.success(f"✅ Extracted from {result.get('source', 'URL')}")
                                else:
                                    st.error(f"❌ {result.get('error', 'Failed to extract JD')}")
                            else:
                                st.error(f"API error: {response.status_code}")
                        except requests.exceptions.ConnectionError:
                            st.error("❌ Could not connect to the API")
                        except Exception as e:
                            st.error(f"Error: {str(e)}")
                else:
                    st.warning("Please enter a URL")
            
            # Show scraped JD if available
            if "scraped_jd" in st.session_state:
                st.session_state.job_description = st.session_state["scraped_jd"]
                st.text_area("Extracted JD (editable)", value=st.session_state.job_description, height=200, key="jd_preview_area")
                # Update the main variable
                st.session_state.job_description = st.session_state.get("jd_preview_area", st.session_state.job_description)
                
        # Capture pasted JD if not in other modes
        if jd_input_option == "Paste Text":
            st.session_state.job_description = job_description

    with col2:
        st.subheader("📄 Resume")
        upload_option = st.radio(
            "Choose input method:",
            ["Paste Text", "Upload File"],
            horizontal=True
        )
        
        resume_content = ""
        
        if upload_option == "Paste Text":
            resume_content = st.text_area(
                "Paste the resume content here",
                height=250,
                placeholder="Paste the candidate's resume text..."
            )
        else:
            uploaded_file = st.file_uploader(
                "Upload resume (PDF or TXT)",
                type=["pdf", "txt"],
                help="Upload a PDF or text file containing the resume"
            )
            if uploaded_file:
                st.success(f"Uploaded: {uploaded_file.name}")
                st.session_state["uploaded_file"] = uploaded_file
                st.session_state.resume_content = "__FILE_UPLOAD__"
                
        # Capture pasted resume
        if upload_option == "Paste Text":
            st.session_state.resume_content = resume_content

        # --- Analyze Button ---
        st.markdown("---")
        col_btn1, col_btn2, col_btn3 = st.columns([1, 2, 1])

        with col_btn2:
            analyze_button = st.button(
                "🔍 Start Initial Screening",
                type="primary",
                use_container_width=True
            )

        if analyze_button:
            if not st.session_state.job_description.strip():
                st.error("Please provide a job description.")
            elif not st.session_state.resume_content.strip():
                st.error("Please provide a resume.")
            else:
                with st.spinner("🤖 Running initial screening..."):
                    try:
                        if st.session_state.resume_content == "__FILE_UPLOAD__" and "uploaded_file" in st.session_state:
                            uploaded_file = st.session_state["uploaded_file"]
                            uploaded_file.seek(0)
                            files = {"resume_file": (uploaded_file.name, uploaded_file.read(), "application/octet-stream")}
                            data = {"job_description": st.session_state.job_description}
                            response = requests.post(f"{API_URL}/screen-file", files=files, data=data, timeout=120)
                        else:
                            response = requests.post(
                                f"{API_URL}/screen-with-interview",
                                json={
                                    "job_description": st.session_state.job_description,
                                    "resume_content": st.session_state.resume_content
                                },
                                timeout=120
                            )
                        
                        if response.status_code == 200:
                            st.session_state.screening_result = response.json()
                            st.session_state.step = "interview"
                            st.rerun()
                        else:
                            st.error(f"API Error: {response.status_code} - {response.text}")
                    except Exception as e:
                        st.error(f"Error: {str(e)}")

elif st.session_state.step == "interview":
    result = st.session_state.screening_result
    recommendation = result.get("recommendation", "")
    resume_score = result.get("resume_score", 0)
    questions = result.get("interview_questions", [])

    # Check if we are showing the screening summary or the questions
    if "show_questions" not in st.session_state:
        st.session_state.show_questions = False

    if not st.session_state.show_questions:
        # --- STAGE 1: Screening Result ---
        st.markdown('<p class="main-header">📋 Screening Result</p>', unsafe_allow_html=True)
        st.markdown('<p class="sub-header">Review the initial resume analysis before proceeding</p>', unsafe_allow_html=True)

        col1, col2 = st.columns([1, 2])
        
        with col1:
            st.markdown(f"""
            <div class="score-card" style="margin-bottom: 2rem;">
                <div style="font-size: 1rem; opacity: 0.8;">Resume Fit Score</div>
                <div class="score-value">{resume_score}</div>
                <div style="font-size: 1.2rem; font-weight: 600; margin-top: 0.5rem;">{recommendation}</div>
            </div>
            """, unsafe_allow_html=True)
            
            if recommendation == "Not Recommended":
                st.warning("⚠️ Low match detected. You can still proceed to the interview, or reject now.")
                if st.button("❌ Reject Candidate", use_container_width=True):
                    st.session_state.final_result = st.session_state.screening_result
                    st.session_state.step = "results"
                    st.rerun()
            
            if st.button("➡️ Start Assessment", type="primary", use_container_width=True):
                st.session_state.show_modes = True
                st.rerun()

            if st.session_state.get("show_modes"):
                st.markdown("---")
                st.markdown("### 🎙️ Choose Interview Format")
                m_col1, m_col2 = st.columns(2)
                with m_col1:
                    if st.button("✍️ Written Round", use_container_width=True):
                        st.session_state.interview_mode = "written"
                        if not questions:
                            st.session_state.final_result = st.session_state.screening_result
                            st.session_state.step = "results"
                        else:
                            st.session_state.show_questions = True
                        st.rerun()
                with m_col2:
                    if st.button("🗣️ Verbal Round", use_container_width=True):
                        st.session_state.interview_mode = "verbal"
                        if not questions:
                            st.session_state.final_result = st.session_state.screening_result
                            st.session_state.step = "results"
                        else:
                            st.session_state.show_questions = True
                            st.session_state.current_question_index = 0
                            # Reset autoplay flags
                            for k in list(st.session_state.keys()):
                                if k.startswith("q_played_"):
                                    st.session_state[k] = False
                            
                            # Pre-synthesize the first question immediately
                            st.session_state["q_audio_0"] = get_voice_audio(questions[0])
                        st.rerun()

        with col2:
            st.markdown("### 📝 Analysis Feedback")
            st.markdown(result.get("feedback", "No feedback available."))
            
            if questions:
                st.info(f"💡 {len(questions)} tailored interview questions are ready for the candidate.")
                
            # --- Auto-play voice feedback ---
            if st.session_state.voice_feedback is None:
                summary_text = f"The initial analysis is complete. The candidate has a fit score of {resume_score}. {result.get('feedback', '')}"
                audio_bytes = get_voice_audio(summary_text)
                if audio_bytes:
                    st.session_state.voice_feedback = audio_bytes
            
            if st.session_state.voice_feedback:
                play_audio(st.session_state.voice_feedback)
                st.audio(st.session_state.voice_feedback, format="audio/mp3")

    else:
        # --- STAGE 2: Interactive Interview ---
        mode_label = "💬 Written Interview" if st.session_state.interview_mode == "written" else "🎙️ Verbal Interview"
        st.markdown(f'<p class="main-header">{mode_label}</p>', unsafe_allow_html=True)
        st.markdown('<p class="sub-header">Please provide the candidate\'s responses to the generated questions</p>', unsafe_allow_html=True)

        # Initialize answers in session state if not present
        if not st.session_state.answers or len(st.session_state.answers) != len(questions):
            st.session_state.answers = [""] * len(questions)

        if st.session_state.interview_mode == "written":
            # --- Written Mode: Show all questions ---
            with st.container():
                for i, q in enumerate(questions):
                    st.markdown(f"**Q{i+1}: {q}**")
                    st.session_state.answers[i] = st.text_area(
                        f"Answer for Q{i+1}", 
                        value=st.session_state.answers[i], 
                        height=120, 
                        label_visibility="collapsed", 
                        key=f"ans_{i}",
                        placeholder="Type or paste the candidate's response here..."
                    )
                    
                    # --- Voice Recording for individual question ---
                    st.markdown(f"🎤 **Record Answer for Q{i+1}**")
                    audio = mic_recorder(
                        start_prompt="Record",
                        stop_prompt="Stop",
                        key=f"recorder_{i}"
                    )
                    
                    if audio:
                        # Check if this audio has already been processed using its unique content hash
                        audio_id = base64.b64encode(audio['bytes'][:100]).decode()
                        if st.session_state.get(f"processed_audio_{i}") != audio_id:
                            with st.spinner("Transcribing..."):
                                files = {"audio_file": ("answer.wav", audio['bytes'], "audio/wav")}
                                resp = requests.post(f"{API_URL}/transcribe", files=files)
                                if resp.status_code == 200:
                                    transcribed_text = resp.json().get("text", "")
                                    st.session_state.answers[i] = transcribed_text
                                    st.session_state[f"processed_audio_{i}"] = audio_id
                                    st.rerun()
                
                col_a, col_b = st.columns([1, 1])
                with col_a:
                    if st.button("🔙 Back to Summary", use_container_width=True):
                        st.session_state.show_questions = False
                        st.session_state.show_modes = False
                        st.rerun()
                with col_b:
                    if st.button("🚀 Submit Answers for Final Evaluation", type="primary", use_container_width=True):
                        submit_answers(questions, result)
        else:
            # --- Verbal Mode: One by one with question audio ---
            idx = st.session_state.current_question_index
            q = questions[idx]
            
            st.markdown(f"### Question {idx + 1} of {len(questions)}")
            st.info(q)
            
            # --- Play Question Audio ---
            if st.session_state.get(f"q_audio_{idx}") is None:
                with st.spinner("🔊 Synthesizing question..."):
                    audio_res = get_voice_audio(q)
                    st.session_state[f"q_audio_{idx}"] = audio_res

            audio_data = st.session_state.get(f"q_audio_{idx}")
            if audio_data and len(audio_data) > 0:
                # Use native Streamlit player for visibility and accessibility
                is_new = not st.session_state.get(f"q_played_{idx}", False)
                st.audio(audio_data, format="audio/mp3", autoplay=is_new)
                
                if is_new:
                    # Trigger the JS fallback once for autoplay
                    play_audio(audio_data)
                    st.session_state[f"q_played_{idx}"] = True
                
                if st.button("🔄 Replay Question", key=f"replay_{idx}"):
                    # Force playback on click
                    play_audio(audio_data)
            elif audio_data == b"":
                st.warning("⚠️ Could not generate audio for this question. You can continue by reading above.")
                if st.button("♻️ Retry", key=f"retry_{idx}"):
                    st.session_state[f"q_audio_{idx}"] = None
                    st.session_state[f"q_played_{idx}"] = False # Reset played flag
                    st.rerun()

            st.markdown("---")
            st.markdown("🎤 **Record Your Answer**")
            audio = mic_recorder(
                start_prompt="Start Recording Answer",
                stop_prompt="Stop Recording",
                key=f"verbal_recorder_{idx}"
            )
            
            if audio:
                audio_id = base64.b64encode(audio['bytes'][:100]).decode()
                if st.session_state.get(f"processed_audio_verbal_{idx}") != audio_id:
                    with st.spinner("Transcribing answer..."):
                        files = {"audio_file": ("answer.wav", audio['bytes'], "audio/wav")}
                        resp = requests.post(f"{API_URL}/transcribe", files=files)
                        if resp.status_code == 200:
                            st.session_state.answers[idx] = resp.json().get("text", "")
                            st.session_state[f"processed_audio_verbal_{idx}"] = audio_id
                            st.rerun()

            if st.session_state.answers[idx]:
                st.success("**Transcribed Answer:**")
                st.write(st.session_state.answers[idx])

            col_nav1, col_nav2, col_nav3 = st.columns([1, 1, 1])
            with col_nav1:
                if st.button("🔙 Back", use_container_width=True) and idx > 0:
                    st.session_state.current_question_index -= 1
                    st.rerun()
            with col_nav2:
                if idx < len(questions) - 1:
                    if st.button("Next Question ➡️", type="primary", use_container_width=True):
                        next_idx = st.session_state.current_question_index + 1
                        st.session_state.current_question_index = next_idx
                        # Pre-synthesize the next question immediately to preserve gesture
                        st.session_state[f"q_audio_{next_idx}"] = get_voice_audio(questions[next_idx])
                        st.rerun()
                else:
                    if st.button("🚀 Submit Interview", type="primary", use_container_width=True):
                        submit_answers(questions, result)
            with col_nav3:
                if st.button("🏠 Exit to Summary", use_container_width=True):
                    st.session_state.show_questions = False
                    st.session_state.show_modes = False
                    st.rerun()

elif st.session_state.step == "results":
    st.markdown('<p class="main-header">📊 Final Assessment Results</p>', unsafe_allow_html=True)
    
    result = st.session_state.final_result
    score = result.get("score") or result.get("final_score", 0)
    recommendation = result.get("recommendation", "Unknown")
    
    # Determine color
    if score >= 80: score_color = "#10b981"
    elif score >= 65: score_color = "#3b82f6"
    elif score >= 50: score_color = "#f59e0b"
    else: score_color = "#ef4444"
    
    col1, col2 = st.columns([1, 2])
    
    with col1:
        st.markdown(f"""
        <div class="score-card" style="background: {score_color}">
            <div class="score-value">{score}</div>
            <div style="font-size: 1.2rem;">out of 100</div>
            <div style="margin-top: 1rem; font-size: 1.5rem;">{recommendation}</div>
        </div>
        """, unsafe_allow_html=True)
        
        # Breakdown if available
        breakdown = result.get("score_breakdown", {})
        if breakdown:
            st.markdown("### 📈 Score Analytics")
            for cat, val in breakdown.items():
                st.write(f"**{cat.capitalize()}:**")
                st.progress(val / 100.0)
                st.write(f"{val}/100")

    with col2:
        st.markdown("### 📝 Detailed Report")
        st.markdown(result.get("feedback", "No feedback available."))
        
        # --- Voice feedback for final results ---
        if st.session_state.get("final_voice_feedback") is None:
            final_text = f"Final evaluation complete. Recommendation is {recommendation}. {result.get('feedback', '')}"
            st.session_state.final_voice_feedback = get_voice_audio(final_text)
        
        if st.session_state.final_voice_feedback:
            play_audio(st.session_state.final_voice_feedback)
            st.audio(st.session_state.final_voice_feedback, format="audio/mp3")

        # Evaluations if available
        evals = result.get("answer_evaluations", [])
        if evals:
            with st.expander("💬 View Answer Evaluations"):
                for e in evals:
                    st.markdown(f"**Question {e['question_index'] + 1}**")
                    st.write(f"Score: {e['overall_score']}/100")
                    st.write(f"Notes: {e['notes']}")
                    st.write("---")

    st.markdown("---")
    if st.button("🔄 Start New Analysis", use_container_width=True):
        st.session_state.step = "input"
        st.session_state.screening_result = None
        st.session_state.final_result = None
        st.session_state.answers = []
        st.session_state.voice_feedback = None
        st.session_state.final_voice_feedback = None
        st.rerun()

# --- Sidebar ---
with st.sidebar:
    st.markdown("### Welcome!")
    st.markdown("""
    This portal uses a **Multi-Agent AI System** to analyze candidate fit

    """)
    
    # st.markdown("---")
    # st.markdown("### 🛠️ Settings")
    # st.text_input("API URL", value=API_URL, disabled=True)
    
    # st.markdown("---")
    # st.markdown("Built with using LangGraph & Streamlit")
