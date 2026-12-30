# Arabic Voice Assistant

[![Tests](https://github.com/fawaz-almunashit/arabic-voice-assistant/actions/workflows/tests.yml/badge.svg)](https://github.com/fawaz-almunashit/arabic-voice-assistant/actions/workflows/tests.yml)

A web app that listens to a spoken question, answers it with a large language model and reads the answer aloud. It is set up for Arabic; one setting changes the language.

![Voice assistant screen](docs/screenshot.png)

## How it works

```mermaid
sequenceDiagram
    participant B as Browser
    participant F as Flask server
    participant O as OpenAI
    participant C as Cohere
    B->>F: POST /api/assistant, recording
    F->>O: transcribe(recording)
    O-->>F: question as text
    F->>C: generate_answer(question)
    C-->>F: answer as text
    F->>O: synthesize(answer)
    O-->>F: MP3
    F-->>B: MP3, with both texts in the headers
```

The server is one file, [`app.py`](app.py), with one function for each step:

| Function | What it does |
| --- | --- |
| `transcribe(path)` | Sends the recording to the speech model with the language set to Arabic |
| `generate_answer(text)` | Asks Cohere Command, which is told to reply in the language of the question |
| `synthesize(text)` | Has an audio model read the answer aloud, word for word, as MP3 |
| `assistant()` | Runs the three steps, checks each result and deletes the recording at the end |

[`static/app.js`](static/app.js) records the microphone with the `MediaRecorder` API, plays the answer and shows both texts.

## Design decisions

- **One request does everything.** The body can only hold the MP3, so the two texts travel in response headers. Headers allow only ASCII, so the Arabic is percent-encoded on the server and decoded in the browser:

  ```python
  response.headers["X-Transcript"] = quote(user_text, safe="")
  response.headers["X-Answer"] = quote(answer, safe="")
  ```

- **Every browser can record.** Chrome records WebM and Safari records MP4. The page asks the browser which of four formats it supports and names the file to match.
- **The recording never stays.** A `finally` block deletes the temporary file after a success, an error or a crash in any step.
- **Keys stay on the server.** The browser never sees them.
- **Limits come before cost.** Uploads stop at 25 MB, and at most 4,096 characters are read aloud.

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
