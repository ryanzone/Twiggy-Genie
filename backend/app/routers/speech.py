"""POST /api/transcribe: a short recording in, the words out (Groq's Whisper).

The words only fill the text box; the user still presses Send, so nothing is
ordered by ear alone.
"""

import logging

import httpx
from fastapi import APIRouter, HTTPException, Query, Request

from app import config
from app.deps import CurrentUser
from app.ratelimit import SPEECH

log = logging.getLogger(__name__)
router = APIRouter(prefix="/api")

URL = "https://api.groq.com/openai/v1/audio/transcriptions"
MODEL = "whisper-large-v3-turbo"
MAX_BYTES = 2_000_000  # far more than the 30 seconds the page records
# What browsers record, and the file name Groq expects for each.
FILES = {"audio/webm": "speech.webm", "audio/ogg": "speech.ogg", "audio/mp4": "speech.mp4",
         "audio/wav": "speech.wav"}
# Fusion languages have no code of their own: Whisper then works it out by itself.
LANGUAGE_CODES = {"en", "hi", "kn", "mr", "ta", "te"}
# Dish words Whisper might otherwise mishear.
HINT = "A food order: biryani, masala dosa, idli, paneer, pav bhaji, chole bhature, thali."


@router.post("/transcribe")
async def transcribe(request: Request, user: CurrentUser,
                     language: str = Query("", max_length=10)) -> dict[str, str]:
    if not config.WHISPER_API_KEY:
        raise HTTPException(503, "speech recognition is not set up on this server")
    request.app.state.limiter.check(("speech", user.id), SPEECH)

    kind = request.headers.get("content-type", "").split(";")[0].strip()
    if kind not in FILES:
        raise HTTPException(415, "send a webm, ogg, mp4 or wav recording")
    audio = bytearray()
    async for chunk in request.stream():  # stop early rather than hold a huge upload
        audio.extend(chunk)
        if len(audio) > MAX_BYTES:
            raise HTTPException(413, "that recording is too long")
    if not audio:
        raise HTTPException(422, "the recording is empty")

    fields = {"model": MODEL, "prompt": HINT, "temperature": "0"}
    if language in LANGUAGE_CODES:
        fields["language"] = language
    try:
        async with httpx.AsyncClient(timeout=30) as http:
            reply = await http.post(
                URL, data=fields, files={"file": (FILES[kind], bytes(audio), kind)},
                headers={"Authorization": f"Bearer {config.WHISPER_API_KEY}"})
        reply.raise_for_status()
        return {"text": reply.json()["text"].strip()[:1000]}
    except (httpx.HTTPError, KeyError, ValueError) as error:
        log.warning("transcription failed: %s", type(error).__name__)
        raise HTTPException(502, "speech recognition is unavailable right now") from None
