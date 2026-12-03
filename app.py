"""app.py — the screen (Streamlit).

Flow:  1 Upload photo  →  2 Confirm what the AI read  →  3 Fix the highlighted line with hints  →  4 Done
Run with:  streamlit run app.py
"""
import os

from dotenv import load_dotenv

load_dotenv()  # read .env FIRST, so GEMINI_API_KEY and GEMINI_MODEL are set before our modules load

import streamlit as st  # noqa: E402
from google import genai  # noqa: E402
from google.genai import errors  # noqa: E402
from PIL import ImageDraw  # noqa: E402

import checker  # noqa: E402
import reader  # noqa: E402
import tutor  # noqa: E402
import ui  # noqa: E402

st.set_page_config(page_title="MathWhiz", page_icon="📐", layout="wide")
ui.setup()
S = st.session_state  # short name for Streamlit's per-user memory


def get_api_key():
    """The key is set ONCE by whoever runs the app, never by students.
    Running locally: .env file.  Deployed on Streamlit Cloud: the app's Secrets settings."""
    try:
        key = st.secrets.get("GEMINI_API_KEY", "")
    except Exception:  # no secrets file at all (normal when running locally)
        key = ""
    key = key or os.getenv("GEMINI_API_KEY", "")
    return "" if key in ("", "your_key_here") else key


def start_over():
    history = S.get("history", [])  # keep this session's mistake log when starting a new question
    S.clear()
    S.history = history
    S.stage = "upload"


if "stage" not in S:
    start_over()

api_key = get_api_key()
if not api_key:  # only the person setting up the app ever sees this
    st.error("The tutor isn't set up yet. If you're a student, please tell your teacher.")
    with st.expander("Setup instructions (for the person running this app)"):
        st.markdown("Put your Gemini key in a `.env` file next to `app.py`:\n\n"
                    "`GEMINI_API_KEY=AIza...`\n\nFree key: https://aistudio.google.com/apikey. "
                    "Then restart the app. When deployed on Streamlit Cloud, add it under **Settings → Secrets** instead.")
    st.stop()
client = genai.Client(api_key=api_key)

# ---------- Sidebar: things a student may choose ----------
with st.sidebar:
    st.markdown("### 📐 MathWhiz")
    language = st.selectbox("Hints in", ["English", "Hindi", "Kannada", "Tamil", "Telugu"])
    st.button("Start over", on_click=start_over)


def draw_box(img, box):
    """Draw a red box around one line of the student's work. box = [ymin, xmin, ymax, xmax] on a 0-1000 scale."""
    out = img.copy()
    if box and len(box) == 4:
        w, h = out.size
        ymin, xmin, ymax, xmax = box
        ImageDraw.Draw(out).rectangle([xmin * w / 1000 - 8, ymin * h / 1000 - 8, xmax * w / 1000 + 8, ymax * h / 1000 + 8],
                                      outline="red", width=5)
    return out


def start_tutoring(wrong):
    """SymPy found (or the AI picked) the broken line: get the mistake + hint ladder."""
    S.diag = tutor.diagnose(client, S.question, S.lines, wrong, language)
    S.level = 0          # index of the highest hint showing (0 = first hint)
    S.hints_used += 1    # the first hint is shown straight away
    S.mistakes.append(S.diag["mistake"])  # remembered for the "Your mistakes this session" list


