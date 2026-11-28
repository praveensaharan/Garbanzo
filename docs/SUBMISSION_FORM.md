# Hackathon Submission Form

Fields marked **\*** are required.

## Contact

**Email \***
Record `pra40109@gmail.com` as the email to be included with my response

## Project

**Project Name \***


**On-stage Vercel live demo link \***
We will use this for your onstage demo (e.g. `https://your-project.vercel.app`)


**What did you build? (1–2 sentences) \***


**Who is it for? (1–2 sentences) \***


**What problem does it solve? (1–2 sentences) \***


**What makes it different? (1–2 sentences) \***


## Team

**Team Member #1 Full Name \***


**Team Member #1 Email \***
Perxona Connect Kit signup email (the email you used to sign up for Perxona Connect Kit)


**Team Member #2 Full Name**


**Team Member #2 Email**
Perxona Connect Kit signup email (the email you used to sign up for Perxona Connect Kit)


**Team Member #3 Full Name**


**Team Member #3 Email**
Perxona Connect Kit signup email (the email you used to sign up for Perxona Connect Kit)


## Extras

**GitHub Repo (optional)**


**Did your team use ElevenLabs voice? \***
- [ ] Yes
- [ ] No

**Showcase consent \***
- [ ] We agree to our project being featured on the Perxona official website showcase, and shared across Discord and social channels.

---

# What the judges look at today

**Event:** AI Tinkerers Tokyo × Perxona × +81 Builders, sponsored by ElevenLabs · Sat 28 Nov 2026
**Theme:** Build Your Own AI Companion
**Judges:** Kurt Liu (CEO, XRSPACE / Perxona) · Alvin Chang (Engineering Lead, XRSPACE / Perxona) · Drew Robbins (Chapter Lead, AI Tinkerers Tokyo)

## Today's focus

1. **The build:** does it actually run? A working core flow beats ten unfinished features. "Working product > perfect product."
2. **Is it really needed?** A clear user, a real problem, and a solution that fits that user.
3. **Can it scale?** What measurable value it creates (personal, user or commercial), and whether it works beyond one demo family.

## Official criteria

Scoring weights: TBC.

**1. Companion Experience.** Does the avatar make it feel like a real companion?
- Why is this better with an avatar?
- Does the project use the avatar's capabilities creatively?
- Does the avatar respond appropriately to the situation?
- The key test: **swap the avatar for a text chat box. How much value is lost?**

**2. Product Value & Use Case**
- Is the target user clear? (Building it for yourself counts.)
- Is the problem meaningful, and does the solution actually fit that user?
- What measurable value does it create: personal, user or commercial?

**3. Demo & Storytelling**
- Do the judges grasp the problem and the solution quickly?
- Does the live demo show the moment the avatar makes the difference?
- Problem → Experience → Impact: focused, convincing, memorable?

## How Okaeri answers each one

| Question | Okaeri's answer (from the README and pitch notes) |
|---|---|
| **Does it run?** | Full flow works end to end: door arrival → greeting → red-flag alert → homework check → pickup recap → today's song. 169 tests, plus a real-browser e2e script with real keys. Every part has a fallback, and it runs with no keys on the mock brain |
| **Why an avatar, not a chat box?** | An 8-year-old coming home to an empty flat needs someone to say おかえり first, not a box to type into. The face does what text can't: it **speaks first** at the door, the camera moves in and the face softens *before* it answers a worry, it looks down at the worksheet while reading and up while thinking, and it sings with its whole body. The exercise coach is a VRM avatar the child copies |
| **Who is it for?** | Two users in the same hour: the *kagikko* (key child) who lets themselves in after school, and the working parent who wants to know two things: did they get home, and is anything wrong |
| **Is it really needed?** | Today's tools are a text message (no welcome) or a camera the parent watches from work (surveillance). Okaeri gives the child a welcome and someone to listen, and gives the parent **alerts, never transcripts** |
| **Measurable value** | Parent gets: an arrival notice, alerts by category and time, homework counts and what to practise, and a pickup summary with what to ask about. The child gets: a hint on homework, never the answer |
| **Can it scale?** | Runs in Chrome on a tablet or old phone the family already owns, camera optional (the ただいま button works without one). Cost per family is capped and measured: daily caps on model calls, voice characters and listening seconds, plus a usage ledger. The safety model on Modal scales to zero when idle. Server deploys as one container (Cloud Run) |
| **Safety / trust** | The model proposes, code decides, a parent stays in charge. No face recognition (movement only), never speaks in Mom's voice, a daily time limit, and our own child-safety model (Llama-Garvit-1.0) as a second check |

