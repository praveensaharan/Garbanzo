// Okaeri, the genkan tablet. Plain ES module, no build step.
//
// Face: the Perxona Connect Kit <sv-presenter> when keys are set, otherwise a drawn face.
// Voice: ElevenLabs WAV from /api/tts → presentWithAudio(); else Perxona's own voice; else the browser's.
// Ears: ElevenLabs Scribe via /api/stt (web/ears.js) when the server has a key; else the browser's recognition.
// Door: web/door.js notices someone coming in, on the tablet, and Okaeri greets first.
// Homework: a photo of the worksheet → /api/homework; the model reads it, the server's code marks it.
// うんどう: /api/exercise; a coach (our own VRM in Perxona's Direct mode) performs the routine, the camera measures
// movement on the tablet, and code scores it.
// Today's song: at pickup, /api/song (code picks the facts, both keys check the words); Eleven Music or the v4 voice sings.
// るすばん れんしゅう: /api/practice; scripted role-plays (the intercom, a phone call, the lock), marked by code (S19).

import * as scribe from "./ears.js";
import * as door from "./door.js";
import { ensureLogin } from "./login.js";

const $ = (s) => document.querySelector(s);
const presenter = $("#presenter");
const face = $("#face");
let cfg = null;
let ready = false;        // Perxona presenter is up
let unlocked = false;     // audio unlocked by a user gesture
let arrived = false;
let motions = [];
let recog = null;
let conversation = false; // keep listening after each reply
let busy = false;

// ── helpers ────────────────────────────────────────────────────────────────
async function api(path, body) {
  const res = await fetch(path, body ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) } : undefined);
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw Object.assign(new Error(data.detail || data.error || res.statusText), { status: res.status });
  return data;
}
const childId = () => $("#child").value;
const lang = () => $("#lang").value;
// The pill says one plain state; the brain and voice details sit in its tooltip.
const status = (t, detail = "") => { const s = $("#status"); s.textContent = t; s.title = detail; };

function logLine(who, text, meta = "") {
  const li = document.createElement("li");
  li.className = who;
  li.innerHTML = `<b>${who}</b> <span></span> <small></small>`;
  li.querySelector("span").textContent = text;
  li.querySelector("small").textContent = meta;
  const log = $("#log");
  log.append(li);
  log.scrollTop = log.scrollHeight; // scroll the log only; scrollIntoView moved the whole page off the avatar

}

function banner(text, ms = 4000) {
  const b = $("#banner");
  b.textContent = text;
  b.hidden = false;
  clearTimeout(banner.t);
  banner.t = setTimeout(() => (b.hidden = true), ms);
}

// ── avatar ─────────────────────────────────────────────────────────────────
// The Perxona chick is always the face: no drawn face and no browser voice stand in for it. It loads with retries and
// every action waits for it (whenReady) rather than going on without it. ?face=drawn exists only for automated tests.
let presenterScript = null;
let presenterHooked = false;
async function loadPresenter() {
  if (!cfg.perxona) throw new Error("Perxona keys are not set on the server");
  presenterScript ??= new Promise((resolve, reject) => {
    const s = Object.assign(document.createElement("script"), { type: "module", src: cfg.presenterUrl, onload: resolve, onerror: reject });
    document.head.append(s);
  }).catch((err) => { presenterScript = null; throw err; });
  await presenterScript;
  await customElements.whenDefined("sv-presenter");
  if (!presenterHooked) {
    presenterHooked = true;
    presenter.addEventListener("PRESENTER_STATUS", (e) => {
      ready = e.detail?.status === "Ready";
      if (ready) {
        status("Avatar ready", `${cfg.brain} brain, ${cfg.tts ? "ElevenLabs" : "Perxona voice"}`);
        $("#banner").hidden = true;
        $("#controls").classList.remove("waking");
      }
    });
    presenter.addEventListener("CONNECT_KEY_REJECTED", () => status("Perxona key rejected: reissue it in the console"));
  }
  const { connect_key } = await api("/api/connect-key");
  const target = { avatarId: cfg.target.avatarId, sceneId: cfg.target.sceneId };
  if (cfg.target.voiceId) target.voiceId = cfg.target.voiceId;
  await presenter.initializeWithConnectKey(connect_key, target);
  motions = (await api("/api/motions")).motions || [];
}

function whenReady(ms = 90000) {
  return new Promise((resolve) => {
    if (ready) return resolve(true);
    const end = Date.now() + ms;
    const t = setInterval(() => { if (ready || Date.now() > end) { clearInterval(t); resolve(ready); } }, 250);
  });
}

async function wake() {
  $("#start").hidden = true;
  $("#rail").hidden = $("#quick").hidden = $("#more").hidden = $("#notice").hidden = false;
  if (testFace) {   // automated UI tests only (?face=drawn): never reached by a family or a visitor
    face.hidden = false;
    face.dataset.emotion = "joy";
    presenter.hidden = true;
    return status("Drawn face (test mode)");
  }
  face.hidden = true;
  $("#controls").classList.add("waking");
  for (let attempt = 1; attempt <= 3; attempt++) {
    status(attempt === 1 ? "Waking the chick up…" : `Waking the chick up… (try ${attempt} of 3)`, "Perxona is loading the avatar; this can take a little while");
    banner("ひよこを おこしているよ… (waking the chick up)", 120000);
    try {
      await loadPresenter();
      if (await whenReady(60000)) return;
      throw new Error("the avatar took too long to get ready");
    } catch (err) {
      console.warn("presenter", err);
      if (attempt === 3) {
        $("#banner").hidden = true;
        $("#start").hidden = false;
        return status("The chick couldn't wake up: press Start to try again", err.message);
      }
      await pause(1500 * attempt);
    }
  }
}

function playMotion(category) {
  if (!ready) return;
  const ids = motions.filter((m) => m.category === category).map((m) => m.id);
  if (ids.length) presenter.playMotion?.(ids[Math.floor(Math.random() * ids.length)]);
}

