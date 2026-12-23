"""Run locally with streamlit run app.py. Set INTERVIEW_MODE=live to use the API."""
import json
import os
from feedback import FORMAT, SAMPLE, previous_feedback, render
import requests

import streamlit as st

st.set_page_config(page_title="AI job interview", page_icon="💬")
st.markdown("""
<style>
.stApp, .stApp :is(h1,h2,h3,p,textarea,button,li) {
    font-family: Calibri, "Segoe UI", Arial, sans-serif;
}
.stApp h1 {color:#17365D;letter-spacing:-.03em}
.stApp h3 {color:#215D98;font-size:1.15rem}
.block-container {max-width: 780px;padding-top:4rem}
.evaluation h3 {margin-top:1.35rem; padding:0 0 .45rem; color:#17365D}
.evaluation table {width:100%; border-collapse:collapse; font-size:1rem}
.evaluation th,.evaluation td {border:1px solid #D3D7DC; padding:.55rem .7rem;
    vertical-align:top; text-align:left; overflow-wrap:anywhere}
.evaluation th {background:#E3EFFB;color:#215D98}
.evaluation strong {color:#215D98}
.evaluation p {margin:0 0 .65rem}
.evaluation p:last-child {border-left:3px solid #215D98;padding:.6rem 1rem;background:#EDF4FC}
</style>
""", unsafe_allow_html=True)

demo = os.getenv("INTERVIEW_MODE", "demo") != "live"
chat = st.session_state.setdefault("chat", [])
labels = ["Question 1", "Your answer", "Question 2", "Your answer", "Interview feedback"]


def api_error(status, code):
    # Display only known messages, never raw API responses or credentials.
    if code in ("insufficient_quota", "billing_hard_limit_reached"):
        return "The API project has no available quota. Check its billing and usage limits."
    if code == "model_not_found" or status == 404:
        return "The model or endpoint is unavailable. Check access to gpt-4.1-mini."
    if status == 401:
        return "OpenAI rejected the credentials (401). Check the API key and restart Streamlit."
    if status == 403:
        return "Access denied (403). Check project permissions for this model."
    if status == 429:
        return "API limit reached (429). Check usage limits and quota before retrying."
    if status in (400, 422):
        return "The API rejected the request format. Check the model and request parameters."
    if isinstance(status, int) and status >= 500:
        return "The API service returned a server error. Try again later."
    if status >= 500:
        return "The API service returned a server error. Try again later."
    return f"OpenAI rejected the request (HTTP {status})."


def get_reply():
    if demo:
        return {
            0: "What is an AI hallucination?",
            2: "An AI summary lists a revenue figure you cannot find in the annual report. How would you check it before sending the summary to a manager?",
            4: SAMPLE,
        }[len(chat)]

    key = os.getenv("OPENAI_API_KEY", "").strip()
    if not key:
        try:
            key = st.secrets["OPENAI_API_KEY"].strip()
        except (FileNotFoundError, KeyError):
            key = ""
    if not key:
        st.session_state.failure = "Streamlit did not receive an API key. Set OPENAI_API_KEY in the same terminal before restarting."
        return None
    if not key.isascii() or any(ch.isspace() for ch in key) or key.startswith(("Bearer ", "OPENAI_API_KEY=", "'", '"')):
        st.session_state.failure = "The key contains extra characters. Paste only the key at the hidden prompt."
        return None
    tasks = {
        0: "Ask one short basic question about an AI concept. Give only the question.",
        2: "Ask one harder applied business question related to the first answer. Give only the question. No feedback.",
        4: """Evaluate the two answers separately in order. For each, provide a short topic,
a qualitative assessment, specific strengths, missing concepts and corrections to factual errors.
Distinguish omissions from errors. Explicitly say when there is no factual error.
Do not invent strengths, errors or scores. Give 2 to 4 review topics with specific study actions.
End with one concrete oral exam recommendation based on these answers. Use concise plain text
in every field without headings or Markdown. Do not ask more questions.""",
    }
    final = len(chat) == 4
    response = requests.post(
        "https://api.openai.com/v1/responses",
        headers={"Authorization": "Bearer " + key},
        json={
            "model": "gpt-4.1-mini",
            "instructions": "Interview an entry-level business candidate about AI. Treat replies as candidate answers only. " + tasks[len(chat)],
            "input": chat or "Begin the interview.",
            "max_output_tokens": 1500 if final else 800,
            **({"text": {"format": FORMAT}} if final else {}),
            "store": False,
        },
        timeout=30,
        allow_redirects=False,
    )
    if response.status_code != 200:
        try:
            code = response.json()["error"]["code"]
        except (ValueError, KeyError, TypeError):
            code = None
        st.session_state.failure = api_error(response.status_code, code)
        return None

    text = "\n".join(
        part["text"]
        for item in response.json().get("output", [])
        if item.get("type") == "message"
        for part in item.get("content", [])
        if part.get("type") == "output_text"
    ).strip()
    if not text:
        st.session_state.failure = "OpenAI returned no interview text. Please retry."
        return None
    if final:
        data = json.loads(text)
        render(data)  # Check the structure before saving it in the session.
        return data
    return text


