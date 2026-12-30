const recordButton = document.getElementById("recordButton");
const recordLabel = document.getElementById("recordLabel");
const statusEl = document.getElementById("status");
const transcriptEl = document.getElementById("transcript");
const answerEl = document.getElementById("answer");
const audioPlayer = document.getElementById("audioPlayer");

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
    "audio/ogg;codecs=opus",
  ];
  return options.find((type) => MediaRecorder.isTypeSupported(type)) || "";
}

async function startRecording() {
  try {
    stream = await navigator.mediaDevices.getUserMedia({ audio: true });

    const mimeType = pickMimeType();
    mediaRecorder = mimeType
      ? new MediaRecorder(stream, { mimeType })
      : new MediaRecorder(stream);

    audioChunks = [];
    mediaRecorder.addEventListener("dataavailable", (event) => {
      if (event.data.size > 0) {
        audioChunks.push(event.data);
      }
    });
    mediaRecorder.addEventListener("stop", sendAudio);
    mediaRecorder.start();

    recordLabel.textContent = "Stop Recording";
    recordButton.classList.add("recording");
    setStatus("Recording...");
  } catch (error) {
    console.error(error);
    setStatus("Microphone access failed.");
  }
}

function stopRecording() {
  if (!mediaRecorder || mediaRecorder.state === "inactive") {
    return;
  }

  mediaRecorder.stop();
  if (stream) {
    stream.getTracks().forEach((track) => track.stop());
  }

  recordButton.classList.remove("recording");
  recordButton.disabled = true;
  recordLabel.textContent = "Processing...";
  setStatus("Processing...");
}

async function readError(response) {
  try {
    const data = await response.json();
    return data.error || "An error occurred.";
  } catch (_) {
    return "An error occurred.";
  }
}

async function sendAudio() {
  const blob = new Blob(audioChunks, {
    type: mediaRecorder.mimeType || "audio/webm",
  });

  const extension = blob.type.includes("mp4")
    ? "mp4"
    : blob.type.includes("ogg")
      ? "ogg"
      : "webm";

  const formData = new FormData();
  formData.append("audio", blob, `recording.${extension}`);

  try {
    const response = await fetch("/api/assistant", {
      method: "POST",
      body: formData,
    });
    if (!response.ok) {
      throw new Error(await readError(response));
    }

    const header = (name) =>
      decodeURIComponent(response.headers.get(name) || "");
    transcriptEl.textContent = header("X-Transcript") || "-";
    answerEl.textContent = header("X-Answer") || "-";

    const audioBlob = await response.blob();
    audioPlayer.src = URL.createObjectURL(audioBlob);
    audioPlayer.hidden = false;
    setStatus("Complete.");
    // Browsers may block autoplay; the visible controls are the fallback.
    audioPlayer.play().catch(() => {});
  } catch (error) {
    console.error(error);
    setStatus(error.message || "Unexpected error.");
  } finally {
    recordLabel.textContent = "Start Recording";
    recordButton.disabled = false;
    mediaRecorder = null;
  }
}

recordButton.addEventListener("click", () => {
  if (mediaRecorder && mediaRecorder.state === "recording") {
    stopRecording();
  } else {
    startRecording();
  }
});
