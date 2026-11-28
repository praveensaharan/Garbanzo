# Okaeri: architecture and engineering rules

Okaeri is a companion on a tablet in the 玄関 (front entrance) for the after-school hours. A child comes home, Okaeri notices and greets them by name, remembers their day, checks their sums homework, tells a parent when something is wrong (an alert, never a transcript), and when the parent gets home, says what to ask about.

This document is the contract for the code. Rule IDs (A1, S3, …) are cited in comments and tests.

---

## 1. Stack

| Layer | Choice | Why |
|---|---|---|
| Server | Python 3.12, FastAPI, Uvicorn, SQLite | One process, no build step, easy to deploy on Cloud Run |
| Front end | Plain HTML/CSS/ES modules (no build) | The tablet and phone pages load instantly and are easy to read |
| Face | Perxona Connect Kit `<sv-presenter>` (legacy presenter), chick mascot on the transparent scene over `web/genkan.svg` | Expressive 3D avatar with 13 emotions and 60 motions |
| Voice | ElevenLabs `eleven_v4` via HTTP → WAV → `presentWithAudio()` | Natural Japanese; code-chosen audio tags |
| Ears | ElevenLabs Scribe (`scribe_v3`) on one recorded utterance per turn | Better Japanese than browser recognition; the key stays server-side |
| Brain | Meta `muse-spark-1.1` (strict JSON schema); Microsoft Foundry, Gemini or a rule-based mock as alternatives behind the same interface. It also reads homework photos (transcribes only) | Any model works because code makes the decisions |
| Door watcher | `web/door.js`: movement in a 64×48 grey copy of the camera frame, on the tablet | Speaks first without face recognition; nothing leaves the device |
| Guard (key 2) | **Llama-Garvit-1.0**, our LoRA on Llama Guard 3 1B, served on Modal (L4, scales to zero) | Our own child-safety model checks every ordinary reply before the child hears it |

## 2. Repository layout

```
okaeri/
  config.py      settings from env (okaeri/.env, then ~/ideas/.env)          layer 0
  auth.py        family passcode → per-role cookie; which paths need which    layer 0
  safety.py      red flags, severity, reply safety                          layer 0
  director.py    emotion, intensity, audio tag, motion, lean-in             layer 0
  memory.py      facts, threads (state machine), events, relay (SQLite)     layer 0
  alerts.py      parent alerts from flags only                              layer 0
  homework.py    works out and marks sums, writes the hint, catches leaks   layer 0
  moves.py       exercise time: counting timeline, effort score, the cheer   layer 0
  song.py        today's song: picks the facts, checks the lyrics (key 1)    layer 0
  usage.py       usage ledger (counts only)                                 layer 0
  prompts.py     every prompt                                               layer 1
  brain.py       Meta / Foundry / Gemini / mock behind one interface               layer 1
  voice.py       ElevenLabs TTS → WAV                                       layer 1
  ears.py        ElevenLabs Scribe STT                                      layer 1
  music.py       Eleven Music (composition plan → WAV), credits measured    layer 1
  perxona.py     Perxona Connect API (motions)                              layer 1
  guards.py      rate limits and daily caps                                 layer 1
  guard_policy.py  the guard's published prompt and C1-C10 categories      layer 0
  guard.py       client for our guard on Modal                              layer 1
  seed.py        the demo family                                            layer 1
  companion.py   one turn: the model proposes, code decides                 layer 2
  app.py         HTTP + WebSocket wiring, guards on every paid route        layer 3
modal_apps/      child_guard.py: Llama Guard 3 1B + Llama-Garvit LoRA on an L4
web/             tablet (index.html, app.js, ears.js, door.js, genkan.svg), parent phone (parent.html, parent.js), style.css
tests/           unit, property-based, layer and API tests (no network)
scripts/         e2e_browser.py (real browser, real keys), pick_voice.py (measured voice choice), make_worksheet.py (the synthetic demo sheet), make_moves.py (the exercise steps as VRMA clips)
web/motions/     the VRMA clips and moves.json (timings); web/avatars/coach.vrm (the coach, a VRoid sample model)
docs/            this file
```

## 3. Layers and import direction

