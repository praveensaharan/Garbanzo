<p align="center">
  <img src="web/icons/icon-192.png" width="112" alt="The Okaeri app icon: a smiling chick in a doorway">
</p>

<h1 align="center">おかえり Okaeri</h1>

<p align="center">
  <b>A face at the front door for the after-school hours.</b><br>
  It greets your child, practises staying home alone with them, and tells you what matters. Never their words.
</p>

<p align="center">
  <a href="https://okaeri-894526891132.asia-northeast1.run.app/demo"><b>Try the live demo</b></a> ·
  <a href="docs/ARCHITECTURE.md">Architecture and rules</a> ·
  <a href="docs/pitch-deck/okaeri-pitch-deck.pdf">Pitch deck</a>
</p>

<p align="center">
  <img alt="Python 3.12" src="https://img.shields.io/badge/python-3.12-3776AB">
  <img alt="196 tests passing" src="https://img.shields.io/badge/tests-196%20passing-2f7550">
  <img alt="Face: Perxona Connect Kit" src="https://img.shields.io/badge/face-Perxona-e07a3f">
  <img alt="Voice, ears and music: ElevenLabs" src="https://img.shields.io/badge/voice-ElevenLabs-2b2620">
  <a href="https://huggingface.co/pra40109/Llama-Garvit-1.0"><img alt="Our safety model on Hugging Face" src="https://img.shields.io/badge/%F0%9F%A4%97%20Hugging%20Face-Llama--Garvit--1.0-ffd21e"></a>
  <a href="https://huggingface.co/pra40109/Llama-Garvit-1.0"><img alt="Downloads of our safety model in the last month" src="https://img.shields.io/badge/dynamic/json?url=https%3A%2F%2Fhuggingface.co%2Fapi%2Fmodels%2Fpra40109%2FLlama-Garvit-1.0&query=%24.downloads&label=model%20downloads%20(30%20days)&color=ffd21e"></a>
</p>

![The demo view: the Perxona chick on the tablet at the front door, and Mom's phone at work showing an alert with the kind of thing and the time, never the child's words](docs/img/demo-view.webp)

<p align="center"><sub>The demo view (<code>/demo</code>): the tablet at the door on the left, Mom's phone at work on the right. Real screenshot of the running app.</sub></p>

## The problem

3:40 p.m. An eight-year-old lets herself into an empty flat. In Japan these children have a name: **鍵っ子** (*kagikko*, the key kids).

