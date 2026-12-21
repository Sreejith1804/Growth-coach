import json
from test_app import API, client, fresh, register  # noqa: F401
from app.services import llm, speech


class FakeLLM:
    def complete(self, system, user):
        assert "NEVER comment on accent" in system
        return json.dumps(
            {
                "reply": "Nice! What did you work on?",
                "feedback": {
                    "original": "I goed",
                    "corrected": "I went",
                    "reason": "Irregular past tense",
                    "better": "I headed out",
                    "category": "Tense",
                },
            }
        )


def setup_tutor(monkeypatch, confident=True, heard="I goed"):
    monkeypatch.setattr(llm, "get_llm", FakeLLM)
    stt = type("S", (), {"transcribe": lambda *a: speech.Transcript(heard, confident)})
    monkeypatch.setattr(speech, "get_stt", stt)
    _, h = register()
    cid = client.post(f"{API}/tutor/conversations", json={"topic": "interview_practice"}, headers=h).json()["id"]
    return f"{API}/tutor/conversations/{cid}", h


AUDIO = {"file": ("a.m4a", b"x")}


def test_turns_mistakes_and_history(monkeypatch):
    url, h = setup_tutor(monkeypatch)
    r_audio = client.post(f"{url}/audio", files=AUDIO, headers=h).json()
    assert r_audio["audio_wav_base64"] is None
    assert r_audio["audio_reference"] is None  # not saved by default

    client.post(f"{url}/text", json={"text": "I goed"}, headers=h)
    conv = client.get(url, headers=h).json()
    assert conv["topic"] == "interview_practice"
    assert len(conv["turns"]) == 4  # 2 user + 2 tutor turns

    convs = client.get(f"{API}/tutor/conversations", headers=h).json()
    assert len(convs) == 1
    assert convs[0]["turn_count"] == 2

    mistakes = client.get(f"{API}/tutor/mistakes", headers=h).json()
    assert mistakes[0]["count"] == 2
    assert mistakes[0]["last_seen_at"] is not None

    end = client.post(f"{url}/end", headers=h)
    assert end.status_code == 200
    assert end.json()["ended_at"] is not None


def test_low_confidence_confirm_and_silence(monkeypatch):
    url, h = setup_tutor(monkeypatch, confident=False)
    res = client.post(f"{url}/audio", files=AUDIO, headers=h).json()
    assert res["needs_confirmation"] is True
    assert client.get(url, headers=h).json()["turns"] == []

    # User edits and confirms the transcript
    conf = client.post(f"{url}/confirm", json={"transcript": "I went home"}, headers=h)
    assert conf.status_code == 200
    assert conf.json()["needs_confirmation"] is False
    assert len(client.get(url, headers=h).json()["turns"]) == 2

    monkeypatch.setattr(speech, "get_stt", type("S", (), {"transcribe": lambda *a: speech.Transcript("", False)}))
    assert client.post(f"{url}/audio", files=AUDIO, headers=h).status_code == 422


def test_audio_opt_in_and_provider_failure(monkeypatch, tmp_path):
    url, h = setup_tutor(monkeypatch)
    monkeypatch.setattr("app.api.tutor.settings.audio_dir", str(tmp_path))
    assert client.get(f"{API}/tutor/settings", headers=h).json()["save_audio"] is False
    assert client.put(f"{API}/tutor/settings", json={"save_audio": True}, headers=h).json()["save_audio"] is True

    saved_res = client.post(f"{url}/audio", files=AUDIO, headers=h).json()
    ref = saved_res["audio_reference"]
    assert ref is not None
    assert client.get(f"{API}/tutor/audio/{ref}", headers=h).status_code == 200

    monkeypatch.setattr(llm, "get_llm", llm.Fallback)
    monkeypatch.setattr(llm.settings, "llm_provider", "nim,groq")
    monkeypatch.setattr(llm.settings, "groq_api_key", "")
    assert client.post(f"{url}/text", json={"text": "hi"}, headers=h).status_code == 502