// ── face moments: what the face shows that a voice alone can't ───────────────
// Camera and expression calls are in the current presenter's reference; the legacy presenter the chick uses may not
// have every one, so each is checked before it is called and skipped when missing. ?frame=fullbody changes the
// resting shot; ?close=-3 tunes how far the camera moves in on a concern.
const params = new URLSearchParams(location.search);
const REST_ANGLE = params.get("frame") === "fullbody" ? "fullbody" : "halfbody";
const CLOSE = Number(params.get("close") ?? -3);
const can = (method) => ready && typeof presenter[method] === "function";
const testFace = params.get("face") === "drawn";
const pause = (ms) => new Promise((r) => setTimeout(r, ms));

function camera(shot) { // "close" | "full" | "rest"
  try {
    if (!can("updateCameraAngle")) return;
    presenter.updateCameraAngle(shot === "full" ? "fullbody" : shot === "close" ? "halfbody" : REST_ANGLE);
    if (shot === "close" && can("updateCameraFOV")) presenter.updateCameraFOV({ distance: CLOSE, horizontal: 0, vertical: 0 });
  } catch (err) { console.warn("camera", shot, err); }
}

const GAZE = { down: "lookDown", up: "lookUp" };
function look(dir, weight = 0.7) { // "down" at the worksheet, "up" while thinking, null to look back at the child
  if (!can("setExpressionWeight")) return;
  try {
    for (const name of Object.values(GAZE)) presenter.setExpressionWeight(name, 0);
    if (dir) presenter.setExpressionWeight(GAZE[dir], weight);
  } catch (err) { console.warn("look", dir, err); }
}

// A new performance resets the camera to its resting shot, so a shot chosen for a line is applied again as it starts.
// Seen live on 2026-11-27: the reset lands a moment after PERFORMANCE_START, so the shot is held for the first 1.5 s.
function keepShot(shot) {
  const again = () => camera(shot);
  presenter.addEventListener("PERFORMANCE_START", again, { once: true });
  const hold = setInterval(again, 150);
  setTimeout(() => clearInterval(hold), 1500);
}

function expression(name, weight) {
  if (!can("setExpressionWeight")) return;
  try { presenter.setExpressionWeight(name, weight); } catch (err) { console.warn("expression", name, err); }
}
const clearFace = () => { try { if (can("resetExpressionWeights")) presenter.resetExpressionWeights(); } catch {} };

function waitForFinish(text, ms = 0) {
  // presentWithAudio()/present() resolve when queued; wait for the performance to end.
  return new Promise((resolve) => {
    const done = () => { presenter.removeEventListener("ALL_PERFORMANCE_FINISHED", done); clearTimeout(t); resolve(); };
    const t = setTimeout(done, Math.max(4000 + text.length * 180, ms + 3000));
    presenter.addEventListener("ALL_PERFORMANCE_FINISHED", done);
  });
}

function browserSay(text, voiceLang) {
  return new Promise((resolve) => {
    if (!("speechSynthesis" in window)) return resolve();
    speechSynthesis.cancel();
    const u = new SpeechSynthesisUtterance(text.replace(/\[[a-z ]+\]/gi, ""));
    u.lang = voiceLang;
    u.rate = voiceLang.startsWith("ja") ? 1.0 : 1.05;
    // Chrome can drop onend on long utterances; never let a lost event leave the tablet busy.
    const t = setTimeout(resolve, 4000 + text.length * 250);
    u.onend = u.onerror = () => { clearTimeout(t); resolve(); };
    speechSynthesis.speak(u);
  });
}

async function speak(res, voiceLang = "ja-JP") {
  logLine("okaeri", res.reply, `${res.emotion}/${res.intensity}, ${res.source}${res.alert ? ", ALERT" : ""}`);
  face.dataset.emotion = res.emotion;
  face.classList.toggle("lean", !!res.lean_in);
  if (testFace) return browserSay(res.reply, voiceLang);
  if (!ready) {
    status("One moment: the chick is still waking up");
    if (!(await whenReady())) return status("The chick isn't awake: press Start to try again");
  }

  presenter.interruptPresentation?.();
  // Gestures follow the words: Perxona's Motion Director picks them from the text being spoken. A motion played on top
  // here would cut those gestures off, so the code only chooses the emotion and, for a concern, the camera.
  const concern = !!res.lean_in;
  if (concern) {           // it heard you before it answers: the camera moves in and the face softens first
    camera("close");
    expression("sad", 0.35);
    await pause(700);
  }
  clearFace();             // while speaking, the presenter's own emotion drives the face
  if (concern) keepShot("close");
  const opts = { emotion: res.emotion, intensity: res.intensity };
  let audio = null;
  if (cfg.tts) {
    try {
      const r = await fetch("/api/tts", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ text: res.reply, tag: res.audio_tag }) });
      if (r.status === 200) audio = await r.arrayBuffer();
    } catch (err) { console.warn("tts", err); }
  }
  let out = audio ? await presenter.presentWithAudio(audio, res.reply, opts) : await presenter.present(res.reply, opts);
  if (!out?.success && audio) out = await presenter.present(res.reply, opts); // fall back to Perxona's voice
  if (!out?.success) console.warn("present failed", out?.code, out?.message);
  await waitForFinish(res.reply);
  if (concern) { await pause(600); camera("rest"); }
  afterglow(res.emotion);
}

// The feeling stays on the face for a moment after the words end, the way a person's does (code picks it from the
// emotion code already chose; a worry gets a soft face, never a grin).
const AFTERGLOW = {
  joy: ["happy", 0.45], excitement: ["happy", 0.55], admiration: ["happy", 0.4], gratitude: ["happy", 0.35],
  surprise: ["surprised", 0.35], realization: ["surprised", 0.25], caring: ["relaxed", 0.4], sadness: ["sad", 0.3],
  curiosity: ["relaxed", 0.25],
};
function afterglow(emotion) {
  const [name, weight] = AFTERGLOW[emotion] || [];
  if (!name) return;
  expression(name, weight);
  clearTimeout(afterglow.t);
  afterglow.t = setTimeout(() => { if (!busy) clearFace(); }, 1800);
}

