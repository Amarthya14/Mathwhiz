"""reader.py — the "eyes".

Turns a photo of a student's notebook into a list of maths steps.
The AI is used ONLY for reading here. It does not judge right or wrong.
"""
import io
import json
import os
import time

from PIL import Image, ImageOps
from pillow_heif import register_heif_opener
from google.genai import errors, types

register_heif_opener()  # lets Pillow open iPhone .heic photos

# Google retires older models; change GEMINI_MODEL in .env if this one is ever retired too.
MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
ALLOWED_TYPES = ["jpg", "jpeg", "png", "webp", "heic", "heif"]


def load_image(file_bytes: bytes) -> Image.Image:
    """Open any supported photo and make it ready for the AI and for drawing.

    - exif_transpose: phone photos are often stored sideways with a "rotate me" tag.
      We apply the rotation so the AI's line positions match what we display.
    - convert("RGB"): PNGs can have transparency, HEIC can be other modes; RGB is safe.
    - thumbnail: big phone photos (12 MP) are slow to upload; 1600 px is plenty to read.
    """
    img = Image.open(io.BytesIO(file_bytes))
    img = ImageOps.exif_transpose(img).convert("RGB")
    img.thumbnail((1600, 1600))
    return img


def to_jpeg_bytes(img: Image.Image) -> bytes:
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=90)
    return buf.getvalue()


PROMPT = """You are reading a Class 10 student's handwritten maths attempt.
Copy EXACTLY what the student wrote, including their mistakes. Never fix anything.

Return JSON only, in this shape:
{
  "question": "the question in words, as written",
  "question_math": "what the question asks for, in plain maths syntax with the given values put in",
  "steps": [
    {"text": "one line of the student's working in plain maths syntax", "box": [ymin, xmin, ymax, xmax]}
  ]
}

Rules:
- One entry per written line, top to bottom. Do not include the question itself as a step.
- If a line starts with "=", keep it, e.g. "= 2*(1/2) + 1/2".
- Plain maths syntax: ^ for powers, * optional, sqrt() for roots, / for fractions, pi for π.
  Keep the degree sign exactly as written, e.g. sin(30°). Write squared trig as tan(45°)^2, not tan^2. Write 22/7 or 3.14 if that is what the student wrote.
  Write two answers as "x = 3 or x = -1/2".
- "box" is where that line sits on the image, scaled 0-1000.
- question_math examples: "Solve 2x²-5x-3=0" → "2x^2-5x-3=0". "Evaluate 2 sin 30° + cos 60°" → "2*sin(30°)+cos(60°)".
  "Find the area of a circle of radius 7 cm" → "A = pi*7^2" (the thing to find, NOT just "r = 7").
  If there is no clear maths to write (e.g. a proof), use ""."""


def ask_gemini(client, contents, temperature: float) -> dict:
    """Every Gemini call goes through here. Asks for JSON and retries when Google is busy.

    503 = model overloaded, 429 = too many requests, 500 = Google-side glitch.
    These are usually temporary, so we wait 2s, 5s, then 10s before giving up.
    """
    config = types.GenerateContentConfig(response_mime_type="application/json", temperature=temperature)
    for wait in [2, 5, 10, None]:
        try:
            response = client.models.generate_content(model=MODEL, contents=contents, config=config)
            return json.loads(response.text)
        except errors.APIError as e:
            if e.code not in (429, 500, 503) or wait is None:
                raise
            time.sleep(wait)


def read_attempt(client, img: Image.Image) -> dict:
    """Send the photo to Gemini, get back {question, question_math, steps:[{text, box}]}."""
    image = types.Part.from_bytes(data=to_jpeg_bytes(img), mime_type="image/jpeg")
    return ask_gemini(client, [image, PROMPT], temperature=0)
