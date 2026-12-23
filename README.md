# AI job interview website

Run `streamlit run app.py` from this folder after installing `requirements.txt`. Practice mode works without an API key. Start an interview, answer two questions and compare your answers with the course notes. Use **Restart interview** to continue the rotation in the same session. Reloading the browser can reset progress.

## Course coverage

The bank contains 34 sections from IBM Technology, Anthropic Academy and Karpathy. Each line in `questions.txt` corresponds to one section in source order and contains a numbered reference paragraph, a basic question and a business scenario. A full cycle uses all 34 sections. The two question styles swap in the next cycle for completed pairs.

## Live interviews

Set `INTERVIEW_MODE` to `live` and supply `OPENAI_API_KEY` in Streamlit Secrets or the local environment. Keep the key out of Git. Anyone with access to the site can start a live interview and use the owner's API credits. Visitors can switch to free practice before starting. Without a key, only practice is available.

Live mode sends selected notes and the conversation to OpenAI. Each completed interview normally uses three requests. Avoid confidential data. After the second answer and feedback, choose **Download PDF report** before closing the session. Both modes generate an A4 report in memory using the bundled Carlito fonts.
