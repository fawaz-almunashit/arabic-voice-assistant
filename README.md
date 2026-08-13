README.md

# Voice Assistant

A voice-based application that converts speech to text, processes the text using a Machine Learning model, and converts the response back to speech.

## Workflow

Speech-to-Text → Machine Learning Model → Text-to-Speech

1. Record the user's voice.
2. Convert the voice into text.
3. Process the text using the Machine Learning model.
4. Generate a response.
5. Convert the response into speech.
6. Play the audio response.

## Technologies

- Python
- Flask
- HTML
- CSS
- JavaScript
- Speech-to-Text
- Cohere Machine Learning Model
- Text-to-Speech

## Project Structure

voice-assistant/
├── app.py
├── requirements.txt
├── .env.example
├── .gitignore
├── templates/
│ └── index.html
└── static/
├── app.js
└── style.css


==================================================
.env.example
==================================================

OPENAI_API_KEY=your_api_key
COHERE_API_KEY=your_api_key

COHERE_MODEL=command-a-03-2025
STT_MODEL=gpt-4o-mini-transcribe
TTS_MODEL=gpt-4o-mini-tts
TTS_VOICE=marin
STT_LANGUAGE=ar
PORT=5000


==================================================
.gitignore
==================================================

.env
__pycache__/
*.py[cod]
*.pyo
.venv/
venv/
env/
.DS_Store
.vscode/
.idea/
.pytest_cache/


==================================================
requirements.txt
==================================================

Flask>=3.1,<4
openai>=1.109,<2
cohere>=5.17,<6
python-dotenv>=1.1,<2
gunicorn>=23,<24


==================================================
app.py
==================================================

import os
import tempfile
from pathlib import Path
from io import BytesIO
from urllib.parse import quote

import cohere
from dotenv import load_dotenv
from flask import Flask, jsonify, render_template, request, send_file
from openai import OpenAI

load_dotenv()

app = Flask(__name__)

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
COHERE_API_KEY = os.getenv("COHERE_API_KEY")

COHERE_MODEL = os.getenv(
"COHERE_MODEL",
"command-a-03-2025"
)

STT_MODEL = os.getenv(
"STT_MODEL",
"gpt-4o-mini-transcribe"
)

TTS_MODEL = os.getenv(
"TTS_MODEL",
"gpt-4o-mini-tts"
)

TTS_VOICE = os.getenv(
"TTS_VOICE",
"marin"
)

STT_LANGUAGE = os.getenv(
"STT_LANGUAGE",
"ar"
)

if not OPENAI_API_KEY:
raise RuntimeError("OPENAI_API_KEY is missing.")

if not COHERE_API_KEY:
raise RuntimeError("COHERE_API_KEY is missing.")

openai_client = OpenAI(
api_key=OPENAI_API_KEY
)

cohere_client = cohere.ClientV2(
api_key=COHERE_API_KEY
)

@app.get("/")
def index():
return render_template("index.html")

@app.post("/api/assistant")
def assistant():

if "audio" not in request.files:
return jsonify({
"error": "No audio file was uploaded."
}), 400

audio = request.files["audio"]

if not audio.filename:
return jsonify({
"error": "Audio file is empty."
}), 400

suffix = (
Path(audio.filename).suffix.lower()
or ".webm"
)

with tempfile.NamedTemporaryFile(
delete=False,
suffix=suffix
) as temp:

audio.save(temp.name)
temp_path = temp.name

try:

with open(temp_path, "rb") as audio_file:

transcription = (
openai_client
.audio
.transcriptions
.create(
model=STT_MODEL,
file=audio_file,
language=STT_LANGUAGE
)
)

user_text = transcription.text.strip()

if not user_text:
return jsonify({
"error": "Could not recognize speech."
}), 422

messages = [
{
"role": "system",
"content": (
"You are a helpful assistant. "
"Answer clearly and concisely. "
"Reply in the same language as "
"the user's message."
)
},
{
"role": "user",
"content": user_text
}
]

model_response = cohere_client.chat(
model=COHERE_MODEL,
messages=messages
)

answer_parts = []

for item in (
model_response.message.content or []
):

if getattr(item, "type", None) == "text":
answer_parts.append(item.text)

answer = "".join(
answer_parts
).strip()

if not answer:
return jsonify({
"error": "No response was generated."
}), 502

speech = openai_client.audio.speech.create(
model=TTS_MODEL,
voice=TTS_VOICE,
input=answer[:4096],
instructions=(
"Speak naturally and clearly. "
"Use the same language as the text."
),
response_format="mp3"
)

audio_bytes = speech.read()

response = send_file(
BytesIO(audio_bytes),
mimetype="audio/mpeg",
as_attachment=False,
download_name="response.mp3"
)

response.headers["X-Transcript"] = quote(
user_text,
safe=""
)

response.headers["X-Answer"] = quote(
answer,
safe=""
)

return response

finally:

try:
os.remove(temp_path)
except OSError:
pass

if __name__ == "__main__":

port = int(
os.getenv("PORT", "5000")
)

app.run(
host="0.0.0.0",
port=port,
debug=True
)


==================================================
templates/index.html
==================================================

<!DOCTYPE html>
<html lang="en">

<head>

<meta charset="UTF-8">

<meta
name="viewport"
content="width=device-width, initial-scale=1.0"
>

<title>Voice Assistant</title>

<link
rel="stylesheet"
href="{{ url_for('static', filename='style.css') }}"
>

</head>

<body>

<main class="container">

<section class="card">

<h1>Voice Assistant</h1>

<p class="subtitle">
Speech to Text to Machine Learning Model to Speech
</p>