**Likely tough questions, have an answer ready:**
- "Doesn't this need hardware?" → No new hardware: the family's old tablet or phone, camera optional.
- "Isn't a camera at the door a privacy problem?" → Movement only, on the device, 64×48 grey frames compared in memory; the camera turns off once someone comes in. No face recognition, no recording.
- "What does it cost per family per month?" → _fill in from the usage ledger before the demo_
- "Why not just text the parent?" → The child gets a welcome and a listener, not just a check-in; the parent gets the alert *and* what to ask about tonight.

## Submission rules

**Deadline: 15:30 JST.** Submit even if it isn't finished.

What to submit:
- Team name and names of all members
- Email addresses for all members
- Project name and description
- **Public Vercel deployment URL** (used for judging and the live demo)
- GitHub repository URL
- How you used the Perxona Connect Kit and, if applicable, ElevenLabs

## Demo format (finalists, 16:00–16:40)

**3 min demo + 2 min Q&A**, run from the deployed app.

1. **Problem:** what you're solving, and for whom
2. **Solution:** what you built
3. **Live demo:** the companion actually working
4. **Why an avatar?** The moment that beats a text interface
5. **Impact:** the value it creates

Keep a backup recording or screenshots in case the live demo breaks.

## Awards

- **Overall Winner** (judges, from the finalists): 4,000 Perxona credits + 3 months of ElevenLabs Pro per team member
- **Best Project Built with ElevenLabs** (judges, from **all** eligible submissions, not just finalists): 3 months of ElevenLabs Scale per team member
- **Community Choice** (everyone votes, from the finalists): ¥10,000 / ¥5,000 / ¥3,000 Amazon gift cards per member

---

# APIs, credits and hosting (tested live, 28 Nov 2026, 11:15–11:30 JST)

Each test ran against the real APIs on a throwaway database, so the demo family's memory wasn't touched.

## Status

| Service | What we use it for | Result | Speed |
|---|---|---|---|
| **Perxona** Connect Kit | The avatar (chick mascot), motions, scene | ✅ Key works, motion list loads (`/api/motions`) | n/a |
| **ElevenLabs** voice `eleven_v4` | The companion's voice | ✅ 200 OK, real WAV | ~1.7 s per reply |
| **ElevenLabs** Scribe v3 | Listening to the child | ✅ Heard our own voice clip back correctly | ~0.8 s |
| **ElevenLabs** Eleven Music | Today's song at pickup | ⚪ Not tested, to save credits. The Creator plan includes it | n/a |
| **Microsoft Foundry** `gpt5mini` (default brain) | Greeting, talking, recap, reading the worksheet | ✅ Greeting, normal turn, red-flag alert (`hurt_by_someone`), homework 6 of 9 right | ~2.5 s per model call |
| **Meta API** `muse-spark-1.3` (backup brain) | Same jobs as Foundry | ✅ Greeting, turn, red-flag alert, homework 6 of 9 right | ~3.5–7 s per call (slower than Foundry) |
| **Llama-Garvit-1.0** on Modal (our safety model) | Second check on ordinary replies | ✅ **Fixed at 11:33.** At 11:18 Modal had no L4 free, so each reply waited the 8 s timeout. Redeployed with GPU fallbacks (L4 → A10G → T4). After the fix it passed safe lines and flagged the unsafe test line (category C1) | Cold start 47 s, then **0.24 s** per check |