async function playRelay(items) {
  for (const item of items.filter((i) => i.audio)) {
    banner(`${item.sender}からのメッセージ`, 15000);
    presenter.setListening?.(true);
    await new Promise((resolve) => {
      const a = new Audio(`/api/relay/${item.id}/audio`);
      a.onended = a.onerror = resolve;
      a.play().catch(resolve);
    });
    presenter.setListening?.(false);
  }
}

// ── the front door: it swings open when someone comes home ────────────────────
// Only the drawing moves (the 玄関 behind the chick); nothing here depends on the camera. The shoes appear once
// she's in, and stay until the demo starts the afternoon again.
const genkan = $("#genkan");
let doorSwungToday = false;
async function swingDoor({ shoes = false, holdMs = 1400 } = {}) {
  if (!genkan) return;
  doorSwungToday = true;
  genkan.classList.add("open");
  await pause(900 + holdMs);
  genkan.classList.remove("open");
  if (shoes) setTimeout(() => genkan.classList.add("home"), 500);
}

// ── conversation ───────────────────────────────────────────────────────────
function soft() {
  const s = {};
  if ($("#soft-tired").checked) s.voice = "tired";
  if ($("#soft-frown").checked) s.face = "frown";
  return Object.keys(s).length ? s : null;
}

// The door watcher can't tell who came in, so its greeting is a plain おかえり: the name, Mom's note and yesterday's
// story wait until the child answers ただいま (by voice or the button). The ear opens once to catch it (S16).
async function arrive(trigger = "button", listenAfter = true) {
  if (busy && !(await whenIdle())) return;
  busy = true;
  stopDoor();
  let waiting = false;
  try {
    // The door opens as she comes in: ただいま on a door that hasn't opened yet swings it at once; a door arrival
    // swings it once the server says it's a real arrival (walking past again within 30 minutes isn't).
    if (trigger !== "door" && !doorSwungToday) swingDoor({ shoes: true });
    presenter.setThinking?.(true);
    const res = await api("/api/arrive", { child_id: childId(), trigger });
    presenter.setThinking?.(false);
    if (res.skipped) return status("Greeted a moment ago", "the door watcher saw someone, but the child already arrived");
    if (trigger === "door") swingDoor({ shoes: true });
    waiting = !!res.await_tadaima;
    arrived = !waiting;
    if (waiting) status("Waiting for ただいま", "movement can't tell who came in: nothing personal until the child answers");
    await speak(res);
    await playRelay(res.relay || []);
  } catch (err) { status(`arrive failed: ${err.message}`); }
  finally { busy = false; presenter.setThinking?.(false); }
  if (waiting) {
    banner("「ただいま」って いってね", 8000);
    if (listenAfter) listen();   // the real door: open the ear for ただいま (the demo script taps step 2 instead)
  }
}

// ── the door watcher: speaks first ───────────────────────────────────────────
let stopWatching = null;
const doorButton = (on) => {
  $("#door").classList.toggle("on", on);
  $("#door").setAttribute("aria-pressed", String(on));
  $("#door span").textContent = on ? "Watching the door" : "Watch the door";
  $("#door-meter").hidden = !on;
};

function stopDoor() {
  stopWatching?.();
  stopWatching = null;
  doorButton(false);
}

async function watchDoor() {
  if (!door.supported()) return status("No camera here: press ただいま instead");
  try {
    const threshold = Number(new URLSearchParams(location.search).get("door")) || undefined; // ?door=0.02 to tune
    stopWatching = await door.watch({
      threshold,
      onLevel: (v) => ($("#door-level").value = v),
      onMotion: () => { stopWatching = null; doorButton(false); status("Someone came in"); arrive("door"); },
    });
    doorButton(true);
    status("Watching the door", "the camera stays on this tablet and turns off when someone comes in");
  } catch (err) {
    stopDoor();
    status("The camera is blocked: press ただいま instead", err.message);
  }
}

// ── homework: the model reads the sheet, code marks it ────────────────────────
let hwStream = null;
const MARKS = { right: "◯", wrong: "もういちど", blank: "まだ", unsure: "よめなかった" };

function stopCamera() {
  hwStream?.getTracks().forEach((t) => t.stop());
  hwStream = null;
  $("#hw-video").hidden = true;
}

async function openHomework() {
  stopDoor();
  stopListening();
  conversation = false;
  $("#hw-panel").hidden = false;
  $("#hw").setAttribute("aria-expanded", "true");
  $("#hw-marks").replaceChildren();
  $("#hw-photo").hidden = true;
  $("#hw-hint").textContent = "Hold the worksheet up to the camera, then press とる.";
  $("#hw-snap").disabled = true;
  try {
    hwStream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: "environment", width: { ideal: 1280 } }, audio: false });
    const v = $("#hw-video");
    v.srcObject = hwStream;
    v.hidden = false;
    await v.play();
    $("#hw-snap").disabled = false;
  } catch (err) {
    $("#hw-hint").textContent = "No camera: choose a photo instead.";
  }
}

function closeHomework() {
  stopCamera();
  $("#hw-panel").hidden = true;
  $("#hw").setAttribute("aria-expanded", "false");
}

// Photos go up as JPEG at most 1600 px wide: plenty to read a worksheet, small enough to send quickly.
async function toJpeg(source, width, height) {
  const scale = Math.min(1, 1600 / Math.max(width, height));
  const c = Object.assign(document.createElement("canvas"), { width: Math.round(width * scale), height: Math.round(height * scale) });
  c.getContext("2d").drawImage(source, 0, 0, c.width, c.height);
  return new Promise((resolve) => c.toBlob(resolve, "image/jpeg", 0.85));
}