def show_page():
    if S.stage == "upload":
        ui.hero()
    else:
        st.markdown("## 📐 MathWhiz")
    ui.stepper(S.stage)

    # ---------- 1. Upload ----------
    if S.stage == "upload":
        photo = st.file_uploader("Photo of your question and working", type=reader.ALLOWED_TYPES)
        if photo and st.button("Read my working", type="primary"):
            try:
                S.img = reader.load_image(photo.getvalue())
            except Exception:
                st.error("Couldn't open that image. Please upload a JPG, PNG, WEBP or HEIC photo.")
                st.stop()
            with st.spinner("Reading your handwriting..."):
                S.read = reader.read_attempt(client, S.img)
            S.stage = "confirm"
            st.rerun()

    # ---------- 2. Confirm what was read (so a reading error isn't blamed on the student) ----------
    elif S.stage == "confirm":
        left, right = st.columns([1, 1], gap="large")
        left.image(S.img, width="stretch")
        with right:
            st.subheader("Did I read your working correctly?")
            st.caption("Fix anything I misread. Don't fix your own mistakes — I'm here to find those!")
            question = st.text_input("Question", S.read.get("question", ""))
            question_math = st.text_input("Equation to solve", S.read.get("question_math", ""))
            steps_text = st.text_area("Your working, one line per row", "\n".join(s["text"] for s in S.read["steps"]), height=180)
            check = st.button("Yes, check my working", type="primary")

        if check:
            S.question = question
            steps = [s for s in steps_text.splitlines() if s.strip()]
            S.lines = [question_math or question] + steps  # line 0 = the question itself
            S.boxes = [None] + [s.get("box") for s in S.read["steps"]] if len(steps) == len(S.read["steps"]) else [None] * len(S.lines)
            S.hints_used, S.attempts, S.mistakes = 0, 0, []

            wrong, verdicts = checker.first_wrong_step(S.lines)
            with st.spinner("Checking each line..."):
                if wrong is not None:
                    start_tutoring(wrong)
                elif None in verdicts:                    # SymPy couldn't check some lines → let the AI look
                    start_tutoring(None)
                else:
                    S.diag = None                         # every line follows correctly
                if S.diag and S.diag["wrong_line"] < 1:  # AI says nothing is wrong
                    S.diag = None
                if S.diag:  # keep only the correct lines; the student rewrites from the broken one
                    S.lines = S.lines[:S.diag["wrong_line"]] + [S.lines[S.diag["wrong_line"]]]
                S.stage = "done" if S.diag is None and tutor.is_finished(client, S.question, S.lines) else "tutor"
            st.rerun()

    # ---------- 3. Tutoring: point at the line, hint ladder, student fixes it ----------
    elif S.stage == "tutor":
        if S.get("flash"):  # message from the previous click (shown once)
            kind, text = S.pop("flash")
            getattr(st, kind)(text)
        left, right = st.columns([1, 1], gap="large")  # photo on the left, working + hints on the right

        if S.diag:  # we are fixing a broken line
            k = S.diag["wrong_line"]
            box = S.boxes[k] if k < len(S.boxes) else None
            left.image(draw_box(S.img, box), width="stretch")
            with right:
                for i, text in enumerate(S.lines):
                    ui.line(i, text, "q" if i == 0 else "ok" if i < k else "bad")
                ui.judged_by(S.diag["judged_by"])
                for i in range(S.level + 1):
                    ui.hint(i + 1, S.diag["hints"][i])

            with right.form("fix", clear_on_submit=True):
                new_line = st.text_input(f"✏️ Rewrite Line {k} correctly")
                submitted = st.form_submit_button("Check my line", type="primary")
            if S.level < 3 and right.button("I'm stuck — show the next hint"):
                S.level += 1
                S.hints_used += 1
                st.rerun()

            if submitted and new_line.strip():
                S.attempts += 1
                if tutor.check_line(client, S.lines[k - 1], new_line):
                    S.lines[k] = new_line
                    S.diag = None
                    S.stage = "done" if tutor.is_finished(client, S.question, S.lines) else "tutor"
                    S.flash = ("success", "✅ That's right! You fixed the mistake.")
                    st.rerun()
                else:
                    if S.level < 3:
                        S.level += 1
                        S.hints_used += 1
                    S.flash = ("warning", "Not quite — read the next hint.")
                    st.rerun()

        else:  # the broken line is fixed; student continues to the end, every line checked
            left.image(S.img, width="stretch")
            with right:
                for i, text in enumerate(S.lines):
                    ui.line(i, text, "q" if i == 0 else "ok")
                st.success("Everything so far is correct. Keep going — write your next line.")
            with right.form("next", clear_on_submit=True):
                new_line = st.text_input("✏️ Next line")
                submitted = st.form_submit_button("Check my line", type="primary")
            if submitted and new_line.strip():
                S.attempts += 1
                if tutor.check_line(client, S.lines[-1], new_line):
                    S.lines.append(new_line)
                    S.flash = ("success", "✅ Correct!")
                    if tutor.is_finished(client, S.question, S.lines):
                        S.stage = "done"
                else:  # a new mistake: point at it and start a fresh hint ladder
                    S.lines.append(new_line)
                    with st.spinner("Looking at that line..."):
                        start_tutoring(len(S.lines) - 1)
                st.rerun()

    # ---------- 4. Done ----------
    elif S.stage == "done":
        if not S.get("saved"):  # add this question to the session log (once)
            S.history = S.get("history", []) + [{"question": S.lines[0], "mistakes": S.mistakes, "hints": S.hints_used}]
            S.saved = True
        st.balloons()
        st.success(ui.finish_message(S.hints_used))
        unit = tutor.missing_units(S.question, S.lines[-1])
        if unit:  # right answer, but written without units
            st.warning(f"📏 Your answer is correct, but don't forget the units! Write **{unit}** after your answer.")
        a, b, c = st.columns(3)
        a.metric("Hints used", S.hints_used)
        b.metric("Attempts", S.attempts)
        c.metric("Lines checked", len(S.lines) - 1)
        for i, text in enumerate(S.lines):
            ui.line(i, text, "q" if i == 0 else "ok")
        st.button("Try another question", type="primary", on_click=start_over)


try:
    show_page()
    with st.sidebar:  # drawn last, so a question finished just now is already in the list
        ui.history(S.get("history", []))
except errors.APIError as e:  # Gemini still failing after retries: bad key, retired model, quota used up...
    st.error(f"Gemini error {e.code}: {e.message}  \nPlease wait a moment and try again.")
