import streamlit as st
import google.generativeai as genai
from datetime import datetime
import json
import sqlite3
from pathlib import Path
import plotly.graph_objects as go
import plotly.express as px
import os

# -----------------------------
# CONFIGURE GEMINI
# -----------------------------
genai.configure(api_key=os.getenv("GEMINI_API_KEY"))
MODEL_NAME = "models/gemini-2.5-flash"

def ask_gemini(prompt: str) -> str:
    model = genai.GenerativeModel(MODEL_NAME)
    response = model.generate_content(prompt)
    return response.text.strip()

# -----------------------------
# DATABASE SETUP
# -----------------------------
def init_db():
    """Initialize SQLite database for storing interview sessions"""
    conn = sqlite3.connect('interview_sessions.db')
    c = conn.cursor()
    c.execute('''
        CREATE TABLE IF NOT EXISTS sessions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date TEXT,
            role TEXT,
            difficulty TEXT,
            questions_answered INTEGER,
            avg_clarity REAL,
            avg_depth REAL,
            avg_communication REAL,
            overall_score REAL,
            session_data TEXT
        )
    ''')
    conn.commit()
    conn.close()

def save_session(role, difficulty, scores):
    """Save completed interview session to database"""
    conn = sqlite3.connect('interview_sessions.db')
    c = conn.cursor()
    
    avg_clarity = sum(s['clarity'] for s in scores) / len(scores)
    avg_depth = sum(s['depth'] for s in scores) / len(scores)
    avg_communication = sum(s['communication'] for s in scores) / len(scores)
    overall_avg = (avg_clarity + avg_depth + avg_communication) / 3
    
    c.execute('''
        INSERT INTO sessions 
        (date, role, difficulty, questions_answered, avg_clarity, avg_depth, avg_communication, overall_score, session_data)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    ''', (
        datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        role,
        difficulty,
        len(scores),
        avg_clarity,
        avg_depth,
        avg_communication,
        overall_avg,
        json.dumps(scores)
    ))
    
    conn.commit()
    conn.close()

def get_all_sessions():
    """Retrieve all interview sessions"""
    conn = sqlite3.connect('interview_sessions.db')
    c = conn.cursor()
    c.execute('SELECT * FROM sessions ORDER BY date DESC')
    sessions = c.fetchall()
    conn.close()
    return sessions

def extract_text_from_pdf(file):
    """Extract text from uploaded PDF"""
    try:
        import PyPDF2
        pdf_reader = PyPDF2.PdfReader(file)
        text = ""
        for page in pdf_reader.pages:
            text += page.extract_text()
        return text
    except:
        return None

def extract_text_from_docx(file):
    """Extract text from uploaded DOCX"""
    try:
        import docx
        doc = docx.Document(file)
        text = "\n".join([para.text for para in doc.paragraphs])
        return text
    except:
        return None