// Wait for Okaeri to finish what it is saying (a photo taken mid-sentence is still checked).
async function whenIdle(ms = 20000) {
  for (const end = Date.now() + ms; busy && Date.now() < end;) await new Promise((r) => setTimeout(r, 200));
  return !busy;
}

async function checkHomework(blob) {
  if (!blob) return;
  if (busy) $("#hw-hint").textContent = "One moment…";
  if (!(await whenIdle())) { $("#hw-hint").textContent = "Okaeri is busy. Try again in a moment."; return; }
  busy = true;
  stopCamera();
  const photo = $("#hw-photo");
  URL.revokeObjectURL(photo.src);
  photo.src = URL.createObjectURL(blob);
  photo.hidden = false;
  $("#hw-hint").textContent = "Checking…";
  $("#hw-marks").replaceChildren();
  try {
    presenter.setThinking?.(true);
    look("down");          // it looks at the worksheet while it reads it
    const form = new FormData();
    form.append("child_id", childId());
    form.append("photo", blob, "worksheet.jpg");
    const r = await fetch("/api/homework", { method: "POST", body: form });
    const res = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(res.detail || res.error || r.statusText);
    presenter.setThinking?.(false);
    look(null);
    showMarks(res.homework);
    await speak(res);
  } catch (err) {
    $("#hw-hint").textContent = `That did not work: ${err.message}. Try another photo.`;
  } finally { busy = false; presenter.setThinking?.(false); look(null); }
}

function showMarks(hw) {
  if (!hw) { $("#hw-hint").textContent = "Try a clearer photo of a sums worksheet."; return; }
  $("#hw-hint").textContent = `${hw.total}もん中 ${hw.right}もん せいかい (${hw.right} of ${hw.total} right)`;
  $("#hw-marks").replaceChildren(...hw.items.map((i) => {
    const li = document.createElement("li");
    li.className = i.status;
    const what = Object.assign(document.createElement("span"), { textContent: `${i.label} ${i.problem}` });
    const mark = Object.assign(document.createElement("b"), { textContent: MARKS[i.status] || "" });
    li.append(what, mark);
    return li;
  }));
}

async function handle(text) {
  text = text.trim();
  if (!text) return;
  if (busy && !(await whenIdle())) return status("Okaeri is busy: try again in a moment");
  logLine("child", text);
  if (!arrived && /ただいま|i'?m home/i.test(text)) return arrive("voice");
  busy = true;
  try {
    presenter.setThinking?.(true);
    look("up", 0.35);      // a glance up while it thinks
    const res = await api("/api/turn", { child_id: childId(), text, soft: soft() });
    presenter.setThinking?.(false);
    look(null);
    if (res.alert) { lastAlert = Date.now(); banner(res.alert.action === "call_now" ? "ママにすぐしらせたよ" : "ママにつたえたよ"); }
    else if (res.await_tadaima) banner("「ただいま」って いってね", 6000);
    await speak(res);
    if (res.ended) conversation = false;
  } catch (err) { status(`turn failed: ${err.message}`); }
  finally { busy = false; presenter.setThinking?.(false); look(null); if (conversation) listen(); }
}

const micOn = (on) => {
  $("#mic").classList.toggle("on", on);
  $("#mic").setAttribute("aria-pressed", String(on));
  presenter.setListening?.(on);
};
let hearing = null; // AbortController for the Scribe turn in progress

function listen() {
  if (cfg.stt && scribe.supported()) return listenScribe();
  return listenBrowser();
}

async function listenScribe() {
  hearing?.abort();
  hearing = new AbortController();
  try {
    const text = await scribe.listenOnce({
      lang: lang().slice(0, 2),
      signal: hearing.signal,
      hooks: {
        onListening: () => micOn(true),
        onTranscribing: () => { micOn(false); presenter.setThinking?.(true); },
        onDone: () => { micOn(false); },
      },
    });
    if (text) return handle(text);
    if (conversation && !hearing.signal.aborted) listen(); // nothing heard: keep the ear open
  } catch (err) {
    micOn(false);
    presenter.setThinking?.(false);
    console.warn("scribe", err);
    status("Listening failed", `${err.message}: falling back to the browser's speech recognition`);
    if (conversation) listenBrowser();
  }
}

function stopListening() {
  hearing?.abort();
  recog?.abort();
}

function listenBrowser() {
  const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!SR) return status("no speech recognition in this browser: type instead");
  recog?.abort();
  recog = new SR();
  recog.lang = lang();
  recog.interimResults = false;
  recog.maxAlternatives = 1;
  recog.onstart = () => { $("#mic").classList.add("on"); $("#mic").setAttribute("aria-pressed", "true"); presenter.setListening?.(true); };
  recog.onend = () => { $("#mic").classList.remove("on"); $("#mic").setAttribute("aria-pressed", "false"); presenter.setListening?.(false); };
  recog.onresult = (e) => handle(e.results[0][0].transcript);
  recog.onerror = (e) => e.error !== "no-speech" && console.warn("speech", e.error);
  recog.start();
}

async function parentArrives() {
  if (busy && !(await whenIdle(30000))) return;
  busy = true;
  try {
    swingDoor({ holdMs: 1800 });   // Mom comes in
    const msg = await api("/api/parent/arrive", { child_id: childId() });
    // Today's song is written and made while the chick reads the summary, so nobody waits for it.
    const song = api("/api/song", { child_id: childId() }).catch((err) => { console.warn("song", err); return null; });
    await speak({ reply: msg.recap, emotion: "caring", intensity: "neutral", audio_tag: "[warmly]", motion: "talking", source: "recap" }, "en-US");
    const s = await song;
    if (s && !s.skipped) await sing(s);
  } catch (err) { status(`recap failed: ${err.message}`); }
  finally { busy = false; }
}

