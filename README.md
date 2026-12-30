# Arabic Voice Assistant

[![Tests](https://github.com/fawaz-almunashit/arabic-voice-assistant/actions/workflows/tests.yml/badge.svg)](https://github.com/fawaz-almunashit/arabic-voice-assistant/actions/workflows/tests.yml)

A web app that listens to a spoken question, answers it with a large language model and reads the answer aloud. It is set up for Arabic; one setting changes the language.

![Voice assistant screen](docs/screenshot.png)

## How it works

**Your voice → speech to text → language model → text to speech → spoken answer**

1. The page records the microphone with the `MediaRecorder` API and sends the clip to Flask.
2. Flask saves it to a temporary file, transcribes it with OpenAI and deletes it when the request ends.
3. The text goes to a Cohere Command model, which is told to reply in the language of the question.
4. An OpenAI audio model reads the answer aloud, and Flask returns it as MP3. The transcript and the answer travel in two percent-encoded response headers, so one request carries the audio and both texts.

## Run it

You need Python 3.10 or later, an [OpenAI API key](https://platform.openai.com/api-keys) and a [Cohere API key](https://dashboard.cohere.com/api-keys).

```bash
git clone https://github.com/fawaz-almunashit/arabic-voice-assistant.git
cd arabic-voice-assistant
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env             # Windows: copy .env.example .env
python app.py
```

Put your keys in `.env`, then open <http://127.0.0.1:5000> and allow the microphone.

## Settings

| Variable | Default | Purpose |
| --- | --- | --- |
| `OPENAI_API_KEY` | required | Speech to text and text to speech |
| `COHERE_API_KEY` | required | Language model |
| `COHERE_MODEL` | `command-a-03-2025` | Model that writes the answer |
| `STT_MODEL` | `gpt-transcribe` | Transcription model |
| `STT_LANGUAGE` | `ar` | Language of the speaker |
| `TTS_MODEL` | `gpt-audio-1.5` | Model that reads the answer aloud |
| `TTS_VOICE` | `marin` | Voice of the answer |

The speech models were updated in December 2026, because OpenAI [retires](https://developers.openai.com/api/docs/deprecations) `gpt-4o-mini-tts` on 6 January 2027 and `gpt-4o-mini-transcribe` on 26 February 2027. The new speech model generates the reading, so the spoken words can differ slightly from the text on screen.

## API

`POST /api/assistant` with a form field named `audio`.

| Status | Meaning |
| --- | --- |
| 200 | MP3 body, with the headers `X-Transcript` and `X-Answer` |
| 400 | No audio file |
| 422 | No speech was recognized |
| 502 | The model returned no answer or no speech |

## Tests

```bash
pip install -r requirements-dev.txt
pytest
```

The tests run the real OpenAI and Cohere libraries against a simulated network, so they need no keys and cost nothing. They cover the full pipeline with Arabic text, every error status and the deletion of the recording.

## Privacy

Recordings are deleted from the server as soon as a request ends. The audio is processed by OpenAI, and the transcript by Cohere and OpenAI, under their own terms.

---

Built by [Fawaz Saeed Al Munashit](https://github.com/fawaz-almunashit) during the Robotics and AI internship at Smart Methods Est., 2026.
