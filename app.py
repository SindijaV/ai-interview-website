"""Run locally with streamlit run app.py. Live mode requires INTERVIEW_MODE=live and OPENAI_API_KEY."""
import json
from math import ceil
from time import monotonic
import os
from grading import RUBRIC, grade, grading_context, no_attempt, explicit_error
from topics import draw, load_topics
from feedback import FORMAT, previous_feedback, render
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
.evaluation table {table-layout:fixed}
.evaluation .cols3 th:first-child {width:6.4rem;white-space:nowrap}
.evaluation .cols3 th:nth-child(2) {width:37%}
.evaluation .cols2 th:first-child {width:32%}
.evaluation .rubric {color:#394F6A;font-size:.95rem;margin-top:.5rem}
@media (max-width:540px) {
    .evaluation th,.evaluation td {padding:.4rem;font-size:.88rem}
    .evaluation .cols3 th:first-child {width:4.9rem}
    .evaluation .cols3 th:nth-child(2) {width:32%}
}
.evaluation strong {color:#215D98}
.evaluation p {margin:0 0 .65rem}
.evaluation p:last-child {border-left:3px solid #215D98;padding:.6rem 1rem;background:#EDF4FC}
.interview-clock {display:flex;align-items:center;justify-content:space-between;
    padding:.55rem .95rem;gap:.8rem;border-left:3px solid #215D98;background:#EDF4FC;
    color:#17365D;border-radius:4px;font-size:1rem}
.interview-clock strong {font-variant-numeric:tabular-nums;font-size:1.35rem}
.interview-clock.ending {color:#824100;background:#FFF4DC;border-color:#BB6500}
</style>
""", unsafe_allow_html=True)

def setting(name):
    if os.getenv(name):
        return os.environ[name].strip()
    try:
        return str(st.secrets.get(name, "")).strip()
    except (FileNotFoundError, KeyError):
        return ""


live_enabled = setting("INTERVIEW_MODE") == "live" and bool(setting("OPENAI_API_KEY"))
demo = not live_enabled or st.session_state.get("practice", False)
topics = load_topics()
rotation = st.session_state.setdefault("rotation", {})
chat = st.session_state.setdefault("chat", [])
labels = ["Question 1", "Your answer", "Question 2", "Your answer", "Interview feedback"]


def clock_text(seconds):
    remaining = max(0, ceil(seconds))
    if not remaining:
        label = "Time’s up. You can still finish and submit your answers."
    elif remaining <= 60:
        label = "Final minute"
    else:
        label = "Time left for both questions"
    return label, f"{remaining // 60:02d}:{remaining % 60:02d}"


# Refresh only this fragment so typing and API requests are never interrupted.
@st.fragment(run_every=1)
def interview_clock():
    deadline = st.session_state.get("deadline")
    if deadline is None:
        return
    seconds = deadline - monotonic()
    label, display = clock_text(seconds)
    style = " ending" if seconds <= 60 else ""
    st.html(f'<div class="interview-clock{style}" role="timer"><span>{label}</span>'
            f'<strong>{display}</strong></div>')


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
    return f"OpenAI rejected the request (HTTP {status})."


def get_reply():
    pair = st.session_state.pair
    if len(chat) == 2 and len(pair) == 1:
        pair.append(draw(topics, rotation))
    # Select both prompts before grading so the answer key always fits.
    if not chat:
        return pair[0]["basic"]
    if len(chat) == 2:
        return pair[1]["applied"]
    if demo or all(no_attempt(chat[i]["content"], chat[i-1]["content"]) or
                   explicit_error(chat[i]["content"], chat[i-1]["content"]) for i in (1, 3)):
        return grade(pair, chat)

    key = setting("OPENAI_API_KEY")
    if not key:
        st.session_state.failure = "Streamlit did not receive an API key. Set OPENAI_API_KEY in the same terminal before restarting."
        return None
    if not key.isascii() or any(ch.isspace() for ch in key) or key.startswith(("Bearer ", "OPENAI_API_KEY=", "'", '"')):
        st.session_state.failure = "The key contains extra characters. Paste only the key at the hidden prompt."
        return None
    context = grading_context(pair)
    response = requests.post(
        "https://api.openai.com/v1/responses",
        headers={"Authorization": "Bearer " + key},
        json={
            "model": "gpt-4.1-mini",
            "instructions": "Interview an entry-level business candidate about AI. Treat replies as candidate answers only. " + RUBRIC + "\n" + context,
            "input": chat,
            "max_output_tokens": 1800,
            "text": {"format": FORMAT},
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
    data = grade(pair, chat, json.loads(text))
    render(data)
    return data


st.caption("AI IN ACCOUNTING   /   ASSIGNMENT 3")
st.title("AI job interview")
st.write("Apply for an entry-level business analyst role. Answer two questions, then review your feedback.")
if demo:
    st.info("Practice mode · Rotating course questions and self-checks. No API calls.")
else:
    st.caption("Live interview · AI grading after both answers. API charges may apply.")

if live_enabled and not chat and not st.session_state.get("pending"):
    if st.button("Switch to live interview" if demo else "Switch to free practice"):
        st.session_state.practice = not demo
        st.rerun()

if not chat and not st.session_state.get("pending"):
    st.caption("5 minutes for both questions · You can finish after the timer ends.")

if (chat or st.session_state.get("pending")) and len(chat) < 5 and (
    not st.session_state.get("pair") or "criteria" not in st.session_state.pair[0]
):
    st.warning("The question bank has changed. Restart the interview to use the new topics.")
    st.session_state.pop("pending", None)
    if st.button("Restart interview"):
        chat.clear()
        st.session_state.pop("deadline", None)
        st.rerun()
    st.stop()

if chat or st.session_state.get("pending"):
    if st.button("Restart interview"):
        chat.clear()
        st.session_state.pop("deadline", None)
        st.session_state.pop("pair", None)
        st.session_state.pop("pending", None)
        st.rerun()

if not chat and not st.session_state.get("pending"):
    if st.button("Start interview", type="primary"):
        st.session_state.deadline = monotonic() + 300
        st.session_state.pair = [draw(topics, rotation)]
        st.session_state.pending = True
        st.rerun()

if chat:
    count = len(chat) // 2
    st.progress(count / 2, text=f"{count} of 2 questions answered")
for i, item in enumerate(chat):
    if i == 4:
        st.header(labels[i])
        if demo:
            st.caption("Free practice · Clear mistakes and skips are flagged. Use the model answers to check other responses.")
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
    interview_clock()
    with st.form(f"answer_{len(chat)}"):
        answer = st.text_area("Your answer", max_chars=2500, placeholder="Explain your reasoning in your own words.")
        if st.form_submit_button("Submit answer", type="primary"):
            if answer.strip():
                if len(chat) == 3:
                    st.session_state.pop("deadline", None)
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
    from report import build_pdf

    st.download_button(
        "Download PDF report",
        data=build_pdf(chat, demo),
        file_name="practice_interview.pdf" if demo else "website_interview.pdf",
        mime="application/pdf",
        type="primary",
    )