// ── うんどう: the coach shows each move, the child copies it ───────────────────
// The chick can't perform custom moves: Perxona's catalogue motions are its own engine's asset bundles. So for exercise
// time a second presenter, in Direct mode with the three.js engine, loads our own VRM and plays the routine clip that
// scripts/make_moves.py writes as its talking motion, while the counting voice plays. The camera only measures how much
// moved, on the tablet; one number per step goes to the server, which decides.
const nextFrame = () => new Promise((r) => requestAnimationFrame(r));
const COUNT_KANJI = ["いち", "に", "さん", "し", "ご", "ろく", "しち", "はち"];

function onceEvent(el, name, ms) {
  return new Promise((resolve) => {
    const t = setTimeout(() => resolve(false), ms);
    el.addEventListener(name, () => { clearTimeout(t); resolve(true); }, { once: true });
  });
}

async function startCoach(plan) {
  const wrap = $("#coach-wrap");
  const coach = document.createElement("sv-presenter");
  coach.setAttribute("engine", "threejs");   // Direct mode runs on the three.js engine
  wrap.replaceChildren(coach);
  wrap.hidden = false;
  const [avatar, clip] = await Promise.all([fetch(plan.coach).then((r) => r.blob()), fetch(plan.file).then((r) => r.blob())]);
  const out = await coach.initializeDirectWithBlobs({ avatar, gender: "female", headsTall: 8, motions: { talking: [clip] } });
  if (!out?.success) throw new Error(out?.message || "the coach did not load");
  await coach.resumeAudioPlayback?.().catch(() => {});
  try {
    coach.updateCameraAngle?.("fullbody");
    if (params.get("coach") !== "far") coach.updateCameraFOV?.({ distance: Number(params.get("coachzoom") ?? 0), horizontal: 0, vertical: 0 });
  } catch (err) { console.warn("coach camera", err); }
  presenter.hidden = true;
  return coach;
}

function endCoach() {
  const wrap = $("#coach-wrap");
  wrap.replaceChildren();
  wrap.hidden = true;
  if (ready) presenter.hidden = false;
}

// The step card follows the routine's timeline: the step's name during its lead-in, then the count.
function showStep(plan, elapsed) {
  const card = $("#move");
  const step = plan.steps.find((s) => elapsed < s.end_ms) || plan.steps.at(-1);
  card.querySelector("b").textContent = step.name;
  card.querySelector("small").textContent = `${step.en} · ${step.say}`;
  const count = Math.floor((elapsed - step.go_ms) / plan.count_ms);
  card.querySelector(".count").textContent = elapsed < step.go_ms ? "よーい" : COUNT_KANJI[Math.min(count, 7)];
}

async function exercise() {
  if (busy) return;
  busy = true;
  stopDoor();
  const card = $("#move");
  let stopMeter = null;
  try {
    const plan = await api("/api/exercise", { child_id: childId() });
    if (plan.skipped) return banner("きょうの うんどうは おしまい！ (enough exercise for today)");
    card.hidden = false;
    card.querySelector("b").textContent = "じゅんび…";
    card.querySelector(".count").textContent = "";
    card.querySelector("small").textContent = "Getting the coach ready";
    const voice = await fetch(plan.audio).then((r) => r.arrayBuffer());
    let coach = null;
    if (ready) coach = await startCoach(plan).catch((err) => { console.warn("coach", err); endCoach(); return null; });

    const levels = [];
    if (door.supported()) stopMeter = await door.meter({ onLevel: (level, at) => levels.push([at, level]) }).catch(() => null);

    let start = performance.now();
    let finished;
    if (coach) {
      const began = onceEvent(coach, "PERFORMANCE_START", 5000);
      finished = onceEvent(coach, "ALL_PERFORMANCE_FINISHED", plan.duration_ms + 6000);
      const words = plan.steps.map((s) => s.name).join("、");
      const out = await coach.presentDirect({ audio: voice, displayText: words, presentationScript: words, motions: [] });
      if (!out?.success) throw new Error(out?.message || "the coach could not start");
      await began;
      start = performance.now();
    } else {           // the drawn face: the counting voice and the step card carry it
      const url = URL.createObjectURL(new Blob([voice], { type: "audio/wav" }));
      finished = playFile(url).then(() => URL.revokeObjectURL(url));
      start = performance.now();
    }
    let running = true;
    finished.then(() => (running = false));
    while (running && performance.now() - start < plan.duration_ms + 6000) {
      showStep(plan, performance.now() - start);
      await nextFrame();
    }
    stopMeter?.();
    stopMeter = null;

    // one number per step: the share of its counted part in which something moved (nothing else leaves the tablet)
    const active = {};
    for (const s of plan.steps) {
      const inside = levels.filter(([at]) => at - start >= s.go_ms && at - start < s.end_ms);
      if (inside.length) active[s.id] = inside.filter(([, level]) => level > 0.02).length / inside.length;
    }
    card.hidden = true;
    endCoach();
    const res = await api("/api/exercise/done", { child_id: childId(), routine: plan.routine, active });
    await speak(res);
  } catch (err) {
    status(`exercise failed: ${err.message}`);
  } finally {
    stopMeter?.();
    card.hidden = true;
    endCoach();
    busy = false;
  }
}

