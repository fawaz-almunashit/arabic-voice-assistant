"""Tests run offline: both API clients are replaced with fakes."""

import io
import os
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import unquote

import pytest

os.environ.setdefault("OPENAI_API_KEY", "test-key")
os.environ.setdefault("COHERE_API_KEY", "test-key")

import app as assistant_app  # noqa: E402

QUESTION = "ما هي عاصمة المملكة العربية السعودية؟"
ANSWER = "الرياض."


class FakeOpenAI:
    def __init__(self, text):
        self.seen = {}
        self.audio = SimpleNamespace(
            transcriptions=SimpleNamespace(create=self.transcribe),
            speech=SimpleNamespace(create=self.speak),
        )
        self.text = text

    def transcribe(self, **kwargs):
        self.seen["path"] = kwargs["file"].name
        self.seen["audio"] = kwargs["file"].read()
        self.seen["language"] = kwargs["language"]
        return SimpleNamespace(text=self.text)

    def speak(self, **kwargs):
        self.seen["speech_input"] = kwargs["input"]
        return SimpleNamespace(read=lambda: b"mp3-bytes")


class FakeCohere:
    def __init__(self, text):
        self.text = text
        self.messages = None

    def chat(self, model, messages):
        self.messages = messages
        content = [SimpleNamespace(type="text", text=self.text)] if self.text else []
        return SimpleNamespace(message=SimpleNamespace(content=content))


@pytest.fixture
def client():
    return assistant_app.app.test_client()


def use_fakes(monkeypatch, heard, answered):
    openai, cohere = FakeOpenAI(heard), FakeCohere(answered)
    monkeypatch.setattr(assistant_app, "openai_client", openai)
    monkeypatch.setattr(assistant_app, "cohere_client", cohere)
    return openai, cohere


def post_audio(client, name="recording.webm"):
    data = {"audio": (io.BytesIO(b"voice"), name)}
    return client.post("/api/assistant", data=data, content_type="multipart/form-data")


def test_home_page_loads(client):
    page = client.get("/")
    assert page.status_code == 200
    assert b"Start Recording" in page.data


def test_full_pipeline_returns_speech_and_text(client, monkeypatch):
    openai, cohere = use_fakes(monkeypatch, QUESTION, ANSWER)
    response = post_audio(client)

    assert response.status_code == 200
    assert response.mimetype == "audio/mpeg"
    assert response.data == b"mp3-bytes"
    assert unquote(response.headers["X-Transcript"]) == QUESTION
    assert unquote(response.headers["X-Answer"]) == ANSWER

    assert openai.seen["audio"] == b"voice"
    assert openai.seen["language"] == "ar"
    assert openai.seen["speech_input"] == ANSWER
    assert cohere.messages[-1] == {"role": "user", "content": QUESTION}


def test_recording_is_deleted_after_the_request(client, monkeypatch):
    openai, _ = use_fakes(monkeypatch, QUESTION, ANSWER)
    post_audio(client)
    assert not Path(openai.seen["path"]).exists()


def test_missing_file_is_rejected(client):
    assert client.post("/api/assistant").status_code == 400


def test_silence_returns_422(client, monkeypatch):
    use_fakes(monkeypatch, "   ", ANSWER)
    assert post_audio(client).status_code == 422


def test_empty_answer_returns_502(client, monkeypatch):
    use_fakes(monkeypatch, QUESTION, "")
    assert post_audio(client).status_code == 502


def test_long_answer_is_cut_to_the_speech_limit(client, monkeypatch):
    openai, _ = use_fakes(monkeypatch, QUESTION, "ا" * 5000)
    post_audio(client)
    assert len(openai.seen["speech_input"]) == assistant_app.TTS_MAX_CHARS