- In about **55%** of working families whose primary-school child gets home first, the child is home alone after school two or three times a week or more ([Nature survey, June 2026](https://dime.jp/genre/2133074/)).
- After-school clubs (学童) are full: a record **1.6 million** children use them and **14,713** are on waiting lists ([Kumanichi, 2026](https://kumanichi.com/articles/2013371)). In 2025, 4th graders were the largest group waiting, the 小4の壁 ([newscoda](https://newscoda.com/articles/afterschool-childcare-waitlist-firstgrade-wall-2026/)).
- Parents' top worries are about safety: the key, locking up, and **a stranger learning the child is home alone (41.3%)**.

Today's tools are a text message, which is no welcome, or a camera the parent watches from work, which is surveillance. Okaeri sits in that hour, for two people: the child who wants someone to say おかえり, and the parent who wants to know *did she get home, and is anything wrong?*

## Why we built it this way

Each part of Okaeri answers something the research says, not a feature we wanted to try:

| What the research says | So Okaeri… |
|---|---|
| In about 55% of working families, the child is home alone after school two or three times a week or more ([Nature](https://dime.jp/genre/2133074/)) | is there at 3:40, speaks first, and says おかえり |
| 41.3% of parents fear a stranger learning the child is home alone ([Nature](https://dime.jp/genre/2133074/)) | says nothing personal until the child answers ただいま, and practises the intercom and a stranger's phone call with her |
| Parents want to know *did she get home, is anything wrong*, not watch a camera feed | sends Mom the kind of thing and the time, **never the words** |
| Common Sense Media rates AI toys "Unacceptable" for emotional attachment, data collection and unreliable answers ([Jan 2026](https://www.commonsensemedia.org/press-releases/common-sense-media-warns-against-ai-toy-companions-after-research-reveals-safety-risks)) | lets code decide: a daily limit, no recordings, homework marked by code, and a second safety model on every reply |
| A text message is no welcome | gives the child a face that reacts to what she says |

<table>
  <tr>
    <td align="center" width="20%"><h2>13</h2>feelings on one face<br><sub>Code picks which one · <code>okaeri/director.py</code></sub></td>
    <td align="center" width="20%"><h2>57</h2>motions, chosen to match the words<br><sub>Perxona Connect Kit</sub></td>
    <td align="center" width="20%"><h2>0</h2>transcripts sent to a parent<br><sub>Rule S3: alerts come from flags alone</sub></td>
    <td align="center" width="20%"><h2>99.6%</h2>unsafe lines caught by our own model<br><sub><a href="https://huggingface.co/pra40109/Llama-Garvit-1.0">Llama-Garvit-1.0</a>, 727 held-out lines</sub></td>
    <td align="center" width="20%"><h2>196</h2>automated tests, no network<br><sub>pytest, 2026-11-28</sub></td>
  </tr>
</table>

## What Okaeri does

A Perxona chick on any tablet by the door (an old one is fine), and a page on the parent's phone.

| Moment | On the tablet | On Mom's phone |
|---|---|---|
| **Someone comes in** | The chick speaks first, with a plain おかえり. Movement can't tell a child from a stranger, so it says nothing personal yet | "Someone came in" |
| **「ただいま」** | Greets Hana by name, passes on Mom's note, asks about yesterday's quarrel | "Hana got home at 15:40" |
| **Homework** | The model reads the worksheet photo; **code** marks every sum and writes a hint, never the answer | "6 of 9 right. To practise: 23 − 9" |
| **留守番 practice** | The intercom rings, a stranger phones, lock the door. Scripted and marked by code; a wrong pick gets a reason and another try | "First pick: open the door. Worth going over tonight" |
| **A worry: 「おされた」** | The camera moves in and the face softens *before* it answers; it says it will tell Mom | "Hurt or pushed, 15:47", with a Call button. Never her words |
| **Mom gets home** | Today's song, made from the day's happy moments and sung by Eleven Music | A summary from the day's log, and what to ask about tonight |

<p align="center">
  <img src="docs/img/practice.webp" width="640" alt="Home-alone practice: the chick beside the intercom camera showing a delivery visitor, with three choices: don't answer, open the door, or say you're on your own">
</p>

## The house rule

**The model proposes, code decides, a parent stays in charge.** Every promise below is a rule in code with a test, not a setting:

- **Mom never sees a transcript.** The function that builds an alert only receives the flag and the time.
- **Nothing personal before ただいま.** A property test feeds random text and checks the name and Mom's note are never said.
- **Never keeps a secret from a parent**, and never asks the child to.
- **No face recognition.** The door watcher compares a 64×48 grey copy of the frame in memory; frames never leave the tablet.
- **Never speaks in a parent's voice.** Voice notes play as the parent's own recording.
- **Never gives a homework answer.** Checked for every problem up to 99 with + − × ÷.
- **A daily time limit**, then "go and play outside", but not when it's raining.
- **A second key:** our own safety model, Llama-Garvit-1.0, reads every ordinary reply. It can hold a reply back but never alerts a parent, and if it's down the code rules still apply.

The full rule list (architecture A1 to A10, safety S1 to S19, privacy P1 to P8) is in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Architecture

```mermaid
flowchart LR
  subgraph home["At home"]
    tablet["Tablet at the door<br/>Perxona chick · door watcher"]
  end
  subgraph work["At work"]
    phone["Mom's phone<br/>alerts · summary · memory book"]
  end
  subgraph server["Okaeri server · FastAPI on Cloud Run"]
    companion["Companion<br/>runs each turn"]
    rules["Code rules<br/>red flags · reply safety · director<br/>homework marking · practice · song checks"]
    memory[("SQLite<br/>facts · stories · events")]
  end
  perxona["Perxona Connect Kit<br/>the chick, 57 motions"]
  eleven["ElevenLabs<br/>v4 voice · Scribe · Music"]
  brain["Meta muse-spark<br/>the brain, strict JSON"]
  guard["Llama-Garvit-1.0 on Modal<br/>our safety model"]
  weather["Open-Meteo<br/>weather at home"]

  tablet <-->|"words, taps, photos"| companion
  companion --> rules
  companion <--> memory
  companion -->|"alerts: kind and time, never words"| phone
  tablet <--> perxona
  companion <--> eleven
  companion <-->|"proposes"| brain
  companion <-->|"second key"| guard
  weather --> companion

  classDef ours fill:#fff6d6,stroke:#c9a227,color:#2b2620
  classDef code fill:#e8f3ec,stroke:#2f7550,color:#1d3b2a
  class companion,memory code
  class rules code
  class guard ours
```

**One turn**, from the child's voice to the chick's face:

```mermaid
flowchart LR
  speak["Child speaks"] --> stt["Scribe<br/>speech to text"]
  stt --> flags{"Red flags<br/>code"}
  flags -->|"urgent"| fixed["Fixed safe reply<br/>model skipped"]
  flags -->|"otherwise"| brain["Brain proposes<br/>reply · emotion · memory"]
  brain --> safety["Reply safety<br/>code"]
  safety --> guard["Our safety model<br/>Llama-Garvit"]
  guard --> director["Director<br/>code picks face and voice tag"]
  fixed --> director
  director --> voice["ElevenLabs v4<br/>spoken by the Perxona chick"]
  flags -->|"any flag"| alert["Mom's phone<br/>kind and time only"]

  classDef code fill:#e8f3ec,stroke:#2f7550,color:#1d3b2a
  classDef model fill:#fdf0e6,stroke:#e07a3f,color:#5a2d10
  classDef ours fill:#fff6d6,stroke:#c9a227,color:#2b2620
  class flags,fixed,safety,director,alert code
  class brain model
  class guard ours
```

Each outside service has one job behind one adapter, so any of them can fail without taking the others down:

| Service | Its job | Measured | If it fails |
|---|---|---|---|
| **Perxona Connect Kit** | The face: the chick, 57 motions, 13 emotions chosen by code | Ready in about 6 s | Retries, then asks to try again (no stand-in face) |
| **ElevenLabs `eleven_v4`** | The voice ("Jessica", picked by measurement); audio tags chosen by code | 1.5 to 3.5 s a line; scripted lines voiced at startup | Perxona's own voice |
| **ElevenLabs Scribe v3** | The ears: one utterance per turn | About 0.7 s | The browser's recognition, or typing |
| **Eleven Music `music_v2_5`** | Today's song, from exactly the lines both keys passed | About 12 s for 48 s of music | The v4 voice sings, then the chick says the words |
| **Meta `muse-spark-1.1`** | The brain: reply, emotion and memory as strict JSON | 2 to 4 s a turn | A fixed safe line. Microsoft Foundry, Gemini or a rule-based mock fit the same adapter |
| **Llama-Garvit-1.0 on Modal** | Our LoRA on Llama Guard 3 1B: a second check on every ordinary reply | About 0.25 s warm | Code rules alone (they never switch off) |
| **Open-Meteo** | The weather at home, for context and the rain rule | Every 20 min, in the background | Left out of the context |

## How it compares

| | What it does | Where Okaeri differs |
|---|---|---|
| **BOCCO emo** ([Yukai Engineering](https://number.bunshun.jp/ud/pressrelease/6a912bca126217dfd0000004)) | A robot with a door sensor and voice messages; since Aug 2026 a paid AI chat that remembers each family member's voice | No robot to buy, no voice prints, nothing personal said before ただいま, safety decided in code |
| **Smart locks and GPS tags** ([Nature Lock](https://www.smartwatchlife.jp/80720/), BoT) | Tell the parent the child got home | Also greets her, practises safety with her, and says what to ask about tonight |
| **AI toys and robots** (Miko and others) | Lessons and chat, with activity reports | Common Sense Media rated AI toys ["Unacceptable"](https://www.commonsensemedia.org/press-releases/common-sense-media-warns-against-ai-toy-companions-after-research-reveals-safety-risks) (Jan 2026), and US senators questioned Miko over [exposed audio](https://www.nbcnews.com/tech/security/ai-toy-maker-exposed-thousands-responses-kids-senators-miko-rcna258326). Okaeri keeps no recordings and no transcripts; the parent gets outcomes |
| **Learning tablets** (スマイルゼミ, チャレンジタッチ) | A full curriculum on a dedicated tablet | Not a curriculum: it checks the school's own homework, with a hint and never the answer |

## Getting started

```bash
git clone https://github.com/praveensaharan/Garbanzo.git okaeri && cd okaeri
./run.sh                 # creates .venv on first run; serves http://localhost:8200
```

| Page | What it is |
|---|---|
| [`/`](http://localhost:8200/) | The home page: what Okaeri is, for parents |
| [`/demo`](http://localhost:8200/demo) | **The demo view:** the tablet and Mom's phone side by side |
| [`/tablet`](http://localhost:8200/tablet) | The tablet at the front door |
| [`/parent`](http://localhost:8200/parent) | Mom's phone: alerts, summary, memory book, notes |

Use Chrome. Press **Start**, then tap through **Try it**: seven one-tap steps that need no camera, microphone or worksheet, each with a line on what to notice. **Start the afternoon again** wipes the day, so the next person gets a fresh afternoon. The door camera, a real homework photo and typing as the child are under **More controls**.

**Keys** are read from `okaeri/.env`, then `~/ideas/.env`; [.env.example](.env.example) lists every setting. With no keys at all, the brain, voice and ears run on offline stand-ins, but the face needs Perxona keys.

**Other devices** need a family passcode: `OKAERI_PASSCODE='pick-8-or-more-characters' ./run.sh`. Each device asks once, for a 30-day cookie. Without one, the server answers only the computer it runs on. For a **public demo** with the made-up family, also set `OKAERI_DEMO_OPEN=1`: `/demo` opens with no typing and login cards show the passcode. Never set it for a real family.

<details>
<summary><b>Developer notes</b>: tuning, rehearsal, health</summary>

- **Rehearsing at night:** `OKAERI_DEMO_TIME=15:40 ./run.sh` makes the clock read 15:40 today.
- **Tablet tuning:** `?close=-3` (how far the lean-in moves), `?frame=fullbody` (the resting shot), `?door=0.04` (a more sensitive door watcher; default 0.07), `?song=audio` (play the song through `<audio>` instead of the avatar's lip-sync).
- **うんどう (exercise time)** uses a second avatar, our own VRM coach in Perxona's Direct mode, so it is off unless `?exercise=1`. After changing a move, rerun `.venv/bin/python scripts/make_moves.py`.
- **Health:** `curl localhost:8200/api/health?deep=1` shows the integrations, today's usage against the caps, Perxona credit and the ElevenLabs quota.
- **Home page screenshots** are real captures: `scripts/capture_home.py` puts the demo in each state and writes `web/img/*.webp`.
- **The chick on the home page** is real too: `scripts/capture_chick.py` records the Perxona chick's 13 feelings, poses and short loops from the running tablet (`web/img/chick/`, `web/video/`). The home page never loads the live avatar, and its exercise coach runs locally with three.js (`web/coach3d.js`).
- **Cost guards:** per-minute rate limits, daily caps on model calls, voice characters, listening seconds and songs, and a usage ledger that counts but never stores text.

</details>

## Tests

```bash
.venv/bin/python -m pytest -q             # 196 tests, no network: unit, property-based, layers, API
.venv/bin/python scripts/e2e_browser.py   # real browser and real keys, against a running server
```

The suite includes property tests for the promises above (a flag never disappears, alerts never depend on what was said, nothing personal before ただいま, no hint ever gives an answer) and a layer test that keeps the core free of network code.

## Our child-safety model

Llama-Garvit-1.0 is our LoRA on Meta's Llama Guard 3 1B, trained for content aimed at children aged 4 to 12, served on a Modal L4. The weights and the full model card are on [Hugging Face](https://huggingface.co/pra40109/Llama-Garvit-1.0).

<p align="center">
  <a href="https://huggingface.co/pra40109/Llama-Garvit-1.0">
    <picture>
      <source media="(prefers-color-scheme: dark)" srcset="docs/img/garvit-results-dark.svg">
      <img src="docs/img/garvit-results-light.svg" width="760" alt="Our safety model before and after fine-tuning, on 727 held-out lines: unsafe lines caught rose from 51.9% to 99.6%, false alarms fell from 2.0% to 0.6%, and exactly the right categories rose from 0% to 81.5%">
    </picture>
  </a>
</p>

<p align="center">
  <a href="https://huggingface.co/pra40109/Llama-Garvit-1.0"><img src="docs/img/huggingface-page.webp" width="760" alt="The Llama-Garvit-1.0 page on Hugging Face: tagged Text Classification, PEFT, English, Japanese, LoRA, llama-guard and child-safety, 39 downloads last month, and a model tree showing it as an adapter on meta-llama/Llama-Guard-3-1B"></a>
  <br><sub>The model on Hugging Face, 28 November 2026: 39 downloads in the last month. The badge at the top of this page shows the live count.</sub>
</p>

The model card is honest about its limits: it has only been tested on lines from the same sources it was trained on, and it had never seen an unsafe Japanese line, which is why Okaeri also gives it the English gloss. Inside Okaeri it reads each reply in Japanese and in the brain's English gloss in one request. On our latest check (`scripts/eval_guard.py --compare`, 17 Japanese replies, 2026-11-27), the gloss caught 8 of 10 unsafe replies with 3 of 7 false alarms; the Japanese alone caught 3 of 10. It reads both because the gloss is written by the model being checked.

```bash
.venv/bin/modal deploy modal_apps/child_guard.py   # needs Modal secrets huggingface-secret and okaeri-guard
OKAERI_GUARD_KEEPWARM=1 ./run.sh                     # keeps the L4 warm while you demo (about $0.80 an hour)
.venv/bin/modal app stop okaeri-child-guard          # take it down
```

## Deploy

`Dockerfile` and `cloudbuild.yaml` build the image, run the tests inside it, and deploy to Cloud Run (`asia-northeast1`) on every push to `main`. A failing test stops the deploy. Keys and `OKAERI_PASSCODE` are set on the service; data is kept in the instance, which suits a demo.

## Project layout

```
okaeri/          the server
  companion.py   one turn: the model proposes, code decides
  safety.py      red flags and reply safety (key 1)
  director.py    emotion, voice tag and camera, chosen by code
  homework.py    marks worksheets and writes hints
  practice.py    るすばん れんしゅう scripts and marking
  song.py        today's song: facts, checks, fallback lines
  alerts.py      alerts built from flags only
  memory.py      SQLite: facts, stories, events, relay notes
  brain.py · voice.py · ears.py · music.py · guard.py · weather.py   one adapter per outside service
web/             the tablet, the parent phone, the demo view and the home page (plain HTML and JS, no build step)
modal_apps/      our child-safety model on Modal
scripts/         end-to-end check, voice and guard evaluations, demo assets
docs/            architecture and rules, pitch deck, screenshots
tests/           196 tests
```

## Credits

- The voice handling follows the MIT-licensed Maker demo; the presenter loading follows the Apache-2.0 Perxona Connect Kit sample.
- Icons: [Lucide](https://lucide.dev) (ISC). The exercise coach is the VRoid Studio sample model 千駄ヶ谷 篠 by VRoid Project (pixiv), whose licence allows use, modification and redistribution ([web/avatars/LICENSE.md](web/avatars/LICENSE.md)).
- The demo family (Hana, 8, and her mum) is made up.