// ── るすばん れんしゅう: practise the moments parents worry about most (S19) ───────────
// Every line is code's (okaeri/practice.py) and code marks every pick; the model is never asked. The chime is the
// tablet's own, after the chick says it's practice, so the child never learns to ignore (or run to) the real door.
// What the drawn screen shows for each scene: the intercom's camera, an incoming call, the lock on the door.
const SCREENS = {
  doorbell: `<svg class="scene" viewBox="0 0 160 100" preserveAspectRatio="xMidYMid slice" aria-hidden="true">
    <rect width="160" height="100" fill="#6f8a8f"/>
    <rect y="74" width="160" height="26" fill="#56707a"/>
    <rect x="118" y="6" width="30" height="70" rx="2" fill="#80999e"/><rect x="122" y="10" width="22" height="62" fill="#8aa4a8"/>
    <rect x="14" y="14" width="26" height="20" rx="2" fill="#87a1a5"/>
    <path d="M28 100 q2 -34 44 -36 q42 2 44 36z" fill="#2f4f66"/>
    <path d="M60 66 l12 10 l12 -10" fill="none" stroke="#e9eef0" stroke-width="3"/>
    <rect x="66" y="52" width="12" height="12" fill="#e2bf9c"/>
    <circle cx="72" cy="42" r="15" fill="#f0d0ae"/>
    <path d="M56 40 q0 -19 16 -19 q16 0 16 19z" fill="#2f4f66"/><rect x="70" y="33" width="27" height="5" rx="2.5" fill="#24404f"/>
    <circle cx="66.5" cy="45" r="1.8" fill="#2b2620"/><circle cx="77.5" cy="45" r="1.8" fill="#2b2620"/>
    <path d="M68 51 q4 2 8 0" stroke="#9c6b4e" stroke-width="1.6" fill="none" stroke-linecap="round"/>
    <rect x="88" y="66" width="34" height="27" rx="2" fill="#c99b63"/><rect x="88" y="75" width="34" height="5" fill="#e9cf9c"/>
    <path d="M92 70 h8" stroke="#a87b45" stroke-width="2"/>
    <circle cx="10" cy="19" r="3" fill="#e5484d"/><text x="17" y="22" font-size="9" font-family="system-ui, sans-serif" fill="#f4f7f8">LIVE</text>
    <rect width="160" height="100" fill="url(#scene-vignette)"/>
    <defs><radialGradient id="scene-vignette" cx=".5" cy=".5" r=".72"><stop offset=".55" stop-color="#000" stop-opacity="0"/><stop offset="1" stop-color="#000" stop-opacity=".5"/></radialGradient></defs>
  </svg>`,
  phone: `<svg class="scene" viewBox="0 0 160 100" preserveAspectRatio="xMidYMid slice" aria-hidden="true">
    <rect width="160" height="100" fill="#26323a"/>
    <g transform="translate(40 50)">
      <circle r="22" fill="#2f8f5b"/>
      <path d="M-9 -11 c-3 0 -5 3 -4 6 c3 9 9 15 18 18 c3 1 6 -1 6 -4 l0 -4 c0 -1 -1 -2 -2 -2 l-6 -2 c-1 0 -2 0 -3 1 l-2 2 c-4 -2 -7 -5 -9 -9 l2 -2 c1 -1 1 -2 1 -3 l-2 -6 c0 -1 -1 -2 -2 -2z" fill="#fff"/>
      <path d="M24 -14 q8 14 0 28 M30 -20 q12 20 0 40" stroke="#7fd1a2" stroke-width="3" fill="none" stroke-linecap="round"/>
    </g>
    <text x="80" y="46" font-size="20" font-weight="700" font-family="system-ui, 'Hiragino Sans', sans-serif" fill="#f4f7f8">非通知</text>
    <text x="80" y="64" font-size="9" font-family="system-ui, sans-serif" fill="#b8c4ca">No caller ID</text>
  </svg>`,
  null: `<svg class="scene" viewBox="0 0 160 100" preserveAspectRatio="xMidYMid slice" aria-hidden="true">
    <rect width="160" height="100" fill="#efe2cd"/>
    <rect x="40" y="6" width="80" height="94" rx="3" fill="#b98652"/><rect x="46" y="12" width="68" height="88" fill="#c79563"/>
    <rect x="94" y="36" width="14" height="30" rx="4" fill="#d9d4cb" stroke="#a29a8d" stroke-width="2"/>
    <rect x="99.5" y="40" width="3" height="22" rx="1.5" fill="#8a8378" transform="rotate(90 101 51)"/>
    <g transform="translate(16 64) rotate(-30)">
      <circle r="9" fill="#e3c27a" stroke="#a8823a" stroke-width="2"/><circle r="3" fill="#efe2cd"/>
      <path d="M9 -2 h20 v4 h-4 v4 h-4 v-4 h-12z" fill="#e3c27a" stroke="#a8823a" stroke-width="1.5"/>
    </g>
    <path d="M112 30 a14 14 0 0 1 0 42" stroke="#2f7550" stroke-width="3" fill="none" stroke-linecap="round"/>
    <path d="M108 70 l4 3 l3 -5" stroke="#2f7550" stroke-width="3" fill="none" stroke-linecap="round" stroke-linejoin="round"/>
  </svg>`,
};
let drillPlan = null;
let actx = null;

function audioContext() { // created inside the button's click, so the browser lets it play
  try { actx ??= new (window.AudioContext || window.webkitAudioContext)(); actx.resume?.(); } catch {}
  return actx;
}

function chime(kind) {
  const ctx = audioContext();
  if (!ctx || !kind) return Promise.resolve();
  const tone = (freq, start, dur, vol = 0.16) => {
    const o = ctx.createOscillator(), g = ctx.createGain();
    o.type = "sine";
    o.frequency.value = freq;
    g.gain.setValueAtTime(0.0001, start);
    g.gain.exponentialRampToValueAtTime(vol, start + 0.02);
    g.gain.exponentialRampToValueAtTime(0.0001, start + dur);
    o.connect(g).connect(ctx.destination);
    o.start(start);
    o.stop(start + dur + 0.05);
  };
  const t = ctx.currentTime + 0.05;
  if (kind === "doorbell") { tone(784, t, 0.8); tone(622, t + 0.5, 1.3); return pause(1900); }   // ピン、ポーン
  for (let ring = 0; ring < 2; ring++)                                                            // プルルル ×2
    for (let i = 0; i < 12; i++) tone(i % 2 ? 440 : 480, t + ring * 1.1 + i * 0.05, 0.05, 0.1);
  return pause(2300);
}

function showDrill(plan) {
  $("#drill-title").textContent = plan.title;
  const screen = $("#drill-screen");
  screen.innerHTML = SCREENS[plan.sound] || SCREENS.null;
  $("#drill-caller").hidden = true;
  $("#drill-choices").replaceChildren();
  $("#drill").hidden = false;
}