# -----------------------------
# PAGE CONFIG
# -----------------------------
st.set_page_config(
    page_title="AI Interview Coach Pro",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Initialize database
init_db()

# -----------------------------
# SESSION STATE
# -----------------------------
if "started" not in st.session_state:
    st.session_state.started = False
if "question" not in st.session_state:
    st.session_state.question = ""
if "history" not in st.session_state:
    st.session_state.history = []
if "question_index" not in st.session_state:
    st.session_state.question_index = 0
if "current_feedback" not in st.session_state:
    st.session_state.current_feedback = ""
if "scores" not in st.session_state:
    st.session_state.scores = []
if "interview_ended" not in st.session_state:
    st.session_state.interview_ended = False
if "role" not in st.session_state:
    st.session_state.role = ""
if "difficulty" not in st.session_state:
    st.session_state.difficulty = ""
if "resume_text" not in st.session_state:
    st.session_state.resume_text = ""
if "voice_mode" not in st.session_state:
    st.session_state.voice_mode = False
if "current_page" not in st.session_state:
    st.session_state.current_page = "interview"

# -----------------------------
# SIDEBAR NAVIGATION
# -----------------------------
with st.sidebar:
    st.title("🎯 AI Interview Coach Pro")
    st.markdown("---")
    
    page = st.radio(
        "Navigation",
        ["🎤 Interview", "📊 Analytics Dashboard", "ℹ️ About"],
        key="nav_radio"
    )
    
    if page == "🎤 Interview":
        st.session_state.current_page = "interview"
    elif page == "📊 Analytics Dashboard":
        st.session_state.current_page = "analytics"
    else:
        st.session_state.current_page = "about"
    
    st.markdown("---")
    
    if st.session_state.started and not st.session_state.interview_ended:
        st.markdown("### 📊 Live Progress")
        st.metric("Questions Answered", st.session_state.question_index)
        
        if st.session_state.scores:
            latest_avg = (st.session_state.scores[-1]['clarity'] + 
                         st.session_state.scores[-1]['depth'] + 
                         st.session_state.scores[-1]['communication']) / 3
            st.metric("Latest Score", f"{latest_avg:.1f}/10")
        
        # Voice Mode Toggle
        st.markdown("---")
        st.markdown("### 🎤 Voice Mode")
        st.session_state.voice_mode = st.toggle("Enable Voice", value=st.session_state.voice_mode)
        if st.session_state.voice_mode:
            st.info("🎙️ Voice mode active! Use the microphone below questions.")

# -----------------------------
# ANALYTICS DASHBOARD PAGE
# -----------------------------
if st.session_state.current_page == "analytics":
    st.title("📊 Interview Analytics Dashboard")
    st.markdown("Track your progress across all interview sessions")
    
    sessions = get_all_sessions()
    
    if not sessions:
        st.info("📝 No interview sessions yet. Complete your first interview to see analytics!")
    else:
        # Overview metrics
        st.markdown("### 📈 Overall Statistics")
        col1, col2, col3, col4 = st.columns(4)
        
        with col1:
            st.metric("Total Sessions", len(sessions))
        with col2:
            avg_score = sum(s[8] for s in sessions) / len(sessions)
            st.metric("Average Score", f"{avg_score:.1f}/10")
        with col3:
            total_questions = sum(s[4] for s in sessions)
            st.metric("Total Questions", total_questions)
        with col4:
            latest_score = sessions[0][8]
            st.metric("Latest Score", f"{latest_score:.1f}/10")
        
        st.markdown("---")
        
        # Score trends over time
        st.markdown("### 📈 Score Trends Over Time")
        
        dates = [s[1][:10] for s in sessions][::-1]
        overall_scores = [s[8] for s in sessions][::-1]
        clarity_scores = [s[5] for s in sessions][::-1]
        depth_scores = [s[6] for s in sessions][::-1]
        comm_scores = [s[7] for s in sessions][::-1]
        
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=dates, y=overall_scores, mode='lines+markers', name='Overall', line=dict(width=3)))
        fig.add_trace(go.Scatter(x=dates, y=clarity_scores, mode='lines+markers', name='Clarity'))
        fig.add_trace(go.Scatter(x=dates, y=depth_scores, mode='lines+markers', name='Depth'))
        fig.add_trace(go.Scatter(x=dates, y=comm_scores, mode='lines+markers', name='Communication'))
        
        fig.update_layout(
            title="Performance Over Time",
            xaxis_title="Date",
            yaxis_title="Score (out of 10)",
            hovermode='x unified',
            height=400
        )
        st.plotly_chart(fig, use_container_width=True)
        
        # Performance by category
        col1, col2 = st.columns(2)
        
        with col1:
            st.markdown("### 📊 Performance by Role")
            roles = {}
            for s in sessions:
                role = s[2]
                if role not in roles:
                    roles[role] = []
                roles[role].append(s[8])
            
            role_names = list(roles.keys())
            role_scores = [sum(scores)/len(scores) for scores in roles.values()]
            
            fig_roles = px.bar(x=role_names, y=role_scores, labels={'x': 'Role', 'y': 'Avg Score'})
            fig_roles.update_traces(marker_color='lightblue')
            st.plotly_chart(fig_roles, use_container_width=True)
        
        with col2:
            st.markdown("### 📊 Performance by Difficulty")
            difficulties = {}
            for s in sessions:
                diff = s[3]
                if diff not in difficulties:
                    difficulties[diff] = []
                difficulties[diff].append(s[8])
            
            diff_names = list(difficulties.keys())
            diff_scores = [sum(scores)/len(scores) for scores in difficulties.values()]
            
            fig_diff = px.bar(x=diff_names, y=diff_scores, labels={'x': 'Difficulty', 'y': 'Avg Score'})
            fig_diff.update_traces(marker_color='lightcoral')
            st.plotly_chart(fig_diff, use_container_width=True)
        
        # Recent sessions table
        st.markdown("### 📋 Recent Sessions")
        session_data = []
        for s in sessions[:10]:
            session_data.append({
                "Date": s[1][:10],
                "Role": s[2],
                "Difficulty": s[3],
                "Questions": s[4],
                "Score": f"{s[8]:.1f}/10"
            })
        st.dataframe(session_data, use_container_width=True)
        
        # Improvement insights
        st.markdown("### 💡 Insights & Recommendations")
        
        if len(sessions) >= 2:
            recent_score = sessions[0][8]
            previous_score = sessions[1][8]
            improvement = recent_score - previous_score
            
            if improvement > 0:
                st.success(f"🎉 Great progress! You improved by {improvement:.1f} points since your last session!")
            elif improvement < 0:
                st.warning(f"📉 Score decreased by {abs(improvement):.1f} points. Keep practicing!")
            else:
                st.info("➡️ Score remained consistent. Try a different difficulty level!")
        
        # Identify weak areas
        avg_clarity = sum(s[5] for s in sessions) / len(sessions)
        avg_depth = sum(s[6] for s in sessions) / len(sessions)
        avg_comm = sum(s[7] for s in sessions) / len(sessions)
        
        weak_area = min([("Clarity", avg_clarity), ("Technical Depth", avg_depth), ("Communication", avg_comm)], key=lambda x: x[1])
        strong_area = max([("Clarity", avg_clarity), ("Technical Depth", avg_depth), ("Communication", avg_comm)], key=lambda x: x[1])
        
        col1, col2 = st.columns(2)
        with col1:
            st.success(f"💪 **Strongest Area:** {strong_area[0]} ({strong_area[1]:.1f}/10)")
        with col2:
            st.warning(f"📌 **Focus Area:** {weak_area[0]} ({weak_area[1]:.1f}/10)")

