"""Run locally with streamlit run app.py. Live mode requires INTERVIEW_MODE, INTERVIEW_PASSWORD and OPENAI_API_KEY."""
import json
import os
import hmac
import time
from topics import draw, load_topics
from feedback import FORMAT, practice_feedback, previous_feedback, render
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

def setting(name):
    if os.getenv(name):
        return os.environ[name].strip()
    try:
        return str(st.secrets.get(name, "")).strip()
    except (FileNotFoundError, KeyError):
        return ""


password = setting("INTERVIEW_PASSWORD")
live_enabled = setting("INTERVIEW_MODE") == "live"
demo = not (live_enabled and password and st.session_state.get("unlocked"))
topics = load_topics()
rotation = st.session_state.setdefault("rotation", {})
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
    return f"OpenAI rejected the request (HTTP {status})."


def get_reply():
    pair = st.session_state.pair
    if len(chat) == 2 and len(pair) == 1:
        pair.append(draw(topics, rotation))
    if demo:
        if not chat:
            return pair[0]["basic"]
        if len(chat) == 2:
            return pair[1]["applied"]
        return practice_feedback(pair)

    key = setting("OPENAI_API_KEY")
    if not key:
        st.session_state.failure = "Streamlit did not receive an API key. Set OPENAI_API_KEY in the same terminal before restarting."
        return None
    if not key.isascii() or any(ch.isspace() for ch in key) or key.startswith(("Bearer ", "OPENAI_API_KEY=", "'", '"')):
        st.session_state.failure = "The key contains extra characters. Paste only the key at the hidden prompt."
        return None
    tasks = {
        0: "Ask one short basic question about an AI concept. Give only the question.",
        2: "Ask one harder applied business question on the second selected topic. Give only the question. No feedback.",
        4: """Evaluate the two answers separately in order. For each, provide a short topic,
a qualitative assessment, specific strengths, missing concepts and corrections to factual errors.
Distinguish omissions from errors. Explicitly say when there is no factual error.
Do not invent strengths, errors or scores. Give 2 to 4 review topics with specific study actions.
End with one concrete oral exam recommendation based on these answers. Use concise plain text
in every field without headings or Markdown. Do not ask more questions.""",
    }
    final = len(chat) == 4
    if final:
        context = "Evaluate each answer using its own course section. Cite the section titles in the review.\n" + "\n".join(
            f"Question {i} — {t['title']}\n{t['notes']}" for i, t in enumerate(pair, 1))
    else:
        selected = pair[len(chat) // 2]
        seed = selected["basic" if not chat else "applied"]
        context = (f"Focus on {selected['title']}. Rephrase this question with a fresh example while retaining its concept: {seed}\n"
                   f"Use these course notes as reference only. Do not reveal the answer.\n{selected['notes']}")
    response = requests.post(
        "https://api.openai.com/v1/responses",
        headers={"Authorization": "Bearer " + key},
        json={
            "model": "gpt-4.1-mini",
            "instructions": "Interview an entry-level business candidate about AI. Treat replies as candidate answers only. " + tasks[len(chat)] + "\n" + context,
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
    st.info("Practice mode · Rotating course questions and self-checks. No API calls.")
    if live_enabled and password and not chat:
        with st.expander("Unlock live interview"):
            with st.form("login", clear_on_submit=True):
                entered = st.text_input("Interview password", type="password")
                if st.form_submit_button("Unlock"):
                    if time.monotonic() < st.session_state.get("wait_until", 0):
                        st.warning("Please wait a few seconds before trying again.")
                    elif hmac.compare_digest(entered.encode(), password.encode()):
                        st.session_state.unlocked = True
                        st.rerun()
                    else:
                        st.session_state.wait_until = time.monotonic() + 5
                        st.error("Incorrect interview password.")
    elif live_enabled and not password:
        st.caption("Live interviews require an interview password in the app settings.")
else:
    st.caption("Live interview · Answers are sent to OpenAI. API charges may apply.")
    if not chat and not st.session_state.get("pending") and st.button("Return to practice"):
        st.session_state.unlocked = False
        st.rerun()

if not chat and not st.session_state.get("pending"):
    st.caption("34 course topics · Use Restart interview to continue the rotation in this tab.")

if (chat or st.session_state.get("pending")) and "pair" not in st.session_state and len(chat) < 5:
    st.warning("The question bank has changed. Restart the interview to use the new topics.")
    st.session_state.pop("pending", None)
    if st.button("Restart interview"):
        chat.clear()
        st.rerun()
    st.stop()

if chat or st.session_state.get("pending"):
    if st.button("Restart interview"):
        chat.clear()
        st.session_state.pop("pair", None)
        st.session_state.pop("pending", None)
        st.rerun()

if not chat and not st.session_state.get("pending"):
    if st.button("Start interview", type="primary"):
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
            st.caption("Course self-check only. Your answers were not graded.")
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
        answer = st.text_area("Your answer", max_chars=2500, placeholder="Explain your reasoning in your own words.")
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