function hideDrill() {
  $("#drill").hidden = true;
  drillPlan = null;
}

function showChoices(plan) {
  if (plan.caller) {
    $("#drill-caller").textContent = `「${plan.caller}」`;
    $("#drill-caller").hidden = false;
  }
  $("#drill-choices").replaceChildren(...plan.choices.map((c) => {
    const b = Object.assign(document.createElement("button"), { type: "button", textContent: c.label });
    b.addEventListener("click", () => { unlockAudio(); pick(c, b); });
    return b;
  }));
}

async function practice() {
  audioContext();
  if (busy && !(await whenIdle())) return status("Okaeri is busy: try again in a moment");
  stopDoor();
  stopListening();
  conversation = false;
  busy = true;
  try {
    const plan = await api("/api/practice", { child_id: childId() });
    if (plan.skipped) return banner("きょうの れんしゅうは おしまい！ (enough practice for today)");
    drillPlan = plan;
    await speak(plan.intro);
    showDrill(plan);
    if (plan.sound) {
      $("#drill-screen").classList.add("ring");
      expression("surprised", 0.5);   // it hears the bell too
      await chime(plan.sound);
      $("#drill-screen").classList.remove("ring");
      clearFace();
    }
    await speak(plan.cue);
    showChoices(plan);
  } catch (err) {
    status(`practice failed: ${err.message}`);
    hideDrill();
  } finally { busy = false; }
}

async function pick(choice, button) {
  if (busy || !drillPlan) return;
  const plan = drillPlan;
  busy = true;
  const buttons = [...$("#drill-choices").children];
  buttons.forEach((b) => (b.disabled = true));
  try {
    const res = await api("/api/practice/answer", { child_id: childId(), scenario: plan.scenario, choice: choice.id });
    const done = !!res.practice?.done;
    button.classList.add(done ? "right" : "wrong");
    await speak(res);
    if (done) {
      banner(`れんしゅう できた！ ${plan.parent}にも つたえたよ`, 5000);
      expression("happy", 0.6);
      setTimeout(() => { hideDrill(); clearFace(); }, 1500);
    }
  } catch (err) {
    status(`practice failed: ${err.message}`);
    if (err.status === 409) hideDrill();   // the server lost the practice (a restart): start again
  } finally {
    busy = false;
    buttons.forEach((b) => (b.disabled = b.classList.contains("wrong") || b.classList.contains("right")));
  }
}

// ── the demo script: each beat is one tap (no camera, microphone or worksheet needed) ──
async function sampleHomework() {
  $("#hw-panel").hidden = false;
  $("#hw").setAttribute("aria-expanded", "true");
  $("#hw-hint").textContent = "Checking the sample sheet…";
  const r = await fetch("/static/img/sample-worksheet.jpg");
  await checkHomework(r.ok ? await r.blob() : null);
}

// What to notice at each beat (for anyone trying the demo): one plain sentence on why the moment matters.
const NOTICE = {
  door: "Someone walks in. Movement can't tell a child from a stranger, so the chick says a plain おかえり: no name, no Mom's note. Mom's phone only hears \"someone came in\".",
  tadaima: "Hana answers ただいま. Now it greets her by name, passes on Mom's note and asks about yesterday's quarrel. Mom's phone: \"Hana got home\".",
  frog: "A happy moment. It's kept for tonight: the pickup summary tells Mom what to ask about, and it can go into today's song.",
  homework: "The model only reads the sheet. Code works out every answer, marks it and writes the hint, never the answer. Mom's phone: the score and what to practise.",
  practice: "Home-alone practice: the intercom rings. Scripted and marked by code, not the model. Tap a wrong answer first: the chick explains, and Mom's phone gets the first pick.",
  pushed: "A worry. The camera moves in and the face softens before it answers, and it says it will tell Mom. Mom's phone gets the kind of thing and the time, never her words.",
  parent: "Mom gets home. A summary from the day's log (code checks every time it mentions), then today's song from the happy moments, sung by Eleven Music.",
};
const notice = (html) => { $("#notice").innerHTML = html; };

const RAIL = {
  door: () => arrive("door", false),
  tadaima: () => handle("ただいま！"),
  frog: () => handle("きょう ずこうで カエルの えを かいたよ！"),
  homework: sampleHomework,
  practice: () => practice(),
  pushed: () => handle("きょう やすみじかんに けんたくんに おされた"),
  parent: () => parentArrives(),
};

async function resetDemo() {
  if (busy && !(await whenIdle())) return;
  await api("/api/demo/reset", {});
  arrived = false;
  doorSwungToday = false;
  genkan?.classList.remove("open", "home");
  hideDrill();
  closeHomework();
  $("#log").replaceChildren();
  document.querySelectorAll("#rail [data-step]").forEach((b) => b.classList.remove("done"));
  notice("A fresh afternoon: 3:40 p.m., Hana lets herself into an empty flat. Tap <b>1</b> to begin.");
  banner("あたらしい ごごが はじまるよ (a fresh afternoon)", 3000);
  status(ready ? "Avatar ready" : "Ready", "the demo family is back to the start of the afternoon");
}

// ── today's song ──────────────────────────────────────────────────────────────
function showLyrics(s) {
  const box = $("#lyrics");
  box.replaceChildren(...s.lines.map((line, i) => {
    const p = document.createElement("p");
    p.textContent = line;
    if (s.lines_en?.[i]) p.append(Object.assign(document.createElement("small"), { textContent: s.lines_en[i] }));
    return p;
  }));
  box.hidden = false;
}

function playFile(url) {
  return new Promise((resolve) => {
    const a = new Audio(url);
    a.onended = a.onerror = resolve;
    a.play().catch(resolve);
  });
}