# -----------------------------
# ABOUT PAGE
# -----------------------------
elif st.session_state.current_page == "about":
    st.title("ℹ️ About AI Interview Coach Pro")
    
    st.markdown("""
    ## 🎯 Features
    
    ### 1. 📄 Resume-Powered Personalization
    Upload your resume and get questions tailored to YOUR experience!
    
    ### 2. 🎤 Voice Interview Mode
    Practice with speech-to-text and text-to-speech for realistic interviews.
    
    ### 3. 📊 Advanced Analytics
    Track your progress over time with detailed performance metrics.
    
    ### 4. ⭐ Comprehensive Evaluation
    Get scored on Clarity, Technical Depth, and Communication with actionable tips.
    
    ### 5. 📈 Difficulty Levels
    - 🟢 Beginner: Foundational questions
    - 🔵 Intermediate: Scenario-based challenges
    - 🔴 Advanced: System design & deep dives
    
    ---
    
    ## 🚀 How to Use
    
    1. **Upload Resume** (Optional): Get personalized questions
    2. **Select Role & Difficulty**: Choose your interview type
    3. **Answer Questions**: Type or speak your answers
    4. **Get Instant Feedback**: See your scores and improvement tips
    5. **Track Progress**: View analytics dashboard after sessions
    
    ---
    
    ## 💡 Tips for Success
    
    - ✅ Structure your answers clearly (Situation, Task, Action, Result)
    - ✅ Provide specific examples from your experience
    - ✅ Think aloud to show your problem-solving process
    - ✅ Practice regularly to see improvement over time
    
    ---
    
    ## 🛠️ Technology Stack
    
    - **AI Model**: Google Gemini 2.5 Flash
    - **Framework**: Streamlit
    - **Database**: SQLite
    - **Visualization**: Plotly
    - **Voice**: Web Speech API
    
    ---
    
    **Built with ❤️ to help you ace your interviews!**
    """)

