# Hackathon Submission Form

Fields marked **\*** are required.

## Contact

**Email \***
Record `pra40109@gmail.com` as the email to be included with my response

## Project

**Project Name \***


**On-stage Vercel live demo link \***
We will use this for your onstage demo (e.g. `https://your-project.vercel.app`)

https://okaeri-894526891132.asia-northeast1.run.app (organisers OK'd a non-Vercel link) · passcode `12345678`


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

https://github.com/praveensaharan/Garbanzo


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
| **Meta API** `muse-spark-1.1` (**the brain**, since 12:08) | Greeting, talking, recap, reading the worksheet | ✅ Greeting, turn, red-flag alert, homework 6 of 9 right, worksheet read exactly like Foundry | ~2.7 s per turn, worksheet 2.9 s |
| **Microsoft Foundry** `gpt5mini` (backup brain) | Same jobs | ✅ Greeting, normal turn, red-flag alert (`hurt_by_someone`), homework 6 of 9 right | ~1.9 s per turn, worksheet 4.2 s |
| **Llama-Garvit-1.0** on Modal (our safety model) | Second check on ordinary replies | ✅ **Fixed at 11:33.** At 11:18 Modal had no L4 free, so each reply waited the 8 s timeout. Redeployed with GPU fallbacks (L4 → A10G → T4). After the fix it passed safe lines and flagged the unsafe test line (category C1) | Cold start 47 s, then **0.24 s** per check |

## Credits

**Perxona: unlimited during the event.** The API still shows `15 of 20` credits left (`/api/health?deep=1`), but the organisers said credits are unlimited today, even if the API doesn't show it. Nothing in the code blocks on a low Perxona balance. The 300 credits arrive by 3 Dec.

**ElevenLabs: coupon redeemed, Creator plan active.**
- The API reports `tier: creator`, limit **129,007 characters**, 22 used by our tests.
- Our own usage tracking works. Every voice and listening call is written to the usage ledger (`data/usage.jsonl`), and `/api/health?deep=1` shows the account's live count plus `credits_since_start`.
- The ledger counts a little *more* than ElevenLabs bills (43 characters logged vs 22 billed), so it errs on the safe side.
- ✅ The daily voice cap is raised from the free-tier 3000 to **`OKAERI_CAP_TTS_CHARS=20000`** in `.env`, so rehearsals can't use up the demo's voice.

## Meta API (the brain)

