// Okaeri, the parent's phone: alerts, arrival and pickup recap, voice notes, memory book.

import { ensureLogin } from "./login.js";

const $ = (s) => document.querySelector(s);
const CHILD = new URLSearchParams(location.search).get("child") || "hana";

function card(msg) {
  if (msg.type === "reset") { $("#feed").replaceChildren(); loadMemory().catch(() => {}); return; }   // the demo started again
  const li = document.createElement("li");
  li.className = `card ${msg.type} ${msg.severity || ""}`;
  const title = {
    alert: msg.severity === "urgent" ? "Call now" : "Check in",
    arrived: "Home",
    homework: "Homework",
    recap: "Pickup summary",
    song: "Today's song",
    exercise: "Exercise time",
    practice: "Home-alone practice",
    door: "Someone came in",
  }[msg.type] || msg.type;
  const body = {
    alert: () => msg.message,
    arrived: () => `${msg.name} got home at ${msg.at}.${msg.trigger === "voice" ? " They answered ただいま at the door." : ""}`,
    door: () => "The door watcher saw movement. Okaeri said a plain おかえり and is waiting for ただいま before it says anything personal.",
    practice: () => msg.line,
    homework: () => homeworkLine(msg),
    recap: () => msg.recap,
    song: () => SONG_KIND[msg.kind] || "",
    exercise: () => msg.line,
  }[msg.type]?.() ?? "";
  li.innerHTML = `<b></b><small></small><p></p>`;
  li.querySelector("b").textContent = title;
  li.querySelector("small").textContent = msg.at ? ` ${msg.at}` : "";
  li.querySelector("p").textContent = body;
  if (msg.type === "song") songParts(li, msg);
  if (msg.type === "alert") {
    const a = document.createElement("a");
    a.href = "tel:"; // the real app would hold the tablet's call link
    a.className = "button";
    a.innerHTML = `<svg class="i" aria-hidden="true"><use href="#i-phone"/></svg>Call`;
    li.append(a);
    if (navigator.userActivation?.hasBeenActive) navigator.vibrate?.([200, 100, 200]); // Chrome blocks it before a tap
  }
  $("#feed").prepend(li);
}

// Today's song: the words (never the child's own words), their English, and the recording to keep.
const SONG_KIND = {
  music: "Okaeri sang this with Eleven Music, made from today's happy moments.",
  sung: "Okaeri sang this, made from today's happy moments.",
  text: "Okaeri said these words, made from today's happy moments.",
};
function songParts(li, msg) {
  const words = Object.assign(document.createElement("p"), { className: "lines", textContent: msg.lines.join("\n") });
  li.append(words);
  if (msg.lines_en?.length) li.append(Object.assign(document.createElement("p"), { className: "hint", textContent: msg.lines_en.join(" / ") }));
  if (msg.file) {
    const audio = Object.assign(document.createElement("audio"), { controls: true, preload: "none" });
    audio.src = `/api/song/${encodeURIComponent(msg.child_id)}/audio?f=${encodeURIComponent(msg.file)}`;
    li.append(audio);
  }
}

// Counts and problems only: the marks were worked out by code, and nothing the child said is in here.
function homeworkLine(m) {
  let line = `${m.name} checked a sums worksheet: ${m.right} of ${m.total} right`;
  if (m.blank) line += `, ${m.blank} left blank`;
  line += ".";
  if (m.to_practise?.length) line += ` To practise: ${m.to_practise.join(", ")}.`;
  return line;
}

function connect() {
  const ws = new WebSocket(`${location.protocol === "https:" ? "wss" : "ws"}://${location.host}/ws/parent`);
  ws.onopen = () => ($("#conn").textContent = "live");
  ws.onclose = () => { $("#conn").textContent = "reconnecting…"; setTimeout(connect, 2000); };
  ws.onmessage = (e) => { const msg = JSON.parse(e.data); if (msg.child_id === CHILD || !msg.child_id) { card(msg); loadMemory(); } };
  setInterval(() => ws.readyState === 1 && ws.send("ping"), 25000);
}

async function loadMemory() {
  let data;
  try {
    const r = await fetch(`/api/parent/memory/${CHILD}`);
    if (!r.ok) throw new Error(r.statusText);
    data = await r.json();
  } catch (err) { console.warn("memory", err); return; }
  $("#facts").replaceChildren(...data.facts.map((f) => item(f.kind, f.text, () =>
    fetch(`/api/parent/fact/${f.id}`, { method: "DELETE" }))));
  $("#threads").replaceChildren(...data.threads.map((t) => item(t.state, t.topic, () =>
    fetch(`/api/parent/thread/${t.id}/archive`, { method: "POST" }), "Archive")));
}

const sentence = (s) => s.charAt(0).toUpperCase() + s.slice(1);

// One memory row: a quiet label (the fact's kind or the story's state), the text, and its action.
function item(kind, text, remove, action = "Delete") {
  const li = document.createElement("li");
  const label = Object.assign(document.createElement("span"), { className: "kind", textContent: sentence(kind) });
  const b = document.createElement("button");
  b.type = "button";
  b.textContent = action;
  b.setAttribute("aria-label", `${action}: ${text}`);
  b.onclick = async () => {
    b.disabled = true;
    const r = await remove().catch(() => null);
    if (r?.ok) return loadMemory();
    b.disabled = false;
    b.textContent = `${action} failed. Retry`;
  };
  li.append(label, text, " ", b);
  return li;
}

// Voice note: recorded here, played on the tablet as the parent's own recording.
let recorder = null;
const recState = (t) => ($("#rec-state").textContent = t);
const recButton = (recording) => {
  $("#rec").setAttribute("aria-pressed", String(recording));
  $("#rec span").textContent = recording ? "Stop" : "Record voice note";
};
$("#rec").addEventListener("click", async () => {
  if (recorder?.state === "recording") return recorder.stop();
  let stream;
  try {
    stream = await navigator.mediaDevices.getUserMedia({ audio: true });
  } catch (err) {
    return recState("The microphone is blocked. Allow it in the browser, or type a note below.");
  }
  const chunks = [];
  recorder = new MediaRecorder(stream);
  recorder.ondataavailable = (e) => chunks.push(e.data);
  recorder.onstop = async () => {
    stream.getTracks().forEach((t) => t.stop());
    recButton(false);
    const form = new FormData();
    form.append("child_id", CHILD);
    form.append("audio", new Blob(chunks, { type: recorder.mimeType }), "note.webm");
    recState("saving…");
    const r = await fetch("/api/parent/voice-note", { method: "POST", body: form }).catch(() => null);
    recState(r?.ok ? "saved: it will play when your child gets home" : "That did not save. Record it again in a minute.");
  };
  recorder.start();
  recButton(true);
  recState("recording…");
});

$("#note").addEventListener("submit", async (e) => {
  e.preventDefault();
  const text = $("#note-text").value.trim();
  if (!text) return;
  const r = await fetch("/api/parent/text-note", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ child_id: CHILD, text }) }).catch(() => null);
  if (!r?.ok) return recState("That note did not save. Try again in a minute.");
  $("#note-text").value = "";
  recState("note saved");
});

await ensureLogin("parent"); // parent access: the memory book, notes and the live feed (rule A10)
connect();
loadMemory();
