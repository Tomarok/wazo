"""Optional online opinion on the birds the local models hesitate about.

Off until the administrator saves a Groq key. Sends one cropped photo and the name of the
region; the free plan allows about 100 photos a day.
"""

import base64
import io
import json
import logging
import urllib.error
import urllib.request

from PIL import Image

log = logging.getLogger("wazo.groq")

API = "https://api.groq.com/openai/v1/"
MODEL = "qwen/qwen3.8-27b"
PROMPT = (
    "Which bird species is in this photo, taken at a bird feeder{place}? Answer only with JSON: "
    '{{"species": "<scientific name>", "confidence": <0 to 1>}}. '
    "Use null for species if you cannot tell."
)


def _call(path: str, key: str, body: dict | None = None, timeout: float = 20) -> dict:
    request = urllib.request.Request(
        API + path,
        data=json.dumps(body).encode() if body else None,
        # The default Python agent is refused with a 403.
        headers={
            "Authorization": f"Bearer {key}",
            "Content-Type": "application/json",
            "User-Agent": "wazo",
        },
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.load(response)


def key_works(key: str) -> bool:
    """Raises OSError when Groq cannot be reached."""
    try:
        _call("models", key, timeout=10)
    except urllib.error.HTTPError as error:
        if error.code in (400, 401, 403):
            return False
        raise
    return True


def identify(key: str, photo: Image.Image, place: str = "") -> tuple[str, float] | None:
    """Scientific name and confidence. None when Groq cannot tell or cannot be used."""
    picture = photo.convert("RGB")
    picture.thumbnail((1024, 1024))
    output = io.BytesIO()
    picture.save(output, "JPEG", quality=90)
    image = "data:image/jpeg;base64," + base64.b64encode(output.getvalue()).decode()
    body = {
        "model": MODEL,
        "reasoning_effort": "none",
        "temperature": 0,
        "max_completion_tokens": 200,
        "response_format": {"type": "json_object"},
        "messages": [
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": PROMPT.format(place=f" in {place}" if place else "")},
                    {"type": "image_url", "image_url": {"url": image}},
                ],
            }
        ],
    }
    try:
        answer = _call("chat/completions", key, body)
        found = json.loads(answer["choices"][0]["message"]["content"])
        name = " ".join(str(found["species"] or "").split()[:2])
        score = min(max(float(found["confidence"] or 0), 0.0), 1.0)
    except urllib.error.HTTPError as error:
        log.warning("Groq refused the photo: HTTP %s", error.code)
        return None
    except (OSError, ValueError, KeyError, IndexError, TypeError) as error:
        log.warning("no usable answer from Groq: %s", type(error).__name__)
        return None
    return (name, score) if name else None