- Code: `MetaBrain` in `okaeri/brain.py` sends the same prompts and the same strict JSON schemas as Foundry. Only the request format differs (Meta's Responses format). All 169 tests pass.
- Set with **`OKAERI_LLM=meta`** and **`META_MODEL=muse-spark-1.1`**, both locally (`.env`) and on Cloud Run. `OKAERI_LLM=foundry` switches back.
- Key: `META_API_KEY`, in the project's `.env` and on the Cloud Run service.
- Why `muse-spark-1.1`: Meta has no model called "Spark fast", so we timed every chat model on real Okaeri turns (3 turns + the worksheet each, 28 Nov):

| Model | Turn (median) | Worksheet | Notes |
|---|---|---|---|
| `muse-ember-1.0` | 1.6 s | 1.8 s | Fastest overall, but not a Spark model; once used a kanji an 8-year-old doesn't know (飾り) |
| **`muse-spark-1.1`** | **2.7 s** | **2.9 s** | **Chosen:** fastest Spark, all hiragana, read the worksheet correctly |
| `muse-spark-1.2` | 4.0 s | 4.5 s | |
| `muse-spark-1.3` | 5.5 s | n/a | |
| `muse-wonder-1.0` | 6.6 s | n/a | |
| Foundry `gpt5mini` (reference) | 1.9 s | 4.2 s | |

  Every model that read the worksheet read all 9 problems the same (6 right, 2 to fix, 1 blank). To try Ember: `META_MODEL=muse-ember-1.0`.
- It refuses any `*-contributor` model: Meta trains on what is sent to those, and this is a child's words.

## Hosting plan

| Option | Fits Okaeri? | Status |
|---|---|---|
| **Google Cloud Run** (main) | ✅ Built for it: one `Dockerfile`, region `asia-northeast1` | ✅ **Live**, see "Deployed" below |
| **Cloudflare Tunnel** (fastest backup) | ✅ Keeps the server on this machine and gives it a public https link | Needs the `cloudflared` binary (not installed yet) |
| **Cloudflare Workers / Pages** | ❌ Size isn't the problem (the app is ~18 MB). Okaeri is a Python server with SQLite, file storage and a WebSocket, and Workers/Pages don't run that as is | Would need Cloudflare Containers (Docker + wrangler + a paid Workers plan), or a rewrite |

## Deployed (28 Nov 2026, 12:00 JST)

**https://okaeri-894526891132.asia-northeast1.run.app** · passcode **`12345678`**
- Home page `/`, tablet `/tablet`, parent phone `/parent`
- Cloud Run service `okaeri` (renamed from `garbanzo` at 12:10; the old service is deleted), project `project-c399f432-18ea-45d7-b98`, region `asia-northeast1`
- **Always one instance:** min 1, max 1, CPU always on. Max 1 matters: the parent phone's live alerts and the
  family's memory live in that one server, so a second instance would split the tablet from the phone
- 1 vCPU, 1 GiB, request timeout 60 min (keeps the parent phone's live connection open)
- Keys are set as environment variables on the service (copied from `.env`, plus `OKAERI_PASSCODE`)
- **Auto-deploy:** every push to `main` on GitHub builds and deploys (Cloud Build trigger
  `cloudrun-garbanzo-…`, now pointed at `okaeri`). A deploy only swaps the image; the keys and scaling settings stay
- The first build failed at 11:46 with `developerconnect.gitRepositoryLinks.get` denied: the permission had just
  been granted and hadn't spread yet. The rerun at 11:55 passed
- Checked live: pages load, the API refuses requests without the passcode and refuses a wrong one, the passcode
  works, the brain is Meta `muse-spark-1.1` (a live turn took 4.0 s end to end, safety check included), ElevenLabs is on the Creator plan, Perxona loads 57 motions, the voice cap is 20000, and
  the safety model's GPU is running
- Data (memory book, voice notes, ledger) is lost if the instance restarts, for example after each deploy. That's
  fine for the demo, but don't deploy again just before going on stage

### What it costs

| Item | Rate | Event day (12:00 to 17:30) | If left running 24 h | Covered by |
|---|---|---|---|---|
| Safety model GPU on Modal (L4, kept warm) | $0.80/h GPU + about $0.05/h CPU and memory (A10G $1.10/h, T4 $0.59/h if it falls back) | ~$4.70 | ~$20 | Modal's monthly free credit (Billed Cost so far: $0.00) |
| Cloud Run, 1 instance always on (1 vCPU, 1 GiB) | ~$0.065/h CPU + ~$0.007/h memory (list price, Tokyo) | ~$0.40 | ~$1.75 | Cloud Run's monthly free tier covers the first few days |
| Meta `muse-spark-1.1` | per token, roughly 1.2k tokens in and 300 out per turn | cents | cents | |
| ElevenLabs | from the event coupon (Creator plan, 129,007 characters) | $0 | $0 | Event credits |
| Perxona | unlimited during the event | $0 | $0 | Event credits |
| Cloud Build, Artifact Registry | a build per push, one small image | ~$0 | ~$0 | Free tiers |

**Total: about $5 for the event afternoon, about $22 a day if nobody turns it off.** The GPU is ~90% of it.

**After the event (17:30):**
`gcloud run services update okaeri --region asia-northeast1 --min-instances 0 --update-env-vars OKAERI_GUARD_KEEPWARM=0`
(or delete the service), then `modal app stop okaeri-child-guard`. That brings the cost to about zero.

### A nicer URL (DuckDNS)

You can't rename a Cloud Run link. The name comes from the service, so we made a new service called `okaeri`.
**DuckDNS doesn't plug into Cloud Run directly:** Cloud Run's custom domains need a CNAME record and Google
domain verification, and DuckDNS only sets A and TXT records. Two ways that do work:
1. **Google HTTPS load balancer** in front of Cloud Run: point `okaeri.duckdns.org` (A record) at the load
   balancer's IP. Google issues the certificate, which can take 15 to 60 minutes. Costs about $0.025/h (~$18 a month)
2. **Reverse proxy on this VM** (Caddy): DuckDNS points at the VM, and Caddy gets the certificate and forwards to
   Cloud Run. Needs ports 80 and 443 open on the Azure VM, and the VM becomes one more thing that can fail on stage

Before the 15:30 deadline, stick with `okaeri-894526891132.asia-northeast1.run.app`.

Whichever host: set **`OKAERI_PASSCODE=12345678`**, or the deployed server refuses every device (a tunnel counts as another device too).

## Before you hit submit

- [x] **Demo link:** organisers confirmed a non-Vercel link (Cloud Run or a Cloudflare Tunnel) is accepted
- [x] **Safety model:** redeployed on Modal with GPU fallbacks (L4 → A10G → T4); `OKAERI_GUARD_KEEPWARM=1` keeps it warm while the server runs (about $0.80/hour; set it to 0 after the event)
- [x] **Voice cap:** `OKAERI_CAP_TTS_CHARS=20000`
- [x] **Keys:** every key Okaeri uses is in the project's `.env` (Foundry, Meta, ElevenLabs, Perxona, the safety model). `.env` is git-ignored and Docker-ignored, so set the keys on the Cloud Run service separately
- [x] **Passcode chosen: `12345678`.** Set it on the deployed server only, not in the local `.env`:
  - Cloud Run: `gcloud run services update okaeri --region asia-northeast1 --update-env-vars OKAERI_PASSCODE=12345678` (or add `--set-env-vars OKAERI_PASSCODE=12345678` to the first `gcloud run deploy`)
  - Cloudflare Tunnel: start the server with `OKAERI_PASSCODE=12345678 ./run.sh`
- [ ] **Give the judges the passcode** next to the demo link, or they hit a locked tablet. Each device asks for it once
- [ ] **GitHub repo pushed:** the project has 0 commits so far. Keep `.env` and keys out of it
- [ ] Tested in an incognito window: avatar loads, microphone works, audio plays
- [ ] ElevenLabs used? **Yes** (voice `eleven_v4`, Scribe v3 for listening, Eleven Music for today's song) → tick Yes, so it counts for the ElevenLabs award
- [ ] Backup recording or screenshots ready