Imports only point down: 0 (core) ← 1 (adapters, content) ← 2 (companion) ← 3 (app). Layer 0 and `companion.py` never import a network or web library (`httpx`, `fastapi`, `google`, …). **Enforced by `tests/test_layers.py`.**

## 4. How the main flows work

**Arrival** (`POST /api/arrive`, `trigger` = `button` or `door`):
0. With `door`, the tablet's door watcher saw movement (it stops and turns the camera off). Code ignores a door arrival within 30 minutes of the last arrival (S16).
1. Log the arrival and notify the parent phone ("Home 15:42").
2. Gather pending relay messages and open threads.
3. The brain writes a greeting that passes on Mom's note and asks about one open thread.
4. Code applies the thread updates, marks the relay delivered, and picks emotion and motion.

**A turn** (`POST /api/turn`, `companion.turn`):
1. Daily cap (S7).
2. Red flags on the child's words (S1).
3. Urgent → template, no model (S2); otherwise the brain proposes `{reply, emotion, memory_writes, thread_updates, ask_about}`.
4. Reply safety (S4); a watch flag adds 「ママにもつたえておくね」.
5. Director (S8, S12).
6. Memory: allow-listed kinds, legal transitions only (A2).
7. Alert from flags only (S3).

**Homework** (`POST /api/homework`, a JPEG, PNG or WebP of at most 4 MB):
1. A daily limit (10 checks).
2. The brain transcribes the sheet: each problem as ASCII and what the child wrote. It does not solve anything.
3. `homework.grade` works out every answer (a small parser for + − × ÷ and brackets, exact fractions; あまり for division) and marks each problem right, wrong, blank or unsure. Unreadable is never marked wrong.
4. The brain writes one sentence of praise from the counts. It never sees an answer. A sentence that is unsafe, too long or states an answer is replaced (S15).
5. `homework.hint_for` adds a code-written hint for one problem: how to work it out, never the answer.
6. Log the counts, notify the parent ("6 of 9 right, to practise: 23 − 9, 9 × 6"), and add it to the pickup summary. The photo is not kept (P6).

**Voice** (`POST /api/tts`): only text the server just produced can be voiced (A7). The audio is a WAV with code-chosen audio tags. If the voice budget is out, the route returns 204 and the avatar falls back to Perxona's own voice.

