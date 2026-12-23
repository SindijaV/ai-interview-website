# AI job interview website

Run `streamlit run app.py` from this folder after installing `requirements.txt`. Practice mode works without an API key. Start an interview, answer two questions and compare your answers with the course notes. Use **Restart interview** to continue the rotation in the same session. Reloading the browser can reset progress.

## Course coverage

The bank contains 34 sections from IBM Technology, Anthropic Academy and Karpathy. Each line in `questions.txt` corresponds to one section in source order and contains a numbered reference paragraph, a basic question and a business scenario. A full cycle uses all 34 sections. The two question styles swap in the next cycle for completed pairs.

## Live interviews

In Streamlit Secrets or the local environment, set `INTERVIEW_MODE` to `live`, set a strong unique `INTERVIEW_PASSWORD` and supply `OPENAI_API_KEY`. Never commit these values. Share only the interview password privately with intended users. Select **Unlock live interview** before starting. The password controls access to the paid mode, not a spending limit. Return to practice after use.

Live mode sends selected notes and the conversation to OpenAI. Each completed interview normally uses three requests. Avoid confidential data. Download the transcript before closing the session.
