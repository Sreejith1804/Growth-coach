import json
from test_app import client, fresh, register  # noqa: F401 (fresh is an autouse fixture)
from app.services import llm, speech

class FakeLLM:
    def complete(self, system, user):
        return json.dumps({"reply": "Nice!", "feedback": {"original": "I goed", "corrected": "I went",
            "reason": "Irregular past", "better": "I headed out", "category": "Tense"}})

def setup(monkeypatch, confident=True, heard="I goed"):
    monkeypatch.setattr(llm, "get_llm", FakeLLM)
    stt = type("S", (), {"transcribe": lambda *a: speech.Transcript(heard, confident)})
    monkeypatch.setattr(speech, "get_stt", stt)
    _, h = register()
    cid = client.post("/tutor/conversations", headers=h).json()["id"]
    return f"/tutor/conversations/{cid}", h

AUDIO = {"file": ("a.m4a", b"x")}

def test_turns_and_mistakes(monkeypatch):
    url, h = setup(monkeypatch)
    assert client.post(url + "/audio", files=AUDIO, headers=h).json()["audio_wav_base64"] is None
    client.post(url + "/text", json={"text": "I goed"}, headers=h)
    assert len(client.get(url, headers=h).json()) == 2
    assert client.get("/tutor/mistakes", headers=h).json()[0]["count"] == 2

def test_low_confidence_and_silence(monkeypatch):
    url, h = setup(monkeypatch, confident=False)
    assert client.post(url + "/audio", files=AUDIO, headers=h).json()["needs_confirmation"]
    assert client.get(url, headers=h).json() == []
    url_silent = url + "/audio"
    monkeypatch.setattr(speech, "get_stt", type("S", (), {"transcribe": lambda *a: speech.Transcript("", False)}))
    assert client.post(url_silent, files=AUDIO, headers=h).status_code == 422

def test_provider_failure_is_clean(monkeypatch):
    url, h = setup(monkeypatch)
    monkeypatch.setattr(llm, "get_llm", llm.Fallback)
    monkeypatch.setattr(llm.settings, "llm_provider", "nim,groq")
    monkeypatch.setattr(llm.settings, "groq_api_key", "")
    assert client.post(url + "/text", json={"text": "hi"}, headers=h).status_code == 502