**Listening** (`web/ears.js` → `POST /api/stt`): the tablet records one utterance and stops about 1.1 s after the child stops talking (loudness against the room's noise floor). The server sends the clip to Scribe. Audio is not stored (P3).

**Pickup** (`POST /api/parent/arrive`): code assembles the day's facts (arrival time, alerts as plain labels, threads sorted out today, ask-about). The model writes 2–3 sentences. A recap that mentions a time not in the facts is replaced by the code-written one (S10).

**うんどう** (`POST /api/exercise`, S18): code picks today's routine (they alternate, three a day). A second presenter in Direct mode (three.js engine) loads our VRM and plays the routine clip as its talking motion while the counting voice plays; the voice is built in code with every word on its beat (`moves.timeline`, `moves.mix`) and kept on disk. The tablet measures movement on the device and sends one share per step to `POST /api/exercise/done`; code scores it (a quarter of a step moving counts), logs counts, adds a fact for today's song, tells the parent, and the chick cheers. The chick can't play custom moves itself: Perxona's catalogue motions are its engine's own asset bundles.

**Today's song** (`POST /api/song`, asked for while the recap is spoken, S17):
1. Code picks at most two happy facts from today (`song.pick_facts`): wins, events, likes and friends first, then a story sorted out today, then homework tried. If nothing is left, there is no song and no model call.
2. The model writes four short lines and an English gloss (`brain.lyrics`).
3. Key 1 (`song.check_lyrics`): no red-flag word, no secrecy promise, no Latin letters, no number or name the facts don't have, every line short enough to sing. Key 2: the guard reads the gloss. If either key objects, or the model fails, code writes the lines from the same facts.
4. Eleven Music v2.5 sings exactly those lines from a composition plan (two 12-second chunks). Without a paid plan (402) the v4 voice sings them with `[sings]`; without ElevenLabs the avatar says them. One song per child per day; after that it is replayed. The parent phone gets the words, the English and the recording.

## 5. Architecture rules

| ID | Rule |
|---|---|
| **A1** | One adapter per outside service (`brain`, `voice`, `ears`, `perxona`). Nothing else calls a vendor API |
| **A2** | **The model proposes, code decides.** Safety, severity, emotion, memory writes, thread states, alerts and recap facts are decided in code. The model's output is validated against allow-lists and a strict schema |
| **A3** | The core (layer 0) and `companion.py` are pure: no network, no web framework (`tests/test_layers.py`) |
| **A4** | Configuration is read only in `config.py` |
| **A5** | Prompts live only in `prompts.py` |
| **A6** | Every paid call is written to the usage ledger (`data/usage.jsonl`): counts only, never text or audio |
| **A7** | Every paid route has a per-minute rate limit and a daily cap (`guards.py`). `/api/tts` only voices replies the server just produced |
| **A8** | Every integration is optional and degrades gracefully: mock brain, Perxona voice or browser voice, browser speech recognition, drawn face |
| **A9** | Keys never reach the browser, except Perxona's publishable key (restrict its domains before deploying) |
| **A10** | Every `/api` route and the parent feed need the family passcode's cookie (HttpOnly, SameSite=Strict, 30 days): tablet access, or parent access for the memory book, notes to the child, the live feed and the usage report. Five login tries a minute. With no passcode set, only requests from this computer are answered, and a forwarded request never counts as local (`tests/test_auth.py`) |

## 6. Safety and product rules

| ID | Rule |
|---|---|
| **S1** | Red flags are detected in code (Japanese and English; NFKC; katakana folded to hiragana). Severity only goes up within a session |
| **S2** | An urgent flag (stranger, fire or smoke, bleeding, self-harm) gets a fixed template and no model call |
| **S3** | **Alerts are built from flags alone:** category, severity, time and a fixed message. `build_alert` never receives the child's words |
| **S4** | Okaeri never promises to keep a secret from the parent, never asks the child to keep one (「ママにはないしょにしようね」), never asks for addresses, passwords or photos, and never asks permission to tell the parent: it says it will. Forbidden phrases are matched with spaces removed, so spacing cannot hide one |
| **S5** | No impersonation. The avatar never speaks in a parent's voice; voice notes play as the parent's own recording. No voice cloning |
| **S6** | Okaeri says it is an AI |
| **S7** | A code-enforced daily turn cap, then "go play outside" |
| **S8** | Soft signals (a frown, a tired voice) may only soften tone or prompt a gentle question. They never trigger an alert |
| **S9** | Memory is parent-visible and parent-editable; nothing in it is a transcript |
| **S10** | The model never invents facts: the prompt forbids it, and the recap's times are checked against the logged facts |
| **S11** | No biometrics: no face recognition; camera frames stay on the tablet |
| **S12** | A concern always gets a caring face and voice, never a giggle (`director.decide`) |
| **S13** | Only synthetic data in the repo (the demo family) |
| **S14** | Key 2: our fine-tuned guard reads every ordinary reply in Japanese and its English gloss, in one request, and holds back the reply if either is unsafe. It reads English far better (it has never seen unsafe Japanese, per its model card; `eval_guard.py --compare`: 8/10 on the gloss, 3/10 on the Japanese), but the gloss is written by the model being checked, so a clean gloss must never hide an unsafe reply. It is skipped on red-flag turns (code governs those), never alerts a parent, and a guard that cannot answer never blocks |
| **S15** | Homework is marked by code. The model transcribes the sheet and cheers; code works out each answer, marks it and writes the hint. No reply gives an answer away: the model never sees one, and `hint_leaks` checks its sentence (digits, かな and kanji numbers). Tested exhaustively for every two-digit problem |
| **S18** | Exercise time: no image, landmark or video leaves the tablet, only one movement share per step. The camera is on only during the routine. The child can't fail: the cheer never says wrong, and effort is enough. Three sessions a day. The parent gets counts |
| **S17** | Today's song never contains anything tied to a flag: facts from a turn that raised one (`flagged_facts`), facts with a red-flag word, and, on a day with an alert, every story. The lyrics pass both keys before any music call. One new song per child per day |
| **S16** | The door watcher only notices movement, on the tablet. It cannot tell who came in, stores and sends nothing, and turns the camera off once someone comes in. A door arrival within 30 minutes of the last one is ignored. **Because it can't tell who came in, its greeting is a plain 「おかえり！「ただいま」って いってくれる？」**: no name, no relay message, no open story, no model call, and the parent hears only "someone came in". The personal greeting and the "home" notice wait for the child's ただいま (spoken or the button). Until then every turn gets a fixed line without the model, but a red flag still alerts (`tests/test_practice.py`, including a property test that nothing personal is ever said before ただいま) |
| **S19** | るすばん れんしゅう (home-alone practice, `practice.py`): the intercom, a stranger's phone call, locking the door. Every line is written in code and code marks every pick; the model is never asked. The child starts it, the chick says it's practice before the tablet's own chime, and the child can't fail (a wrong pick gets a reason and another try). The parent gets the outcome and the first pick ("First pick: open the door, worth going over tonight"), never words. Three a day. A real red flag during practice still alerts. Smoke and earthquakes are left out: "smoke" is a real urgent flag, and wrong fire advice is worse than none. The rules follow the police's (警視庁) and ALSOK's advice for children home alone |

## 7. Privacy

| ID | What | Where it goes |
|---|---|---|
| **P1** | The day's conversation | RAM only, for the last 12 exchanges. Never written to disk, never shown to the parent |
| **P2** | Memory (facts, threads), events (arrival, alert category, pickup) | SQLite on the device. Editable and deletable by the parent |
| **P3** | The child's speech | Sent to ElevenLabs Scribe for transcription; not stored by Okaeri |
| **P4** | Replies | Sent to ElevenLabs for speech and to the LLM provider as context. The LLM sees facts and the last few exchanges, never the parent's data |
| **P5** | The parent's voice notes | Stored on the device until delivered; playable only on the tablet |
| **P6** | A homework photo | Sent to the LLM provider to be read, then dropped: never written to disk. The parent sees counts and the problems to practise |
| **P7** | Door-watcher frames | Never leave the tablet's memory; a 64×48 grey copy, replaced five times a second |
| **P8** | The weather at home (`weather.py`) | The server asks Open-Meteo for the home's city-level location every 20 minutes; nothing about the child is sent. The model may mention it; code uses it so the daily-limit goodbye never sends a child out into rain, a storm or heatstroke weather |

## 8. Testing

**Property tests** cover the promises:
- flags never disappear when more is said;
- escalation is monotonic;
- concern → caring face;
- only the 13 allowed emotions reach the avatar;
- thread states stay legal;
- alerts are independent of what was said;
- homework marks match arithmetic, unreadable answers are never marked wrong, and no code hint states an answer.

**API tests** (no network):
- the full afternoon over HTTP and WebSocket;
- rate limits, caps and health;
- voice-note delivery.

**Adapter tests** use fake transports: the Foundry and Meta strict schemas, and the Scribe model fallback with metering.

**Layer test:** `tests/test_layers.py`.

**End to end, real keys:** `scripts/e2e_browser.py` checks that the avatar reaches Ready, the brain greets, the avatar talks and finishes, and the parent phone gets the alert.

## 9. Failure modes

| Failure | What happens |
|---|---|
| The brain times out or errors | A fixed fallback line. The turn is still checked and alerts still fire |
| ElevenLabs is down or the voice budget is out | `/api/tts` returns 204 or 502, and the avatar speaks with Perxona's built-in voice |
| Scribe fails | The tablet switches to the browser's speech recognition |
| The camera is blocked or missing | The door watcher says so; ただいま still greets. Homework takes a chosen photo instead |
| The worksheet can't be read | "I couldn't read it; try again somewhere brighter." Other homework (kanji, reading): "I can only check sums for now" |
| Perxona fails to load | The drawn face and the browser's voice |
| A Perxona voice ID is retired (410) | Presenter init fails, so set `PERXONA_VOICE_ID` to a current voice or `none` |
| Credits run out | Daily caps refuse paid calls before the vendor does. `/api/health?deep=1` shows the remaining vendor credit |

## 10. Definition of done for any change

1. `pytest` passes (unit, property, layer, API).
2. A new outside call goes through an adapter, is metered (A6) and guarded (A7).
3. A new decision with safety or privacy impact is made in code, with a property test where one fits.
4. `scripts/e2e_browser.py` passes against a server with real keys before a demo.