<button
id="recordButton"
class="record-btn"
type="button"
>
<span id="recordLabel">
Start Recording
</span>
</button>

<div
id="status"
class="status"
>
Ready
</div>

<section class="result">

<h2>Recognized Text</h2>

<p id="transcript">-</p>

</section>

<section class="result">

<h2>Response</h2>

<p id="answer">-</p>

</section>

<audio
id="audioPlayer"
controls
hidden
></audio>

</section>

</main>

<script
src="{{ url_for('static', filename='app.js') }}"
></script>

</body>

</html>


==================================================
static/app.js
==================================================

const recordButton =
document.getElementById("recordButton");

const recordLabel =
document.getElementById("recordLabel");

const statusEl =
document.getElementById("status");

const transcriptEl =
document.getElementById("transcript");

const answerEl =
document.getElementById("answer");

const audioPlayer =
document.getElementById("audioPlayer");

let mediaRecorder = null;
let audioChunks = [];
let stream = null;

function setStatus(message) {
statusEl.textContent = message;
}

function pickMimeType() {

const options = [
"audio/webm;codecs=opus",
"audio/webm",
"audio/mp4",
"audio/ogg;codecs=opus"
];

return options.find(
type => MediaRecorder.isTypeSupported(type)
) || "";
}

async function startRecording() {

try {

stream =
await navigator.mediaDevices.getUserMedia({
audio: true
});

const mimeType =
pickMimeType();

mediaRecorder =
mimeType
? new MediaRecorder(
stream,
{ mimeType }
)
: new MediaRecorder(stream);

audioChunks = [];

mediaRecorder.addEventListener(
"dataavailable",
event => {

if (event.data.size > 0) {
audioChunks.push(event.data);
}

}
);

mediaRecorder.addEventListener(
"stop",
sendAudio
);

mediaRecorder.start();

recordLabel.textContent =
"Stop Recording";

recordButton.classList.add(
"recording"
);

setStatus("Recording...");

} catch (error) {

console.error(error);

setStatus(
"Microphone access failed."
);

}
}

function stopRecording() {

if (
!mediaRecorder ||
mediaRecorder.state === "inactive"
) {
return;
}

mediaRecorder.stop();

if (stream) {

stream
.getTracks()
.forEach(
track => track.stop()
);

}

recordButton.classList.remove(
"recording"
);

recordLabel.textContent =
"Processing...";

recordButton.disabled = true;

setStatus("Processing...");
}

async function sendAudio() {

const blob =
new Blob(
audioChunks,
{
type:
mediaRecorder.mimeType ||
"audio/webm"
}
);

const extension =
blob.type.includes("mp4")
? "mp4"
: blob.type.includes("ogg")
? "ogg"
: "webm";

const formData =
new FormData();

formData.append(
"audio",
blob,
`recording.${extension}`
);

try {

const response =
await fetch(
"/api/assistant",
{
method: "POST",
body: formData
}
);

if (!response.ok) {

let message =
"An error occurred.";

try {

const data =
await response.json();

if (data.error) {
message = data.error;
}

} catch (_) {}

throw new Error(message);
}

const transcript =
decodeURIComponent(
response.headers.get(
"X-Transcript"
) || ""
);

const answer =
decodeURIComponent(
response.headers.get(
"X-Answer"
) || ""
);

transcriptEl.textContent =
transcript || "-";

answerEl.textContent =
answer || "-";

const audioBlob =
await response.blob();

const audioUrl =
URL.createObjectURL(
audioBlob
);

audioPlayer.src =
audioUrl;

audioPlayer.hidden =
false;

setStatus("Complete.");

} catch (error) {

console.error(error);

setStatus(
error.message ||
"Unexpected error."
);

} finally {

recordLabel.textContent =
"Start Recording";

recordButton.disabled =
false;

mediaRecorder = null;
}
}

recordButton.addEventListener(
"click",
() => {

if (
mediaRecorder &&
mediaRecorder.state === "recording"
) {

stopRecording();

} else {

startRecording();

}

}
);


==================================================
static/style.css
==================================================

* {
box-sizing: border-box;
}

body {

margin: 0;

min-height: 100vh;

font-family: Arial, sans-serif;

background:
linear-gradient(
135deg,
#101827,
#17324d
);

color: #f7fafc;
}

.container {

width: min(
760px,
92%
);

margin: 0 auto;

padding: 50px 0;
}

.card {

background:
rgba(
255,
255,
255,
0.08
);

border:
1px solid
rgba(
255,
255,
255,
0.14
);

border-radius: 24px;

padding: 34px;

box-shadow:
0 20px 60px
rgba(
0,
0,
0,
0.28
);

backdrop-filter:
blur(10px);
}

h1 {

margin:
0 0 10px;

font-size:
clamp(
30px,
7vw,
52px
);
}

.subtitle {

color: #cbd5e1;

line-height: 1.8;
}

.record-btn {

width: 100%;

margin:
28px 0 12px;

padding: 18px;

border: 0;

border-radius: 16px;

background: #ffffff;

color: #111827;

font-size: 20px;

font-weight: 700;

cursor: pointer;
}

.record-btn.recording {

background: #f3f4f6;
}

.status {

text-align: center;

color: #cbd5e1;

min-height: 24px;

margin-bottom: 22px;
}

.result {

margin-top: 18px;

padding: 18px;

border-radius: 16px;

background:
rgba(
0,
0,
0,
0.18
);
}

.result h2 {

margin-top: 0;

font-size: 17px;
}

.result p {

margin-bottom: 0;

line-height: 1.9;

white-space: pre-wrap;
}

audio {

width: 100%;

margin-top: 22px;
}

button:disabled {

opacity: 0.6;

cursor: not-allowed;
}
