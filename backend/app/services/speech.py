import io, logging, wave
from functools import lru_cache
from typing import NamedTuple
import httpx
from app.core.config import settings
from app.services.llm import ProviderError

log = logging.getLogger("coach")

class Transcript(NamedTuple):
    text: str
    confident: bool

class GroqSTT:
    def transcribe(self, audio: bytes, filename: str) -> Transcript:
        try:
            r = httpx.post("https://api.groq.com/openai/v1/audio/transcriptions", timeout=60,
                headers={"Authorization": f"Bearer {settings.groq_api_key}"},
                files={"file": (filename, audio)},
                data={"model": settings.stt_model, "language": "en", "response_format": "verbose_json",
                      "prompt": "An Indian English speaker in casual conversation."})
            r.raise_for_status()
            segments = r.json().get("segments", [])
        except (httpx.HTTPError, ValueError) as e:
            raise ProviderError("speech to text failed") from e
        spoken = [s for s in segments if s["no_speech_prob"] < 0.6]  # drop silence
        text = " ".join(s["text"].strip() for s in spoken).strip()
        confident = bool(spoken) and sum(s["avg_logprob"] for s in spoken) / len(spoken) > -0.8
        return Transcript(text, confident)

@lru_cache
def _kokoro():
    from kokoro import KPipeline  # heavy, optional: requirements-tts.txt
    return KPipeline(lang_code="a")

class KokoroTTS:
    def speak(self, text: str) -> bytes:
        out = io.BytesIO()
        with wave.open(out, "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(24000)
            for _, _, audio in _kokoro()(text, voice="af_heart"):
                w.writeframes((audio.numpy() * 32767).astype("int16").tobytes())
        return out.getvalue()

def get_stt():
    return {"groq": GroqSTT}[settings.stt_provider]()

def try_speak(text: str) -> bytes | None:
    """None means the app shows text only."""
    if settings.tts_provider != "kokoro":
        return None
    try:
        return KokoroTTS().speak(text)
    except Exception:
        log.exception("text to speech failed")
        return None
