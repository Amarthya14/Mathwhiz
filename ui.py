"""ui.py — how things look. No logic here, only small display helpers.

All text from the student or the AI is passed through html.escape before it goes into HTML,
so a line like "x < 3" or a weird AI reply can't break the page.
"""
import html

import streamlit as st

CSS = """
<style>
.block-container {padding-top: 2rem; max-width: 1150px;}
.hero h1 {font-size: 2.3rem; margin-bottom: 0.2rem;}
.hero p {font-size: 1.05rem; color: #6b5a4e; margin: 0 0 4px;}
.hero p.tag {font-size: 1.35rem; color: #F26B3A;}
.how {display: flex; gap: 12px; margin: 18px 0 8px;}
.how div {flex: 1; background: #FFEFE0; border-radius: 14px; padding: 14px 16px; font-size: 0.95rem;}
.how b {display: block; font-size: 1.05rem; margin-bottom: 2px;}
.steps {display: flex; gap: 8px; margin: 6px 0 18px; flex-wrap: wrap;}
.step {padding: 6px 14px; border-radius: 999px; background: #F1E6DA; color: #8a7a6d; font-size: 0.9rem;}
.step.now {background: #F26B3A; color: white; font-weight: 600;}
.step.done {background: #CDEBD3; color: #23643a;}
.line {font-family: ui-monospace, Consolas, monospace; padding: 9px 14px; border-radius: 10px; margin: 6px 0; font-size: 1.02rem;}
.line .n {font-family: sans-serif; font-size: 0.8rem; opacity: 0.7; margin-right: 10px;}
.q {background: #F1E6DA;}
.ok {background: #E3F4E7; border-left: 5px solid #34a853;}
.bad {background: #FDE3E0; border-left: 5px solid #e5382c; font-weight: 600;}
.bad .tag {font-family: sans-serif; font-weight: 400; color: #c0392b; font-size: 0.85rem; margin-left: 8px;}
.hint {background: #FFF4D6; border: 1px solid #F5D37A; border-radius: 14px; padding: 12px 16px; margin: 8px 0;}
.hint .top {font-size: 0.8rem; color: #9a7b1c; font-weight: 600; letter-spacing: 0.03em;}
.dots {letter-spacing: 3px; margin-left: 6px;}
.judge {font-size: 0.8rem; color: #8a7a6d; margin: 2px 0 10px;}
</style>
"""

STEPS = ["📸 Upload", "👀 Confirm", "🔍 Fix the line", "🎉 Done"]
STAGE_INDEX = {"upload": 0, "confirm": 1, "tutor": 2, "done": 3}


def setup():
    st.markdown(CSS, unsafe_allow_html=True)


def hero():
    st.markdown("""<div class="hero"><h1>📐 MathWhiz</h1>
<p class="tag"><b>Where mistakes become learning.</b></p>
<p>Find the line. Fix it yourself. Like a teacher pointing at one line in your notebook, not a machine printing the answer.</p></div>
<div class="how">
<div><b>📸 1. Snap</b>Take a photo of the question and your working.</div>
<div><b>🔍 2. Spot</b>I find the exact line where your thinking went wrong.</div>
<div><b>💡 3. Fix it yourself</b>Small hints, only as many as you need. No answers given away.</div>
</div>""", unsafe_allow_html=True)


def stepper(stage: str):
    now = STAGE_INDEX[stage]
    pills = "".join(
        f'<span class="step {"now" if i == now else "done" if i < now else ""}">{name}</span>'
        for i, name in enumerate(STEPS))
    st.markdown(f'<div class="steps">{pills}</div>', unsafe_allow_html=True)


def pretty(text: str) -> str:
    """Show maths the way it looks in a notebook: x^2 → x², sqrt(5) → √(5), pi → π, * → ×."""
    for a, b in [("^2", "²"), ("^3", "³"), ("sqrt", "√"), ("pi", "π"), ("*", " × ")]:
        text = text.replace(a, b)
    return text


def line(i: int, text: str, status: str):
    """status: 'q' (the question), 'ok' (correct line) or 'bad' (where thinking broke)."""
    label = "Question" if status == "q" else f"Line {i}"
    tag = '<span class="tag">← your thinking broke here</span>' if status == "bad" else ""
    icon = {"q": "", "ok": "✓ ", "bad": "✗ "}[status]
    st.markdown(f'<div class="line {status}"><span class="n">{icon}{label}</span>{html.escape(pretty(text))}{tag}</div>',
                unsafe_allow_html=True)


def hint(n: int, text: str, total: int = 4):
    dots = "●" * n + "○" * (total - n)
    st.markdown(f'<div class="hint"><div class="top">HINT {n} OF {total}<span class="dots">{dots}</span></div>'
                f'{html.escape(text)}</div>', unsafe_allow_html=True)


def judged_by(who: str):
    text = "Checked by SymPy, an exact maths engine" if who == "SymPy" else "Checked by AI (this kind of question can't be checked exactly)"
    st.markdown(f'<div class="judge">{text}</div>', unsafe_allow_html=True)


def history(items: list):
    """Sidebar list of questions finished in this session, with the mistake made in each."""
    if not items:
        return
    st.markdown("#### 📒 Your mistakes this session")
    for item in reversed(items):  # newest first
        mistakes = ", ".join(item["mistakes"]) or "no mistakes"
        hints = f'{item["hints"]} hint' + ("" if item["hints"] == 1 else "s")
        st.markdown(f'<div class="line ok"><span class="n">✓</span>{html.escape(pretty(item["question"]))}'
                    f'<br><span class="n">{html.escape(mistakes)} · {hints}</span></div>', unsafe_allow_html=True)


def finish_message(hints_used: int) -> str:
    """Different praise for the quick student and the student who kept going."""
    if hints_used == 0:
        return "🎉 Perfect working — every line was right!"
    if hints_used == 1:
        return "🎉 Sharp! One nudge was all you needed, and you fixed it yourself."
    return "🎉 You didn't give up, and you reached the answer yourself. That's how maths is learned."
