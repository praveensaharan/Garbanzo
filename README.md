# おかえり Okaeri

**A companion at the front door for the after-school hours.** When the child comes home, Okaeri:
- notices someone come in and speaks first (movement only, on the tablet: no face recognition), with a plain おかえり: nothing personal until the child answers ただいま, because movement can't tell a child from a stranger;
- greets them by name, picking up yesterday's unfinished story;
- checks sums homework from a photo: the model reads the sheet, code works out every answer and gives a hint, never the answer;
- practises 留守番 (home alone): the intercom rings, a stranger phones, lock the door. Scripted and marked by code; the parent sees the first pick, so they know what to go over;
- passes on Mom's message;
- tells a parent when something is wrong: an alert, never a transcript;
- when the parent gets home, says what to ask about.

Built for the AI Tinkerers Tokyo × Perxona × ElevenLabs hackathon (Sat 2026-11-28).

**The house rule: the model proposes, code decides, a parent stays in charge.** Architecture, rules and privacy: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

```
child speaks ──► Scribe (STT) ──► red flags (code) ──► brain proposes ──► reply safety + director (code)
                                       │                                           │
                                       ▼                                           ▼
                           parent alert (flags only)              ElevenLabs voice ──► Perxona avatar
```

## What's inside

| Part | Today | Fallback |
|---|---|---|
| **Face** | Perxona Connect Kit, the chick mascot, 57 motions (50 talking, 4 idle, 3 listening), 13 code-chosen emotions, on a transparent scene over a hand-drawn 玄関 (`web/genkan.svg`). Gestures follow the words (Perxona's Motion Director reads the line being spoken). **Face moments** code adds: on a concern the camera moves in and the face softens *before* it answers; it looks down at the worksheet while reading it and up while thinking; it sings with its whole body | A drawn face |
| **うんどう (exercise time)**, off unless `?exercise=1` (one face on the tablet: the chick) | A coach shows three moves (のびのび, よこまげ, おかえりダンス, or ひざまげ, あしぶみ, ダンス) and the child copies them. The coach is our own VRM avatar in Perxona's **Direct mode** (three.js engine), performing VRMA clips written by `scripts/make_moves.py`. Code times the counting voice to the beat. The tablet's camera only measures how much moved, on the device, and sends one number per step; code decides, the child can't fail, and the parent gets counts. The dance becomes a fact for today's song (`okaeri/moves.py`) | Without Perxona: the step card and the counting voice |
| **Voice** | ElevenLabs `eleven_v4`, voice "Jessica" (chosen by measurement, see `scripts/pick_voice.py`). Audio tags are chosen by code | Perxona's built-in voice, then the browser's |
| **Ears** | ElevenLabs Scribe v3: one utterance per turn, ends on silence, about 1.3 s to transcribe | The browser's speech recognition, or type |
| **Brain** | Microsoft Foundry GPT (`gpt5mini`), strict JSON schema, about 2 s per turn | Gemini, or the rule-based mock (no keys needed) |
| **Our own model** | **Llama-Garvit-1.0** (our LoRA on Llama Guard 3 1B) on Modal checks every ordinary reply in Japanese and its English gloss, in one request, about 0.25 s warm. `scripts/eval_guard.py --compare` (17 Japanese replies, 2026-11-27): the Japanese alone caught 3/10 unsafe with 0/7 false alarms, the English gloss 8/10 with 3/7. It reads both because the gloss is written by the model being checked. It only softens replies and never alerts | Code rules alone (they never switch off) |
| **Speaks first** | `web/door.js`: a 64×48 grey copy of the camera frame, compared in memory five times a second; the camera turns off once someone comes in. Code ignores a second door arrival within 30 minutes. The door greeting is a plain おかえり: the name, Mom's note and yesterday's story wait for the child's ただいま (rule S16) | The ただいま button |
| **るすばん れんしゅう** | The intercom (ピンポーン), a stranger's phone call, the lock. The chick plays the scene beside a drawn intercom, the child taps what to do, code marks it (`okaeri/practice.py`, rule S19). Why these: parents' top worries are the key, locking up and a stranger learning the child is alone (41.3%, Nature survey, June 2026). Every line is voiced at startup, so it plays without waiting | — |
| **Context** | The weather at home (Open-Meteo, city level, every 20 min) and the day of the week go into the model's context: 「あめ、ぬれなかった？」, 「もくようびは ピアノの日だね」. Code uses the weather too: no "go and play outside" in the rain | Left out when there's no reading |
| **Homework check** | Foundry GPT reads the worksheet photo (about 4 s); `okaeri/homework.py` works out every answer with exact fractions, marks each problem, and writes the hint. The model only cheers and never sees an answer. The photo is not stored | "I couldn't read it, try a brighter photo" |
| **Today's song** | At pickup, while the recap is spoken: code picks today's happy facts (never anything tied to an alert), the model writes four lines, both safety keys check them, then **Eleven Music `music_v2_5`** sings exactly those lines from a composition plan (`okaeri/song.py`, `okaeri/music.py`). The tablet shows the words with English under each line; the parent phone keeps the recording. One song a day; credits per song are measured and written to the ledger | The v4 voice sings the lines (`[sings]`) on a free key, then the avatar says them |
| **Parent phone** | Live alerts (category and time only), an arrival notice, homework counts and what to practise, a pickup summary, voice notes, an editable memory book | — |
| **Guards** | Per-minute rate limits, daily caps on model calls, voice characters and listening seconds, a usage ledger, `/api/health` | — |
| **Access** | A family passcode (`OKAERI_PASSCODE`), typed once per device for a 30-day HttpOnly cookie. The tablet gets tablet access (talk, homework, recap, song) and can't open the memory book; the phone gets parent access (memory book, notes to the child, the live alert feed). With no passcode set, the server answers only the computer it runs on (`okaeri/auth.py`) | — |

## Run it

```bash
cd ~/hackathons/okaeri
./run.sh                       # creates .venv on first run; serves http://localhost:8200
```

- **Home page** (what it is, for parents and judges): http://localhost:8200/
- **Tablet:** http://localhost:8200/tablet
- **Parent phone:** http://localhost:8200/parent

**うんどう** starts exercise time: the coach takes the stage for about 18 seconds, then the chick cheers. Tablet tuning for the day: `?close=-3` (how far the lean-in moves), `?frame=fullbody` (the resting shot), `?coachzoom=0` (the coach's framing). After changing a move, rerun `.venv/bin/python scripts/make_moves.py`.

**Today's song** plays after **Parent arrives**. `?song=audio` on the tablet plays it through an `<audio>` element with joyful motions instead of the avatar's lip-sync, in case lip-sync on singing looks wrong.

Use Chrome. Press **Start**. The Perxona chick is always the face: it loads with retries (about 6 s), and nothing falls back to a drawn face or the browser's voice. **Try it** runs the demo one tap per beat, with no camera, microphone or worksheet: someone comes in, ただいま, the frog drawing, homework (the sample sheet), intercom practice, 「おされた」, parent arrives and today's song. **Start the afternoon again** wipes the day, so each judge gets a fresh afternoon. Or by hand: wait for "Avatar ready", then **Watch the door** and walk into the camera's view (or press **ただいま**). Talk with **Talk** or type as the child. **しゅくだい** opens the homework check: hold a sums worksheet up to the camera and press とる, or use the sample sheet (`web/img/sample-worksheet.jpg`, drawn by `scripts/make_worksheet.py`).

The camera needs a secure page: `localhost`, or https once deployed. `?door=0.04` makes the door watcher more sensitive (the default share of moving pixels is 0.07).

**Using a phone or another device:** set a family passcode first, e.g. `OKAERI_PASSCODE='pick-8-or-more-characters' ./run.sh`. Each device asks for it once. Without one, the server refuses every device except this computer, and a tunnel to this computer counts as another device. **For a public demo** also set `OKAERI_DEMO_OPEN=1`: the judge view `/demo` (the tablet and Mom's phone side by side) opens with no typing, and every login card shows the passcode, filled in. Never set it for a real family.

**Keys:** read from `okaeri/.env` (non-secret IDs: avatar, scene, voice), then `~/ideas/.env` (the sponsor keys). See [.env.example](.env.example) for every setting. With no keys at all, everything still runs on the mock brain, the drawn face and the browser's voice.

**Rehearsing at night?** `OKAERI_DEMO_TIME=15:40 ./run.sh` makes the clock read 15:40 today (demo only).

**Home page screenshots** are real captures of the running product: `scripts/capture_home.py` puts the demo in each state (arrival, a worrying moment, pickup, memory book) and writes `web/img/*.webp`.

**Health:** `curl localhost:8200/api/health?deep=1` shows the active integrations (music included), today's usage against the caps, live Perxona credit and ElevenLabs quota, and `credits_since_start`: the ElevenLabs credits this server has used since it started.

## Test it

```bash
.venv/bin/python -m pytest -q             # 193 tests, no network: unit, property-based, layers, API
.venv/bin/python scripts/e2e_browser.py   # real browser + real keys, against a running server
```

The end-to-end script checks five things, with Chrome's fake camera:
1. The avatar reaches Ready.
2. The door watcher sees movement and the brain greets first.
3. The ElevenLabs voice plays on the avatar (Talking → finished).
4. A red-flag turn alerts the parent phone.
5. The homework check marks the sample sheet (6 right, 2 to fix, 1 blank) and the parent phone gets the counts.

Run it against a fresh database: a door arrival within 30 minutes of the last one is skipped, by design. It expects no `OKAERI_PASSCODE` (it drives the pages from this computer).

It saves a screenshot to `data/e2e/`.

## Our child-safety model on Modal

```bash
.venv/bin/modal deploy modal_apps/child_guard.py   # needs Modal secrets huggingface-secret and okaeri-guard
.venv/bin/python scripts/eval_guard.py --gloss       # 24 labelled lines, live
OKAERI_GUARD_KEEPWARM=1 ./run.sh                     # demo day: keeps the L4 warm (cold start is 3 to 4 minutes)
.venv/bin/modal app stop okaeri-child-guard          # take it down completely
.venv/bin/modal billing summary                      # what it has cost this month
```

**What it costs:** the GPU (an L4, $0.80 an hour) runs only while requests come in, and stops after 5 idle minutes. A deployed app with no container costs nothing. Without `OKAERI_GUARD_KEEPWARM=1`, the server never wakes it on start: the first reply starts it (about $0.12 for the 3 to 4 minute start plus 5 idle minutes), and replies pass on the code rules alone until it is up. With it, each hour of the server running costs about $0.80.

```bash
# set OKAERI_GUARD_URL= (empty) to run without the guard at all, e.g. while developing
```

## Deploy

`Dockerfile` and `cloudbuild.yaml` build the image, run the tests inside it, and deploy to Cloud Run (asia-northeast1).
- Set the keys on the Cloud Run service, and **set `OKAERI_PASSCODE`**: without it the deployed server refuses everyone.
- Restrict the Perxona publishable key to your domain.
- Data (SQLite, voice notes, ledger) is ephemeral on Cloud Run, which suits a demo.

## Demo (3 minutes)

| Time | Beat |
|---|---|
| 0:00 | "3:40 p.m. Hana, 8, comes home to an empty flat." Walk into the camera's view → the chick speaks first: 「おかえり、ハナちゃん！ ママから伝言、プリン食べていいって。けんたくんとのけんか、どうなった？」 |
| 0:40 | 「やすみじかんに おされた」 → the face turns caring: 「ママにすぐつたえるね」. **The parent phone buzzes: an alert, no transcript.** |
| 1:30 | 「カエルの絵をかいたの」 → joy. It's remembered for tonight |
| 1:45 | **しゅくだい** → hold up the worksheet → 「9もん中 6もん せいかい！ (2) の 23 ひく 9 を、もういちど みてみよう。23から 10を ひいて、1を たしてみよう。」 The phone: "6 of 9 right, to practise: 23 − 9, 9 × 6" |
| 2:15 | **Parent arrives:** *"At 15:47 Hana mentioned being pushed. The disagreement with Kenta was sorted out. Ask Hana about the frog drawing."* |
| 2:30 | The memory book and the rules: alerts not transcripts, no face recognition, never speaks in Mom's voice, a daily time limit |

**Credits:**
- The voice handling follows the organiser's MIT-licensed Maker demo (fixed seed, stability 0.75, peak normalising, WAV wrapping, warm-up).
- The presenter loading follows the Apache-2.0 Perxona Connect Kit sample.
- Icons: Lucide (ISC).
- The exercise coach is the VRoid Studio sample model 千駄ヶ谷 篠 by VRoid Project (pixiv), whose licence allows use, modification and redistribution ([web/avatars/LICENSE.md](web/avatars/LICENSE.md)). The moves are our own (`scripts/make_moves.py`).