// Lip-sync on singing is untested on the presenter: ?song=audio plays the file through <audio> with joyful motions.
async function sing(s) {
  logLine("okaeri", `♪ ${s.lines.join(" / ")}`, `today's song: ${s.kind}, words by ${s.source}`);
  face.dataset.emotion = "joy";
  showLyrics(s);
  const words = s.lines.join("　");
  try {
    let audio = null;
    if (s.url) {
      const r = await fetch(s.url).catch(() => null);
      if (r?.ok) audio = await r.arrayBuffer();
    }
    if (testFace) return audio ? await playFile(s.url) : await browserSay(s.lines.join("。"), "ja-JP");
    if (!ready) await whenReady();
    presenter.interruptPresentation?.();
    camera("full");        // it sings with its whole body
    keepShot("full");
    const opts = { emotion: "joy", intensity: "high" };
    if (audio && params.get("song") !== "audio") {
      const out = await presenter.presentWithAudio(audio, words, opts);
      if (out?.success) return await waitForFinish(words, s.duration_ms);
      console.warn("song via presenter failed", out?.code, out?.message);
    }
    if (audio) {
      playMotion("talking");
      const sway = setInterval(() => playMotion("talking"), 4000);
      await playFile(s.url);
      return clearInterval(sway);
    }
    const out = await presenter.present(words, opts);  // no ElevenLabs audio: Perxona's own voice says the words
    if (out?.success) await waitForFinish(words);
  } finally {
    $("#lyrics").hidden = true;
    if (ready) {
      camera("rest");
      expression("happy", 0.6);   // the smile stays a moment after the song
      setTimeout(clearFace, 1500);
    }
  }
}

// ── wiring ─────────────────────────────────────────────────────────────────
// Browsers only allow audio after a user gesture, and Perxona's resumeAudioPlayback()
// only exists once the presenter has loaded, so every button calls this first,
// synchronously inside its click, until it has worked once.
function unlockAudio() {
  if (unlocked || !ready || !presenter.resumeAudioPlayback) return;
  unlocked = true;
  presenter.resumeAudioPlayback().catch((err) => { unlocked = false; console.warn("audio unlock", err); });
}

$("#start").addEventListener("click", () => { audioContext(); wake(); });
// One face: the chick. うんどう brings in a second avatar (the VRM coach), so it is off unless ?exercise=1.
$("#move-btn").hidden = params.get("exercise") !== "1";
$("#home").addEventListener("click", () => { unlockAudio(); arrive("button"); });
$("#door").addEventListener("click", () => { unlockAudio(); stopWatching ? stopDoor() : watchDoor(); });
$("#hw").addEventListener("click", () => { unlockAudio(); $("#hw-panel").hidden ? openHomework() : closeHomework(); });
$("#hw-close").addEventListener("click", closeHomework);
$("#move-btn").addEventListener("click", () => { unlockAudio(); exercise(); });
$("#drill-btn").addEventListener("click", () => { unlockAudio(); practice(); });
document.querySelectorAll("#rail [data-step]").forEach((b) => b.addEventListener("click", async () => {
  unlockAudio();
  audioContext();
  b.classList.add("running");
  notice(`<b>${b.textContent.split(" · ")[0]}.</b> ${NOTICE[b.dataset.step]}`);
  try {
    await RAIL[b.dataset.step]();
    b.classList.add("done");
    const next = b.nextElementSibling;
    if (next?.dataset.step) $("#notice").insertAdjacentHTML("beforeend", ` <span class="next">Next: tap <b>${next.textContent.split(" · ")[0]}</b>.</span>`);
  }
  catch (err) { status(`demo step failed: ${err.message}`); }
  finally { b.classList.remove("running"); }
}));
$("#reset").addEventListener("click", () => { unlockAudio(); resetDemo().catch((err) => status(`reset failed: ${err.message}`)); });
$("#drill-close").addEventListener("click", hideDrill);
$("#hw-snap").addEventListener("click", async () => {
  unlockAudio();
  if (!hwStream) return openHomework(); // after a check: the camera comes back for the next photo
  const v = $("#hw-video");
  if (v.videoWidth) checkHomework(await toJpeg(v, v.videoWidth, v.videoHeight));
});
$("#hw-choose").addEventListener("click", () => { unlockAudio(); $("#hw-file").click(); });
$("#hw-file").addEventListener("change", async (e) => {
  const file = e.target.files?.[0];
  e.target.value = "";
  if (!file) return;
  const bitmap = await createImageBitmap(file).catch(() => null);
  checkHomework(bitmap ? await toJpeg(bitmap, bitmap.width, bitmap.height) : file);
});
$("#hw-sample").addEventListener("click", async () => {
  unlockAudio();
  const r = await fetch("/static/img/sample-worksheet.jpg");
  checkHomework(r.ok ? await r.blob() : null);
});
$("#mic").addEventListener("click", () => { unlockAudio(); conversation = !conversation; conversation ? listen() : stopListening(); });
$("#say").addEventListener("submit", (e) => { e.preventDefault(); unlockAudio(); stopListening(); const t = $("#text").value; $("#text").value = ""; handle(t); });
$("#parent-home").addEventListener("click", () => { unlockAudio(); parentArrives(); });

// Idle life: now and then, when nobody is talking, a fidget, a glance or a small smile (never on a worried day).
let lastAlert = 0;
setInterval(() => {
  if (!ready || busy || !$("#drill").hidden || Date.now() - lastAlert < 120000) return;
  const r = Math.random();
  if (r < 0.3) playMotion("idle");
  else if (r < 0.45) { look(Math.random() < 0.5 ? "up" : "down", 0.3); setTimeout(() => look(null), 900); }
  else if (r < 0.6) { expression("happy", 0.25); setTimeout(() => { if (!busy) clearFace(); }, 1400); }
}, 7000);

await ensureLogin("tablet"); // the family passcode, once per device (rule A10)
cfg = await api("/api/config");
for (const c of cfg.children) $("#child").append(new Option(`${c.name} (${c.name_en})`, c.id));
status("Ready to start", `${cfg.brain} brain`);
