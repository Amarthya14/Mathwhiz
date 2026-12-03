# MathWhiz

Where mistakes become learning.

MathWhiz is a maths tutor for Class 10 students. You upload a photo of a question and your handwritten attempt. It finds the line where your working went wrong, draws a red box around that line on your photo, and gives you hints until you can fix it yourself. It never gives you the final answer.

I built this for the Seekho AI Intern Stage 1 assignment.

**Demo video:** https://youtu.be/b8bOkWUAgu4

## Why I built it this way

When a student gets a question wrong, they usually understood most of it and slipped on one line: a sign, a bracket, a formula. A teacher fixes that by pointing at the line in the notebook. Most AI tools just print the full solution, the student copies it, and nothing is learnt.

So the goal was to copy what a teacher does. Find *their* broken line, help only as much as needed, and let them finish it.

## How it works

1. **Read the photo** (`reader.py`). Gemini turns the handwriting into a list of lines, and also tells me where each line sits on the page so I can draw the box.
2. **Confirm** (`app.py`). The student sees what was read and can fix any misreading. I added this because handwriting recognition makes mistakes, and it isn't fair to blame the student for the machine's error.
3. **Find the wrong line** (`checker.py`). This part doesn't use AI. SymPy checks every line against the one before it. If a line has a different solution from the line above, that's where the thinking broke. I didn't want an LLM deciding right or wrong, because LLMs make arithmetic mistakes.
4. **Hints** (`tutor.py`). Gemini names the mistake and writes 4 hints, each giving a bit more help:
   - point at the line
   - name the rule
   - a small example with different numbers
   - do only that one step
5. **Fix and finish.** The student rewrites the line, SymPy checks it, and they carry on line by line until the answer.

A student who gets it quickly is done after hint 1. A student who stays confused gets more help one level at a time, but still writes the rest of the solution themselves.

### Other details

- **The answer is blocked in code.** The prompt tells Gemini not to reveal the answer, but I also calculate the answer with SymPy and replace any hint that contains it. A prompt can be ignored; code can't.
- **NCERT style answers work.** π = 22/7, degrees (sin 30°), rounded values like √2 ≈ 1.41, and units like cm² are all accepted. Whole number answers are still checked exactly, so 99 is not accepted for 100.
- **Unit reminder.** If the answer is right but the units are missing, it says so.
- **Mistake log.** The sidebar lists the questions finished in this session, with the mistake and number of hints.
- **Hints in 5 languages:** English, Hindi, Kannada, Tamil and Telugu.
- **No API key for students.** The key is set once by whoever runs the app. A Class 10 student shouldn't need to know what an API key is.
- If SymPy can't check a line (word problems in sentences, proofs), Gemini decides instead, and the screen says "Checked by AI" so it's clear.

## Setup

You need Python 3.10 or newer.

```bash
git clone https://github.com/Amarthya14/mathwhiz.git
cd mathwhiz
python -m venv .venv
.venv\Scripts\activate          # Mac/Linux: source .venv/bin/activate
pip install -r requirements.txt
```

Get a free Gemini API key from https://aistudio.google.com/apikey, then:

```bash
copy .env.example .env          # Mac/Linux: cp .env.example .env
```

Open `.env` and put your key after `GEMINI_API_KEY=`. Then run:

```bash
streamlit run app.py
```

It opens at http://localhost:8501. On Windows you can also just double-click `start.bat`, which does all of the above.

The `.env` file is in `.gitignore`, so no key is committed. If you deploy it on Streamlit Cloud, put the key in the app's Secrets settings instead.

### Tests

```bash
pytest
```

23 tests for the maths checker. They don't need an API key.

`test_checker.py` checks specific cases (NCERT style answers, units, trig notation). `test_random_questions.py` makes up 200 random questions nobody has seen, plants a typical student mistake on a random line, and checks the checker finds exactly that line. It also checks that correct working is never flagged as wrong.

## Files

| File | What it does |
|---|---|
| `app.py` | The screens: upload, confirm, fix the line, done |
| `reader.py` | Sends the photo to Gemini and gets the lines back |
| `checker.py` | SymPy checks: which line is wrong, is the answer finished, is a hint leaking the answer |
| `tutor.py` | Gets the mistake and hints from Gemini, applies the answer block, unit reminder |
| `ui.py` | Styling: step bar, coloured lines, hint cards |
| `tests/` | Tests for `checker.py`, including random unseen questions |

## Limitations

- Exact checking works for algebra, quadratics, polynomials, surds, AP, trigonometry values and identities, coordinate geometry formulas, areas, probability and mean. Word problems written in sentences, geometry proofs, and going from two equations in x and y to one are checked by Gemini instead, which is less reliable.
- The red box comes from Gemini's estimate of where the line is, so on a messy page it can be slightly off.
- The mistake log only lasts for the session. Saving it per student is the next step, so practice could focus on the mistakes a student keeps repeating.

## Built with

- [Streamlit](https://streamlit.io) for the web app
- [SymPy](https://www.sympy.org) for checking the maths
- [Google Gemini API](https://ai.google.dev) (`google-genai`) for reading handwriting and writing hints
- [Pillow](https://python-pillow.org) and [pillow-heif](https://github.com/bigcat88/pillow_heif) for loading photos, including iPhone HEIC
