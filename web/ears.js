// Okaeri's ears: record one utterance, stop on silence, transcribe with ElevenLabs Scribe on the server.
//
// The key never reaches the browser: the clip is posted to /api/stt. Voice activity detection is a simple
// loudness check against the room's noise floor (measured in the first 300 ms), which is enough to end a
// child's turn ~1 s after they stop talking. No audio is kept after it is transcribed.

const FRAME_MS = 50;
const CALIBRATE_MS = 300;
const END_SILENCE_MS = 1100;  // stop this long after the last speech
const MAX_TURN_MS = 12000;    // a turn never runs longer than this
const NO_SPEECH_MS = 7000;    // give up if nobody speaks

let stream = null;
let audioCtx = null;

async function microphone() {
  if (!stream) {
    stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true } });
  }
  audioCtx ??= new AudioContext();
  if (audioCtx.state === "suspended") await audioCtx.resume();
  return stream;
}

export function supported() {
  return !!(navigator.mediaDevices?.getUserMedia && window.MediaRecorder);
}

/**
 * Listen for one utterance. Resolves with the transcript ("" if nothing was said or heard).
 * hooks: onListening(), onHeard() (speech started), onTranscribing(), onDone()
 */
export async function listenOnce({ lang = "ja", hooks = {}, signal } = {}) {
  const input = await microphone();
  const source = audioCtx.createMediaStreamSource(input);
  const analyser = audioCtx.createAnalyser();
  analyser.fftSize = 1024;
  source.connect(analyser);
  const samples = new Float32Array(analyser.fftSize);
  const rms = () => {
    analyser.getFloatTimeDomainData(samples);
    let sum = 0;
    for (const s of samples) sum += s * s;
    return Math.sqrt(sum / samples.length);
  };

  const mime = ["audio/webm;codecs=opus", "audio/webm", "audio/mp4"].find((m) => MediaRecorder.isTypeSupported(m)) || "";
  const recorder = new MediaRecorder(input, mime ? { mimeType: mime } : undefined);
  const chunks = [];
  recorder.ondataavailable = (e) => e.data.size && chunks.push(e.data);
  const stopped = new Promise((resolve) => (recorder.onstop = resolve));
  recorder.start(250);
  hooks.onListening?.();

  // Voice activity detection.
  const started = performance.now();
  let floor = 0, frames = 0, threshold = 0.02, heard = false, lastVoice = 0;
  await new Promise((resolve) => {
    const tick = setInterval(() => {
      const now = performance.now(), level = rms();
      if (now - started < CALIBRATE_MS) { floor += level; frames += 1; return; }
      if (frames) { threshold = Math.max(0.015, (floor / frames) * 2.5); frames = 0; }
      if (level > threshold) {
        if (!heard) hooks.onHeard?.();
        heard = true;
        lastVoice = now;
      }
      const done = signal?.aborted
        || now - started > MAX_TURN_MS
        || (heard && now - lastVoice > END_SILENCE_MS)
        || (!heard && now - started > NO_SPEECH_MS);
      if (done) { clearInterval(tick); resolve(); }
    }, FRAME_MS);
  });
  recorder.stop();
  await stopped;
  source.disconnect();
  if (!heard || signal?.aborted) { hooks.onDone?.(); return ""; }

  hooks.onTranscribing?.();
  const form = new FormData();
  form.append("audio", new Blob(chunks, { type: recorder.mimeType || "audio/webm" }), "turn.webm");
  form.append("lang", lang);
  try {
    const res = await fetch("/api/stt", { method: "POST", body: form });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(data.detail || res.statusText);
    return (data.text || "").trim();
  } finally {
    hooks.onDone?.();
  }
}
