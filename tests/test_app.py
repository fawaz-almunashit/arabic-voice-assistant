"""Tests run offline: the real API libraries talk to a simulated network."""

import base64
import io
import json
import os
from pathlib import Path
from urllib.parse import unquote

import cohere
import httpx
import pytest
from openai import OpenAI

os.environ.setdefault("OPENAI_API_KEY", "test-key")
os.environ.setdefault("COHERE_API_KEY", "test-key")

import app as assistant_app  # noqa: E402

QUESTION = "ما هي عاصمة المملكة العربية السعودية؟"
ANSWER = "الرياض."
MP3 = b"mp3-bytes"


class FakeNetwork:
    """Answers the three API calls and keeps every request it received."""

    def __init__(self, heard, answered, spoken):
        self.heard, self.answered, self.spoken = heard, answered, spoken
        self.requests = {}

    def __call__(self, request):
        path = request.url.path
        self.requests[path] = request.read()
        if path == "/v1/audio/transcriptions":
            return httpx.Response(200, json={"text": self.heard})
        if path == "/v2/chat":
            content = [{"type": "text", "text": self.answered}] if self.answered else []
            return httpx.Response(200, json={
                "id": "chat-1",
                "finish_reason": "COMPLETE",
                "message": {"role": "assistant", "content": content},
            })
        if path == "/v1/chat/completions":
            audio = self.spoken and {
                "id": "audio-1",
                "data": base64.b64encode(self.spoken).decode(),
                "expires_at": 0,
                "transcript": self.answered,
            }
            return httpx.Response(200, json={
                "id": "completion-1",
                "object": "chat.completion",
                "created": 0,
                "model": "gpt-audio-1.5",
                "choices": [{
                    "index": 0,
                    "finish_reason": "stop",
                    "message": {"role": "assistant", "content": None, "audio": audio or None},
                }],
            })
        raise AssertionError(f"unexpected request to {request.url}")

    def json(self, path):
        return json.loads(self.requests[path])


@pytest.fixture
def client():
    return assistant_app.app.test_client()


@pytest.fixture
def network(monkeypatch):
    def start(heard=QUESTION, answered=ANSWER, spoken=MP3):
        fake = FakeNetwork(heard, answered, spoken)
        http = httpx.Client(transport=httpx.MockTransport(fake))
        monkeypatch.setattr(
            assistant_app, "openai_client", OpenAI(api_key="test-key", http_client=http)
        )
        monkeypatch.setattr(
            assistant_app, "cohere_client", cohere.ClientV2(api_key="test-key", httpx_client=http)
        )
        return fake

    return start


def post_audio(client, name="recording.webm"):
    data = {"audio": (io.BytesIO(b"voice"), name)}
    return client.post("/api/assistant", data=data, content_type="multipart/form-data")


def test_home_page_loads(client):
    page = client.get("/")
    assert page.status_code == 200
    assert b"Start Recording" in page.data


def test_full_pipeline_returns_speech_and_text(client, network):
    sent = network()
    response = post_audio(client)

    assert response.status_code == 200
    assert response.mimetype == "audio/mpeg"
    assert response.data == MP3
    assert unquote(response.headers["X-Transcript"]) == QUESTION
    assert unquote(response.headers["X-Answer"]) == ANSWER

    upload = sent.requests["/v1/audio/transcriptions"]
    assert b"voice" in upload
    assert b'name="languages[]"\r\n\r\nar\r\n' in upload

    assert sent.json("/v2/chat")["messages"][-1] == {"role": "user", "content": QUESTION}

    speech = sent.json("/v1/chat/completions")
    assert speech["modalities"] == ["text", "audio"]
    assert speech["audio"] == {"voice": "marin", "format": "mp3"}
    assert speech["messages"][-1] == {"role": "user", "content": ANSWER}


def test_recording_is_deleted_after_the_request(client, network, monkeypatch):
    network()
    paths = []
    transcribe = assistant_app.transcribe
    monkeypatch.setattr(
        assistant_app, "transcribe", lambda path: paths.append(path) or transcribe(path)
    )
    post_audio(client)
    assert len(paths) == 1
    assert not Path(paths[0]).exists()


def test_missing_file_is_rejected(client):
    assert client.post("/api/assistant").status_code == 400


def test_silence_returns_422(client, network):
    network(heard="   ")
    assert post_audio(client).status_code == 422


def test_empty_answer_returns_502(client, network):
    network(answered="")
    assert post_audio(client).status_code == 502


def test_missing_speech_returns_502(client, network):
    network(spoken=None)
    assert post_audio(client).status_code == 502


def test_long_answer_is_cut_to_the_speech_limit(client, network):
    sent = network(answered="ا" * 5000)
    post_audio(client)
    spoken = sent.json("/v1/chat/completions")["messages"][-1]["content"]
    assert len(spoken) == assistant_app.TTS_MAX_CHARS
