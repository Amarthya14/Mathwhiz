"""tutor.py — the "teacher".

Given the student's lines and WHICH line broke, the AI explains the kind of mistake
and writes a ladder of 4 hints, each giving a bit more help.
It never decides correctness when SymPy can — see checker.py.
"""
import re

import checker
from reader import ask_gemini

SAFE_HINT = "Go back to the highlighted line and redo just that one step slowly. What rule are you using?"


def _ask_json(client, prompt: str) -> dict:
    return ask_gemini(client, prompt, temperature=0.3)


def _numbered(lines):
    return "\n".join(f"Line {i}: {s}" for i, s in enumerate(lines))


def diagnose(client, question: str, lines: list, wrong: int | None, language: str = "English") -> dict:
    """lines[0] is the question's equation, lines[1:] are the student's steps.

    wrong = index of the first broken line found by SymPy, or None if SymPy couldn't decide
    (e.g. a word problem). In that case the AI picks the line and we label it "AI-judged".

    Returns {"wrong_line": int, "mistake": str, "hints": [4 strings], "judged_by": "SymPy"|"AI"}.
    """
    if wrong is not None:
        task = (f"A maths checker proved Line {wrong} is the FIRST wrong line: it does not follow "
                f"from Line {wrong - 1}. Explain this mistake.")
    else:
        task = "Find the FIRST line where the student's thinking went wrong. If every line is correct, use -1."

    prompt = f"""You are a friendly Class 10 maths teacher. Speak simply and respectfully; no pet names like "dear" or "beta". A student attempted:
Question: {question}
{_numbered(lines)}

{task}

Write 4 hints, each giving a bit more help than the last:
1. Point at the line only, e.g. "Compare Line 2 and Line 3. Something changed that shouldn't have."
2. Name the rule or concept involved, as a question.
3. A tiny similar example with DIFFERENT numbers that shows the rule.
4. Do ONLY that one broken step correctly, then ask the student to continue.

Strict rules: NEVER state the final answer of the question. Speak to the student as "you".
Keep each hint under 40 words. Write the hints and mistake in {language}.

Return JSON: {{"wrong_line": <int>, "mistake": "<short name of the mistake>", "hints": ["", "", "", ""]}}"""

    result = _ask_json(client, prompt)
    if wrong is not None:
        result["wrong_line"] = wrong  # SymPy's verdict wins over the AI's
    result["judged_by"] = "SymPy" if wrong is not None else "AI"

    # Answer guard: in code, not just in the prompt. A hint that gives away the answer is replaced.
    answer = checker.correct_answer(lines[0])
    result["hints"] = [SAFE_HINT if checker.leaks_answer(h, answer) else h for h in result["hints"][:4]]
    return result


UNITS = r"(mm|cm|km|kg|ml|rs|₹|m|g|l)"


def missing_units(question: str, final_line: str):
    """If the question uses a unit (cm, kg, ₹...) but the final answer has none, return the unit to remind
    the student about, e.g. "cm²" for an area. Otherwise None."""
    found = re.search(r"\d\s*" + UNITS + r"\b", question, flags=re.I)
    if not found or re.search(r"\d\s*" + UNITS + r"\b", final_line, flags=re.I):
        return None
    unit = found.group(1)
    if "area" in question.lower():
        unit += "²"
    elif "volume" in question.lower():
        unit += "³"
    return unit


def is_finished(client, question: str, lines: list) -> bool:
    """Has the student reached the correct final answer? SymPy first, AI only as fallback."""
    verdict = checker.is_solved(lines[-1], checker.correct_answer(lines[0]))
    if verdict is not None:
        return verdict
    result = _ask_json(client, f"""Question: {question}
Student's working:
{_numbered(lines)}
Is the last line a correct, complete final answer to the question? Return JSON: {{"finished": true or false}}""")
    return bool(result.get("finished"))


def check_line(client, previous: str, new: str) -> bool:
    """Does the student's new line correctly follow from the previous one?
    SymPy first; only if it can't decide do we ask the AI for a yes/no."""
    verdict = checker.equivalent(previous, new)
    if verdict is not None:
        return verdict
    result = _ask_json(client, f"""Does this maths line correctly follow from the previous one?
Previous: {previous}
New: {new}
Return JSON: {{"follows": true or false}}""")
    return bool(result.get("follows"))