## Credits

**Perxona: unlimited during the event.** The API still shows `15 of 20` credits left (`/api/health?deep=1`), but the organisers said credits are unlimited today, even if the API doesn't show it. Nothing in the code blocks on a low Perxona balance. The 300 credits arrive by 3 Dec.

**ElevenLabs: coupon redeemed, Creator plan active.**
- The API reports `tier: creator`, limit **129,007 characters**, 22 used by our tests.
- Our own usage tracking works. Every voice and listening call is written to the usage ledger (`data/usage.jsonl`), and `/api/health?deep=1` shows the account's live count plus `credits_since_start`.
- The ledger counts a little *more* than ElevenLabs bills (43 characters logged vs 22 billed), so it errs on the safe side.
- ✅ The daily voice cap is raised from the free-tier 3000 to **`OKAERI_CAP_TTS_CHARS=20000`** in `.env`, so rehearsals can't use up the demo's voice.

## Meta API (backup brain, added today)

- Code: `MetaBrain` in `okaeri/brain.py` sends the same prompts and the same strict JSON schemas as Foundry. Only the request format differs (Meta's Responses format). All 169 tests pass.
- Switch with **`OKAERI_LLM=meta`**. Foundry stays the default because it's about twice as fast.
- Key: `META_API_KEY`, now in the project's `.env`. Model: `META_MODEL=muse-spark-1.3`.
- It refuses any `*-contributor` model: Meta trains on what is sent to those, and this is a child's words.

## Hosting plan

| Option | Fits Okaeri? | Status |
|---|---|---|
| **Google Cloud Run** (main) | ✅ Built for it: `Dockerfile` + `cloudbuild.yaml` run the tests and deploy to `asia-northeast1` | gcloud is signed in with a project set. Cloud Run, Cloud Build and Artifact Registry APIs are enabled. Nothing deployed yet |
| **Cloudflare Tunnel** (fastest backup) | ✅ Keeps the server on this machine and gives it a public https link | Needs the `cloudflared` binary (not installed yet) |
| **Cloudflare Workers / Pages** | ❌ Size isn't the problem (the app is ~18 MB). Okaeri is a Python server with SQLite, file storage and a WebSocket, and Workers/Pages don't run that as is | Would need Cloudflare Containers (Docker + wrangler + a paid Workers plan), or a rewrite |

Whichever host: set **`OKAERI_PASSCODE`**, or the deployed server refuses every device (a tunnel counts as another device too).

## Before you hit submit

- [x] **Demo link:** organisers confirmed a non-Vercel link (Cloud Run or a Cloudflare Tunnel) is accepted
- [x] **Safety model:** redeployed on Modal with GPU fallbacks (L4 → A10G → T4); `OKAERI_GUARD_KEEPWARM=1` keeps it warm while the server runs (about $0.80/hour; set it to 0 after the event)
- [x] **Voice cap:** `OKAERI_CAP_TTS_CHARS=20000`
- [x] **Keys:** every key Okaeri uses is in the project's `.env` (Foundry, Meta, ElevenLabs, Perxona, the safety model). `.env` is git-ignored and Docker-ignored, so set the keys on the Cloud Run service separately
- [ ] **Passcode:** pick an `OKAERI_PASSCODE` (8+ characters) and set it on the deployed server only, not in the local `.env`. Put it in the submission, or the judges hit a locked tablet
- [ ] **GitHub repo pushed:** the project has 0 commits so far. Keep `.env` and keys out of it
- [ ] Tested in an incognito window: avatar loads, microphone works, audio plays
- [ ] ElevenLabs used? **Yes** (voice `eleven_v4`, Scribe v3 for listening, Eleven Music for today's song) → tick Yes, so it counts for the ElevenLabs award
- [ ] Backup recording or screenshots ready