# -----------------------------
# INTERVIEW PAGE
# -----------------------------
else:
    st.title("🎯 AI Interview Coach Pro")
    st.caption("Smart interview practice powered by Gemini 2.5 Flash")
    
    # -----------------------------
    # START INTERVIEW SETUP
    # -----------------------------
    if not st.session_state.started:
        # Resume upload section
        st.markdown("### 📄 Step 1: Upload Your Resume (Optional)")
        uploaded_file = st.file_uploader(
            "Upload your resume for personalized questions based on YOUR experience",
            type=['pdf', 'docx'],
            help="Your resume will be analyzed to generate questions specific to your background"
        )
        
        if uploaded_file:
            with st.spinner("📖 Analyzing your resume..."):
                if uploaded_file.type == "application/pdf":
                    resume_text = extract_text_from_pdf(uploaded_file)
                else:
                    resume_text = extract_text_from_docx(uploaded_file)
                
                if resume_text:
                    st.session_state.resume_text = resume_text
                    st.success("✅ Resume uploaded successfully! Questions will be personalized.")
                    with st.expander("📝 Preview Extracted Text"):
                        st.text(resume_text[:500] + "..." if len(resume_text) > 500 else resume_text)
                else:
                    st.error("❌ Could not extract text from resume. Please try another file.")
        
        st.markdown("---")
        st.markdown("### 🎯 Step 2: Configure Your Interview")
        
        col1, col2 = st.columns(2)
        
        with col1:
            role = st.selectbox(
                "Choose Interview Role",
                ["Software Engineer", "Data Analyst", "Product Manager", "HR Interview", "DevOps Engineer", "ML Engineer"]
            )
        
        with col2:
            difficulty = st.selectbox(
                "Interview Difficulty",
                ["🟢 Beginner", "🔵 Intermediate", "🔴 Advanced"]
            )
        
        # Difficulty descriptions
        if difficulty == "🟢 Beginner":
            st.info("📘 **Beginner**: Basic questions, foundational concepts, entry-level focus")
        elif difficulty == "🔵 Intermediate":
            st.info("📗 **Intermediate**: Scenario-based questions, problem-solving, 2-5 years experience")
        else:
            st.info("📕 **Advanced**: System design, architecture, deep technical dive, 5+ years experience")
        
        st.markdown("---")
        
        if st.button("🚀 Start Interview", type="primary", use_container_width=True):
            st.session_state.role = role
            st.session_state.difficulty = difficulty
            
            difficulty_context = {
                "🟢 Beginner": "Ask basic, foundational questions suitable for entry-level candidates.",
                "🔵 Intermediate": "Ask scenario-based questions that test problem-solving and practical experience.",
                "🔴 Advanced": "Ask challenging questions involving system design, architecture, and deep technical knowledge."
            }
            
            resume_context = ""
            if st.session_state.resume_text:
                resume_context = f"\n\nCONTEXT: The candidate's resume shows:\n{st.session_state.resume_text[:1000]}\n\nUse this information to ask personalized questions about their specific experience and projects."
            
            start_prompt = f"""
            You are a professional interviewer for a {role} position.
            Difficulty Level: {difficulty}
            Context: {difficulty_context[difficulty]}
            {resume_context}
            
            Start the interview with a warm, introductory question. DO NOT ask coding questions yet.
            
            {"Since you have their resume, reference their specific experience in your question." if resume_context else "Ask a general introductory question."}
            
            Good examples:
            - "Tell me about yourself and your background"
            - "What interests you about this {role} position?"
            - "I see you worked on [specific project from resume]. Can you tell me more about that?"
            
            Ask ONLY ONE introductory question. Keep it conversational and welcoming.
            """
            first_question = ask_gemini(start_prompt)
            st.session_state.started = True
            st.session_state.question = first_question
            st.session_state.history = [{"speaker": "Interviewer", "text": first_question, "type": "question"}]
            st.session_state.question_index = 0
            st.rerun()
    
    # -----------------------------
    # INTERVIEW FLOW
    # -----------------------------
    if st.session_state.started and not st.session_state.interview_ended:
        st.markdown("### 🤖 Interviewer")
        st.info(st.session_state.question)
        
        # Text-to-Speech for question
        if st.session_state.voice_mode:
            st.markdown("🔊 **Listen to question:**")
            # Create audio HTML with speech synthesis
            audio_html = f"""
            <button onclick="speak()" style="padding: 10px 20px; background-color: #4CAF50; color: white; border: none; border-radius: 5px; cursor: pointer;">
                🔊 Play Question
            </button>
            <script>
                function speak() {{
                    const utterance = new SpeechSynthesisUtterance("{st.session_state.question.replace('"', '')}");
                    utterance.rate = 0.9;
                    utterance.pitch = 1;
                    window.speechSynthesis.speak(utterance);
                }}
            </script>
            """
            st.components.v1.html(audio_html, height=50)
        
        # Show latest evaluation dashboard
        if st.session_state.current_feedback:
            st.markdown("### 📊 Answer Evaluation Dashboard")
            
            if st.session_state.scores:
                latest_score = st.session_state.scores[-1]
                
                col1, col2, col3 = st.columns(3)
                with col1:
                    st.metric("⭐ Clarity", f"{latest_score['clarity']}/10")
                with col2:
                    st.metric("⭐ Technical Depth", f"{latest_score['depth']}/10")
                with col3:
                    st.metric("⭐ Communication", f"{latest_score['communication']}/10")
                
                st.success(f"**💡 Improvement Tip:** {latest_score['tip']}")
                
                with st.expander("📝 Detailed Feedback"):
                    st.write(latest_score['feedback'])
            
            st.markdown("---")
        
        # Answer input area with integrated voice
        st.markdown("### ✍️ Your Answer")
        
        # Voice recording option - simple button above text area
        if st.session_state.voice_mode:
            # Speech recognition HTML that directly populates text area below
            voice_html = f"""
            <div id="voiceContainer" style="margin-bottom: 15px;">
                <button id="voiceBtn" style="padding: 12px 24px; background-color: #FF5722; color: white; border: none; border-radius: 8px; cursor: pointer; font-size: 16px; font-weight: bold; width: 100%; transition: all 0.3s; box-shadow: 0 2px 4px rgba(0,0,0,0.2);">
                    🎤 Start Recording
                </button>
                <p id="status" style="color: #666; margin: 10px 0 0 0; font-size: 14px; text-align: center; min-height: 24px;"></p>
            </div>
            <script>
                const btn = document.getElementById('voiceBtn');
                const status = document.getElementById('status');
                let recognition;
                let isRecording = false;
                let fullTranscript = '';
                
                function findStreamlitTextarea() {{
                    // Find the Streamlit textarea - look for the one right after our voice container
                    const textareas = document.querySelectorAll('textarea');
                    // Return the last textarea (the answer box)
                    return textareas[textareas.length - 1];
                }}
                
                function updateTextarea(text) {{
                    const textarea = findStreamlitTextarea();
                    if (textarea) {{
                        // Set the value
                        textarea.value = text;
                        
                        // Create and dispatch events to notify Streamlit
                        const inputEvent = new Event('input', {{ bubbles: true, cancelable: true }});
                        const changeEvent = new Event('change', {{ bubbles: true, cancelable: true }});
                        
                        textarea.dispatchEvent(inputEvent);
                        textarea.dispatchEvent(changeEvent);
                        
                        // Focus and move cursor to end
                        textarea.focus();
                        textarea.setSelectionRange(text.length, text.length);
                    }}
                }}
                
                if ('webkitSpeechRecognition' in window || 'SpeechRecognition' in window) {{
                    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
                    recognition = new SpeechRecognition();
                    recognition.continuous = true;
                    recognition.interimResults = true;
                    recognition.lang = 'en-US';
                    
                    recognition.onstart = () => {{
                        status.innerHTML = '🔴 <strong>Listening...</strong> Speak clearly into your microphone';
                        status.style.color = '#e74c3c';
                    }};
                    
                    recognition.onresult = (event) => {{
                        let interimTranscript = '';
                        
                        for (let i = event.resultIndex; i < event.results.length; i++) {{
                            const transcript = event.results[i][0].transcript;
                            if (event.results[i].isFinal) {{
                                fullTranscript += transcript + ' ';
                            }} else {{
                                interimTranscript += transcript;
                            }}
                        }}
                        
                        // Update textarea in real-time with both final and interim results
                        const currentText = fullTranscript + interimTranscript;
                        updateTextarea(currentText);
                    }};
                    
                    recognition.onend = () => {{
                        if (isRecording) {{
                            isRecording = false;
                            btn.textContent = '🎤 Start Recording';
                            btn.style.backgroundColor = '#FF5722';
                            
                            if (fullTranscript.trim()) {{
                                status.innerHTML = '✅ <strong>Recording complete!</strong> Your answer is ready. You can edit it before submitting.';
                                status.style.color = '#27ae60';
                                
                                // Final update to textarea
                                updateTextarea(fullTranscript.trim());
                            }} else {{
                                status.textContent = '⚠️ No speech detected. Please try again.';
                                status.style.color = '#f39c12';
                            }}
                        }}
                    }};
                    
                    recognition.onerror = (event) => {{
                        let errorMsg = 'An error occurred';
                        if (event.error === 'no-speech') {{
                            errorMsg = 'No speech detected. Please try again.';
                        }} else if (event.error === 'not-allowed') {{
                            errorMsg = 'Microphone access denied. Please enable it in your browser settings.';
                        }} else if (event.error === 'aborted') {{
                            errorMsg = 'Recording aborted.';
                        }} else {{
                            errorMsg = 'Error: ' + event.error;
                        }}
                        status.textContent = '❌ ' + errorMsg;
                        status.style.color = '#e74c3c';
                        isRecording = false;
                        btn.textContent = '🎤 Start Recording';
                        btn.style.backgroundColor = '#FF5722';
                    }};
                    
                    btn.onclick = () => {{
                        if (!isRecording) {{
                            // Start recording
                            fullTranscript = '';
                            status.textContent = '';
                            
                            try {{
                                recognition.start();
                                isRecording = true;
                                btn.textContent = '⏹️ Stop Recording';
                                btn.style.backgroundColor = '#e74c3c';
                            }} catch (error) {{
                                status.textContent = '❌ Could not start recording. Please try again.';
                                status.style.color = '#e74c3c';
                            }}
                        }} else {{
                            // Stop recording
                            recognition.stop();
                        }}
                    }};
                }} else {{
                    btn.disabled = true;
                    btn.style.opacity = '0.5';
                    btn.style.cursor = 'not-allowed';
                    btn.style.backgroundColor = '#95a5a6';
                    status.textContent = '❌ Speech recognition not supported in this browser. Please use Chrome, Edge, or Safari.';
                    status.style.color = '#e74c3c';
                }}
            </script>
            """
            st.components.v1.html(voice_html, height=90)
        
        # Single text area - works for both typing and voice (auto-populated)
        answer = st.text_area(
            "📝 Type your answer or use voice recording above:" if st.session_state.voice_mode else "📝 Type your answer:",
            key=f"answer_input_{st.session_state.question_index}",
            height=150,
            placeholder="Your answer will appear here automatically when you stop recording, or you can type directly..." if st.session_state.voice_mode else "Type your answer here...",
            help="Your voice recording will appear here automatically. You can edit it before submitting." if st.session_state.voice_mode else "Type your detailed answer here."
        )
        
        col1, col2 = st.columns([3, 1])
        with col1:
            submit = st.button("Submit Answer", type="primary", use_container_width=True)
        with col2:
            end_interview = st.button("🏁 End Interview", use_container_width=True)
        
        if end_interview:
            if st.session_state.scores:
                save_session(st.session_state.role, st.session_state.difficulty, st.session_state.scores)
            st.session_state.interview_ended = True
            st.rerun()
        
        if submit:
            if answer.strip() == "":
                st.warning("⚠️ Please enter an answer before submitting.")
            else:
                # Save user answer
                st.session_state.history.append({"speaker": "You", "text": answer, "type": "answer"})
                
                difficulty_context = {
                    "🟢 Beginner": "Evaluate with beginner expectations - focus on basic understanding and willingness to learn.",
                    "🔵 Intermediate": "Evaluate with intermediate expectations - look for practical experience and problem-solving.",
                    "🔴 Advanced": "Evaluate with advanced expectations - expect deep technical knowledge and system thinking."
                }
                
                resume_context = ""
                if st.session_state.resume_text:
                    resume_context = f"\n\nCANDIDATE BACKGROUND:\n{st.session_state.resume_text[:800]}\n\nConsider their background when asking follow-up questions."
                
                # Get structured feedback
                feedback_prompt = f"""
                Role: {st.session_state.role}
                Difficulty: {st.session_state.difficulty}
                Question Number: {st.session_state.question_index + 1}
                {difficulty_context[st.session_state.difficulty]}
                {resume_context}
                
                Previous Question:
                {st.session_state.question}
                
                Candidate's Answer:
                {answer}
                
                Instructions:
                1. Evaluate the answer on these dimensions (rate 1-10 for each):
                   - Clarity: How clear and well-structured is the answer?
                   - Technical Depth: How deep is their technical understanding?
                   - Communication: How well do they articulate their thoughts?
                
                2. Provide:
                   - Brief feedback (2-3 sentences)
                   - ONE specific, actionable improvement tip
                
                3. Ask the NEXT interview question appropriate for {st.session_state.difficulty} level
                   {f"Use insights from their resume to ask relevant questions about their experience." if resume_context else ""}
                
                Important:
                - For questions 1-2: Ask behavioral/experience questions
                - For questions 3+: Include technical questions appropriate for {st.session_state.difficulty}
                
                Format your response EXACTLY like this:
                CLARITY: [score 1-10]
                DEPTH: [score 1-10]
                COMMUNICATION: [score 1-10]
                FEEDBACK: [your 2-3 sentence feedback]
                TIP: [one actionable improvement tip]
                NEXT: [the new question]
                """
                
                with st.spinner("🤔 AI is evaluating your answer..."):
                    reply = ask_gemini(feedback_prompt)
                
                # Parse structured feedback
                scores = {"clarity": 5, "depth": 5, "communication": 5, "feedback": "", "tip": ""}
                next_q = "Tell me more about your experience."
                
                try:
                    lines = reply.split('\n')
                    for line in lines:
                        if line.startswith('CLARITY:'):
                            scores['clarity'] = int(''.join(filter(str.isdigit, line.split(':')[1])))
                        elif line.startswith('DEPTH:'):
                            scores['depth'] = int(''.join(filter(str.isdigit, line.split(':')[1])))
                        elif line.startswith('COMMUNICATION:'):
                            scores['communication'] = int(''.join(filter(str.isdigit, line.split(':')[1])))
                        elif line.startswith('FEEDBACK:'):
                            scores['feedback'] = line.split('FEEDBACK:')[1].strip()
                        elif line.startswith('TIP:'):
                            scores['tip'] = line.split('TIP:')[1].strip()
                        elif line.startswith('NEXT:'):
                            next_q = line.split('NEXT:')[1].strip()
                except:
                    scores['feedback'] = reply
                    scores['tip'] = "Keep practicing and elaborate more on your answers."
                
                scores['question'] = st.session_state.question
                scores['answer'] = answer
                st.session_state.scores.append(scores)
                
                st.session_state.current_feedback = scores['feedback']
                st.session_state.history.append({"speaker": "Interviewer", "text": scores['feedback'], "type": "feedback"})
                st.session_state.history.append({"speaker": "Interviewer", "text": next_q, "type": "question"})
                
                st.session_state.question = next_q
                st.session_state.question_index += 1
                
                st.rerun()
    
    # -----------------------------
    # SESSION SUMMARY & REPORT
    # -----------------------------
    if st.session_state.interview_ended and st.session_state.scores:
        # Creative ending animation
        st.markdown("""
        <div style="text-align: center; padding: 40px 20px; background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); border-radius: 20px; margin-bottom: 30px; box-shadow: 0 10px 30px rgba(0,0,0,0.2);">
            <h1 style="color: white; font-size: 3em; margin: 0; animation: bounce 1s ease;">🎉</h1>
            <h2 style="color: white; margin: 10px 0; font-size: 2em;">Congratulations!</h2>
            <p style="color: rgba(255,255,255,0.9); font-size: 1.2em; margin: 10px 0;">You've completed your interview session!</p>
            <p style="color: rgba(255,255,255,0.8); font-size: 1em;">Great job on pushing yourself to improve! 💪</p>
        </div>
        <style>
            @keyframes bounce {
                0%, 100% { transform: translateY(0); }
                50% { transform: translateY(-20px); }
            }
        </style>
        """, unsafe_allow_html=True)
        
        st.balloons()
        
        # Calculate overall scores
        avg_clarity = sum(s['clarity'] for s in st.session_state.scores) / len(st.session_state.scores)
        avg_depth = sum(s['depth'] for s in st.session_state.scores) / len(st.session_state.scores)
        avg_communication = sum(s['communication'] for s in st.session_state.scores) / len(st.session_state.scores)
        overall_avg = (avg_clarity + avg_depth + avg_communication) / 3
        
        # Motivational message based on score
        if overall_avg >= 8.5:
            motivation = "🌟 **Outstanding!** You're interview-ready! Your responses show excellent preparation and deep understanding. Keep this momentum going!"
            emoji = "🏆"
        elif overall_avg >= 7.5:
            motivation = "🎯 **Great performance!** You're on the right track. A bit more practice and you'll be unstoppable!"
            emoji = "🚀"
        elif overall_avg >= 6.5:
            motivation = "💪 **Solid effort!** You've got a good foundation. Focus on the improvement areas and you'll see great progress!"
            emoji = "📈"
        else:
            motivation = "🌱 **Great start!** Every expert was once a beginner. Keep practicing - you're building valuable skills with each session!"
            emoji = "💡"
        
        st.markdown(f"""
        <div style="background: linear-gradient(to right, #f093fb 0%, #f5576c 100%); padding: 20px; border-radius: 15px; text-align: center; margin-bottom: 30px;">
            <h3 style="color: white; margin: 0; font-size: 1.8em;">{emoji} {motivation}</h3>
        </div>
        """, unsafe_allow_html=True)
        
        st.markdown("## 📈 Your Performance Summary")
        
        col1, col2, col3, col4 = st.columns(4)
        with col1:
            st.metric("🎯 Overall Score", f"{overall_avg:.1f}/10", 
                     delta="Excellent!" if overall_avg >= 8 else "Keep going!" if overall_avg >= 6 else "Practice more!")
        with col2:
            st.metric("⭐ Clarity", f"{avg_clarity:.1f}/10")
        with col3:
            st.metric("⭐ Depth", f"{avg_depth:.1f}/10")
        with col4:
            st.metric("⭐ Communication", f"{avg_communication:.1f}/10")
        
        # Performance chart
        fig = go.Figure(data=[
            go.Bar(
                x=['Clarity', 'Technical Depth', 'Communication'], 
                y=[avg_clarity, avg_depth, avg_communication],
                marker_color=['#667eea', '#f093fb', '#4facfe'],
                text=[f"{avg_clarity:.1f}", f"{avg_depth:.1f}", f"{avg_communication:.1f}"],
                textposition='outside',
                textfont=dict(size=14, color='white')
            )
        ])
        fig.update_layout(
            title="Your Skill Breakdown",
            yaxis_range=[0, 10],
            height=350,
            plot_bgcolor='rgba(0,0,0,0)',
            paper_bgcolor='rgba(0,0,0,0)',
            font=dict(color='white'),
            yaxis=dict(gridcolor='rgba(255,255,255,0.2)')
        )
        st.plotly_chart(fig, use_container_width=True)
        
        # Performance analysis
        st.markdown("## 💪 Your Strengths & Growth Areas")
        
        strengths = []
        weaknesses = []
        
        if avg_clarity >= 7:
            strengths.append("Clear and well-structured answers")
        else:
            weaknesses.append("Work on structuring answers more clearly (try STAR method)")
        
        if avg_depth >= 7:
            strengths.append("Strong technical knowledge and understanding")
        else:
            weaknesses.append("Deepen technical understanding through practice problems")
        
        if avg_communication >= 7:
            strengths.append("Excellent communication and articulation skills")
        else:
            weaknesses.append("Practice articulating thoughts - consider mock interviews")
        
        col1, col2 = st.columns(2)
        with col1:
            st.markdown("### ✅ What You're Doing Great")
            if strengths:
                for strength in strengths:
                    st.markdown(f"""
                    <div style="background: linear-gradient(135deg, #11998e 0%, #38ef7d 100%); padding: 15px; border-radius: 10px; margin-bottom: 10px; color: white;">
                        ✓ {strength}
                    </div>
                    """, unsafe_allow_html=True)
            else:
                st.info("Keep practicing - every skill takes time to develop!")
        
        with col2:
            st.markdown("### 📌 Areas to Level Up")
            if weaknesses:
                for weakness in weaknesses:
                    st.markdown(f"""
                    <div style="background: linear-gradient(135deg, #f093fb 0%, #f5576c 100%); padding: 15px; border-radius: 10px; margin-bottom: 10px; color: white;">
                        → {weakness}
                    </div>
                    """, unsafe_allow_html=True)
            else:
                st.success("🌟 You're doing great across all areas!")
        
        # Next steps with personality
        st.markdown("## 🚀 Your Personalized Action Plan")
        
        action_plans = []
        if overall_avg >= 8:
            action_plans = [
                "🎯 Apply to your target companies - you're ready!",
                "📚 Practice advanced system design scenarios",
                "👥 Schedule mock interviews with peers to stay sharp",
                "💼 Update your resume with recent achievements"
            ]
        elif overall_avg >= 6:
            action_plans = [
                "📖 Review technical concepts that challenged you",
                "💡 Practice 2-3 interview questions daily",
                "🎬 Record yourself answering questions to improve delivery",
                "🔄 Take another practice session this week"
            ]
        else:
            action_plans = [
                "📚 Start with fundamentals - consistency is key",
                "✏️ Write out answers to common questions",
                "👥 Join study groups or find an accountability partner",
                "🎯 Set a goal: improve your score by 1 point next session"
            ]
        
        for plan in action_plans:
            st.markdown(f"""
            <div style="background: rgba(102, 126, 234, 0.1); border-left: 4px solid #667eea; padding: 15px; margin: 10px 0; border-radius: 5px;">
                {plan}
            </div>
            """, unsafe_allow_html=True)
        
        st.markdown("---")
        
        # Download Report
        st.markdown("## 📥 Take Your Progress With You")
        
        report = f"""
╔═══════════════════════════════════════════════════════════╗
║                                                            ║
║        🎯 AI INTERVIEW COACH PRO - SUCCESS REPORT 🎯       ║
║                                                            ║
╚═══════════════════════════════════════════════════════════╝

📅 Date: {datetime.now().strftime('%B %d, %Y at %I:%M %p')}
👤 Role: {st.session_state.role}
🎚️  Difficulty: {st.session_state.difficulty}
📊 Questions Answered: {len(st.session_state.scores)}
📄 Resume Used: {"Yes - Questions were personalized!" if st.session_state.resume_text else "No"}

═══════════════════════════════════════════════════════════
                    🎯 YOUR PERFORMANCE
═══════════════════════════════════════════════════════════
Overall Score:      {overall_avg:.1f}/10  {emoji}
Clarity:            {avg_clarity:.1f}/10
Technical Depth:    {avg_depth:.1f}/10
Communication:      {avg_communication:.1f}/10

💬 Personalized Feedback:
{motivation}

═══════════════════════════════════════════════════════════
                    ✅ YOUR STRENGTHS
═══════════════════════════════════════════════════════════
"""
        for strength in strengths if strengths else ["You're building your skills - keep going!"]:
            report += f"✓ {strength}\n"
        
        report += "\n═══════════════════════════════════════════════════════════\n"
        report += "                  📌 GROWTH OPPORTUNITIES\n"
        report += "═══════════════════════════════════════════════════════════\n"
        for weakness in weaknesses if weaknesses else ["Focus on consistent practice"]:
            report += f"→ {weakness}\n"
        
        report += "\n═══════════════════════════════════════════════════════════\n"
        report += "                  🚀 YOUR ACTION PLAN\n"
        report += "═══════════════════════════════════════════════════════════\n"
        for plan in action_plans:
            report += f"{plan}\n"
        
        report += "\n═══════════════════════════════════════════════════════════\n"
        report += "              📝 DETAILED Q&A BREAKDOWN\n"
        report += "═══════════════════════════════════════════════════════════\n\n"
        
        for i, score in enumerate(st.session_state.scores, 1):
            report += f"{'─' * 60}\n"
            report += f"QUESTION {i}:\n{score['question']}\n\n"
            report += f"YOUR ANSWER:\n{score['answer']}\n\n"
            report += f"EVALUATION:\n"
            report += f"  Clarity: {score['clarity']}/10  |  Depth: {score['depth']}/10  |  Communication: {score['communication']}/10\n\n"
            report += f"FEEDBACK: {score['feedback']}\n\n"
            report += f"💡 IMPROVEMENT TIP: {score['tip']}\n\n"
        
        report += "═══════════════════════════════════════════════════════════\n"
        report += "     🌟 Remember: Every interview is a learning opportunity!\n"
        report += "         Keep practicing and you WILL succeed! 💪\n"
        report += "═══════════════════════════════════════════════════════════"
        
        col1, col2 = st.columns(2)
        with col1:
            st.download_button(
                label="📥 Download Full Report",
                data=report,
                file_name=f"interview_success_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt",
                mime="text/plain",
                type="primary",
                use_container_width=True
            )
        
        with col2:
            if st.button("📊 View Analytics Dashboard", use_container_width=True, type="secondary"):
                st.session_state.current_page = "analytics"
                st.rerun()
        
        st.markdown("---")
        
        # Inspirational closing
        st.markdown("""
        <div style="text-align: center; padding: 30px; background: linear-gradient(135deg, #a8edea 0%, #fed6e3 100%); border-radius: 15px; margin: 20px 0;">
            <h3 style="color: #333; margin-bottom: 15px;">💭 Remember...</h3>
            <p style="color: #555; font-size: 1.1em; font-style: italic; margin: 10px 0;">
                "Success is not final, failure is not fatal: it is the courage to continue that counts."
            </p>
            <p style="color: #777; margin-top: 15px;">
                You've taken an important step today. Keep going! 🚀
            </p>
        </div>
        """, unsafe_allow_html=True)
        
        # Start new interview
        if st.button("🔄 Start New Interview Session", use_container_width=True):
            keys_to_keep = []  # Keep database and nav state
            for key in list(st.session_state.keys()):
                if key not in keys_to_keep:
                    del st.session_state[key]
            st.rerun()