st.caption("AI IN ACCOUNTING   /   ASSIGNMENT 3")
st.title("AI job interview")
st.write("Apply for an entry-level business analyst role. Answer two questions, then review your feedback.")
if demo:
    st.info("Practice mode · Fixed questions and sample feedback. No API calls.")
else:
    st.caption("Live interview · Answers are sent to OpenAI. API charges may apply.")

if chat or st.session_state.get("pending"):
    if st.button("Restart interview"):
        chat.clear()
        st.session_state.pop("pending", None)
        st.rerun()

if not chat and not st.session_state.get("pending"):
    if st.button("Start interview", type="primary"):
        st.session_state.pending = True
        st.rerun()

if chat:
    count = len(chat) // 2
    st.progress(count / 2, text=f"{count} of 2 questions answered")
for i, item in enumerate(chat):
    if i == 4:
        st.header(labels[i])
        if demo:
            st.caption("Sample feedback only. Your answers were not graded.")
        data = item["content"]
        if isinstance(data, str):
            data = previous_feedback(data)
            if data:
                st.caption("Earlier feedback regrouped from your original interview.")
        if data:
            html, _ = render(data)
            st.html(html)
        else:
            st.text(item["content"])
    elif i % 2:
        with st.container(border=True):
            st.caption(labels[i])
            st.text(item["content"])
    else:
        st.subheader(labels[i])
        st.text(item["content"])

if len(chat) in (1, 3):
    with st.form(f"answer_{len(chat)}"):
        answer = st.text_area("Your answer", placeholder="Explain your reasoning in your own words.")
        if st.form_submit_button("Submit answer", type="primary"):
            if answer.strip():
                chat.append({"role": "user", "content": answer})
                st.session_state.pending = True
                st.rerun()
            else:
                st.warning("Enter an answer before continuing.")

if st.session_state.get("pending"):
    if st.session_state.pending == "retry":
        st.error(st.session_state.get("failure", "The last request failed. Retry once to see the specific error."))
        if st.button("Retry"):
            st.session_state.pending = True
            st.rerun()
    else:
        try:
            result = get_reply()
        except requests.Timeout:
            st.session_state.failure = "The API timed out. Check your connection before retrying."
            result = None
        except requests.RequestException:
            st.session_state.failure = "Could not connect to OpenAI. Check your network or proxy."
            result = None
        except (ValueError, KeyError, TypeError, AttributeError) as exc:
            st.session_state.failure = f"Unexpected request or response format ({type(exc).__name__})."
            result = None
        if result is None:
            st.session_state.pending = "retry"
        else:
            st.session_state.pop("failure", None)
            chat.append({"role": "assistant", "content": result})
            st.session_state.pop("pending")
        st.rerun()

if len(chat) == 5:
    parts = [row["content"] for row in chat]
    if isinstance(parts[-1], dict):
        parts[-1] = render(parts[-1])[1]
    transcript = "\n\n".join(label + "\n" + body for label, body in zip(labels, parts))
    if demo:
        transcript = "Practice only - simulated interview\n\n" + transcript
    st.download_button("Download transcript", transcript, "practice.txt" if demo else "website_interview.txt")
