"""Arabic voice assistant.

Pipeline: microphone recording -> speech-to-text -> LLM -> text-to-speech.
"""

import base64
import os
import tempfile
from io import BytesIO
from pathlib import Path
from urllib.parse import quote

import cohere
from dotenv import load_dotenv
from flask import Flask, jsonify, render_template, request, send_file
from openai import OpenAI

load_dotenv()

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
COHERE_API_KEY = os.getenv("COHERE_API_KEY")

COHERE_MODEL = os.getenv("COHERE_MODEL", "command-a-03-2025")
STT_MODEL = os.getenv("STT_MODEL", "gpt-transcribe")
TTS_MODEL = os.getenv("TTS_MODEL", "gpt-audio-1.5")
TTS_VOICE = os.getenv("TTS_VOICE", "marin")
STT_LANGUAGE = os.getenv("STT_LANGUAGE", "ar")

TTS_MAX_CHARS = 4096
MAX_UPLOAD_BYTES = 25 * 1024 * 1024

SYSTEM_PROMPT = (
    "You are a helpful assistant. "
    "Answer clearly and concisely. "
    "Reply in the same language as the user's message."
)

READER_PROMPT = (
    "You are a text reader. "
    "Read the user's message aloud exactly as written, in its own language. "
    "Speak naturally and clearly. "
    "Do not answer it, translate it or add anything."
)

if not OPENAI_API_KEY:
    raise RuntimeError("OPENAI_API_KEY is missing.")

if not COHERE_API_KEY:
    raise RuntimeError("COHERE_API_KEY is missing.")

openai_client = OpenAI(api_key=OPENAI_API_KEY)
cohere_client = cohere.ClientV2(api_key=COHERE_API_KEY)

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = MAX_UPLOAD_BYTES


def transcribe(path):
    """Convert the recorded audio file to text."""
    with open(path, "rb") as audio_file:
        result = openai_client.audio.transcriptions.create(
            model=STT_MODEL,
            file=audio_file,
            languages=[STT_LANGUAGE],
        )
    return result.text.strip()


def generate_answer(user_text):
    """Ask the language model for an answer to the transcribed question."""
    response = cohere_client.chat(
        model=COHERE_MODEL,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_text},
        ],
    )
    parts = [
        item.text
        for item in (response.message.content or [])
        if getattr(item, "type", None) == "text"
    ]
    return "".join(parts).strip()


def synthesize(text):
    """Convert the answer to speech and return the MP3 bytes."""
    completion = openai_client.chat.completions.create(
        model=TTS_MODEL,
        modalities=["text", "audio"],
        audio={"voice": TTS_VOICE, "format": "mp3"},
        messages=[
            {"role": "system", "content": READER_PROMPT},
            {"role": "user", "content": text[:TTS_MAX_CHARS]},
        ],
    )
    audio = completion.choices[0].message.audio
    return base64.b64decode(audio.data) if audio else b""


@app.get("/")
def index():
    return render_template("index.html")


@app.post("/api/assistant")
def assistant():
    audio = request.files.get("audio")
    if audio is None:
        return jsonify({"error": "No audio file was uploaded."}), 400
    if not audio.filename:
        return jsonify({"error": "Audio file is empty."}), 400

    suffix = Path(audio.filename).suffix.lower() or ".webm"
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as temp:
        audio.save(temp)
        temp_path = temp.name

    try:
        user_text = transcribe(temp_path)
        if not user_text:
            return jsonify({"error": "Could not recognize speech."}), 422

        answer = generate_answer(user_text)
        if not answer:
            return jsonify({"error": "No response was generated."}), 502

        speech = synthesize(answer)
        if not speech:
            return jsonify({"error": "No speech was generated."}), 502

        response = send_file(
            BytesIO(speech),
            mimetype="audio/mpeg",
            as_attachment=False,
            download_name="response.mp3",
        )
        # Header values must be ASCII, so the Arabic text is percent-encoded.
        response.headers["X-Transcript"] = quote(user_text, safe="")
        response.headers["X-Answer"] = quote(answer, safe="")
        return response
    finally:
        # The recording is deleted as soon as the request ends.
        try:
            os.remove(temp_path)
        except OSError:
            pass


if __name__ == "__main__":
    app.run(
        host=os.getenv("HOST", "127.0.0.1"),
        port=int(os.getenv("PORT", "5000")),
        debug=os.getenv("FLASK_DEBUG") == "1",
    )
