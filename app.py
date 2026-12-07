import json
import os
import streamlit as st
from dotenv import load_dotenv
from groq import Groq

load_dotenv()

DEFAULT_MODEL = "openai/gpt-oss-120b"

st.set_page_config(page_title="AI Quiz Generator", page_icon="🧠", layout="centered")
st.title("🧠 AI Quiz Generator")
st.caption(f"Powered by Groq (`{DEFAULT_MODEL}`) + Streamlit")

# Get API key from environment/.env or sidebar input
env_key = os.getenv("GROQ_API_KEY", "")
api_key = st.sidebar.text_input(
    "Groq API Key",
    value=env_key,
    type="password",
    help="Get a free API key from console.groq.com",
)
model_name = st.sidebar.selectbox(
    "Model",
    options=[DEFAULT_MODEL, "llama-3.1-8b-instant"],
    index=0,
)

if not api_key:
    st.info("Enter your Groq API key in the sidebar or set `GROQ_API_KEY` in a `.env` file to start.")
    st.stop()

client = Groq(api_key=api_key)

# Quiz configuration form
with st.form("quiz_config"):
    topic = st.text_input("Quiz Topic", placeholder="e.g., World Capitals, Python Basics, Photosynthesis")
    col1, col2 = st.columns(2)
    with col1:
        num_questions = st.slider("Number of Questions", min_value=3, max_value=10, value=5)
    with col2:
        difficulty = st.selectbox("Difficulty", ["Easy", "Medium", "Hard"], index=1)
    submitted = st.form_submit_button("Generate Quiz", type="primary")


def generate_quiz_questions(quiz_topic: str, count: int, level: str, model: str) -> list[dict]:
    prompt = f"""Create {count} multiple-choice quiz questions about "{quiz_topic}" at a "{level}" difficulty level.

Return ONLY valid JSON matching this exact structure (no markdown fences, no extra text):
{{
  "questions": [
    {{
      "question": "Question text here?",
      "options": ["Option A", "Option B", "Option C", "Option D"],
      "answer": "Option A",
      "explanation": "Brief explanation of why this option is correct."
    }}
  ]
}}

Rules:
- Each question must have exactly 4 distinct options.
- "answer" must match one of the strings in "options" character-for-character.
"""
    completion = client.chat.completions.create(
        model=model,
        temperature=0.4,
        response_format={"type": "json_object"},
        messages=[
            {"role": "system", "content": "You are a helpful quiz generator that outputs strict JSON."},
            {"role": "user", "content": prompt},
        ],
    )
    raw_content = completion.choices[0].message.content or "{}"
    data = json.loads(raw_content)
    questions = data.get("questions", [])
    if not isinstance(questions, list) or not questions:
        raise ValueError("Model returned an empty or invalid question list.")
    return questions


if submitted:
    if not topic.strip():
        st.warning("Please enter a quiz topic first.")
    else:
        with st.spinner(f"Generating your quiz with {model_name}..."):
            try:
                st.session_state.quiz_questions = generate_quiz_questions(
                    topic.strip(), num_questions, difficulty, model_name
                )
                st.session_state.submitted_answers = False
            except Exception as exc:
                st.error(f"Could not generate quiz: {exc}")

# Render interactive quiz if available
if "quiz_questions" in st.session_state and st.session_state.quiz_questions:
    questions = st.session_state.quiz_questions
    st.divider()
    st.subheader("Take the Quiz")

    user_selections = {}
    for idx, q in enumerate(questions):
        q_text = q.get("question", f"Question {idx + 1}")
        options = q.get("options", [])
        if len(options) == 4:
            user_selections[idx] = st.radio(
                f"**Q{idx + 1}.** {q_text}",
                options=options,
                index=None,
                key=f"q_{idx}",
            )

    if st.button("Submit Answers"):
        st.session_state.submitted_answers = True

    if st.session_state.get("submitted_answers"):
        score = 0
        st.divider()
        st.subheader("Results")
        for idx, q in enumerate(questions):
            correct = q.get("answer")
            chosen = user_selections.get(idx)
            explanation = q.get("explanation", "")
            if chosen == correct:
                score += 1
                st.success(f"**Q{idx + 1}:** Correct! ({correct})")
            else:
                st.error(f"**Q{idx + 1}:** Your answer: `{chosen or 'None'}` | Correct answer: `{correct}`")
            if explanation:
                st.caption(f"Explanation: {explanation}")

        st.metric("Final Score", f"{score} / {len(questions)}")
