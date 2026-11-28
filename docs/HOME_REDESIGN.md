# Okaeri home page: a playful, avatar-first redesign

**Status:** plan only, written 2026-11-28. Nothing in the app, the page or its assets has been changed. This file is the brief for whoever builds the new home page (`web/home.html`), whether by hand or with Hallmark.

**What it asks for:**
- a home page full of the chick, as playful as a children's product;
- as carefully built as RoleEdge's home page;
- an app icon;
- a section that shows the architecture.

**Sources:**
- the current page (`web/home.html`, `web/home.css`, Hallmark log in `.hallmark/log.json`);
- RoleEdge's home page (RoleEdge repo: `web/app/home.html`, `web/app/css/home.css`, `web/app/js/home.js`, `web/app/js/motion.js`, `web/app/css/tokens.css`), viewed in Chromium at 1440 px;
- the miko.ai home page, viewed in Chromium at 1440 px on 2026-11-28, with computed styles read from the live page;
- [ARCHITECTURE.md](ARCHITECTURE.md), [architecture-map.html](architecture-map.html), [README](../README.md) and `okaeri/director.py`.

---

## Contents

1. [The brief](#1-the-brief)
2. [The current page](#2-the-current-page)
3. [What to take from RoleEdge](#3-what-to-take-from-roleedge)
4. [What to take from miko.ai, and what not to](#4-what-to-take-from-mikoai-and-what-not-to)
5. [The direction: one afternoon at the genkan](#5-the-direction-one-afternoon-at-the-genkan)
6. [Design tokens](#6-design-tokens)
7. [The app icon](#7-the-app-icon)
8. [The page, section by section](#8-the-page-section-by-section)
9. [The architecture section](#9-the-architecture-section)
10. [Avatar assets](#10-avatar-assets)
11. [Motion and interaction](#11-motion-and-interaction)
12. [Accessibility, performance and honesty](#12-accessibility-performance-and-honesty)
13. [Files to add or change](#13-files-to-add-or-change)
14. [Build order and time](#14-build-order-and-time)
15. [Decisions to make](#15-decisions-to-make)

---

## 1. The brief

**In one sentence:** a parent or judge who lands on the page should meet the chick in the first second, see it react to a child's afternoon as they scroll, and leave knowing two things: it is fun for the child, and the parent stays in charge.

| Goal | What it means on the page |
|---|---|
| **Playful** | Bright warm colour, rounded type, blobs, stickers, speech bubbles and gentle motion. It should look like something a child would want to talk to |
| **Avatar-first** | The chick appears in every section, as a cut-out, never boxed inside a screenshot. It changes face and pose with the story |
| **Stands out** | One signature idea that no other companion site has: the page is one afternoon, from 15:40 to 18:30 (section 5) |
| **Credible to parents** | The safety story keeps its own band, with plain promises and the real alert the parent gets ("Built for kids, trusted by parents", borrowed from miko.ai) |
| **Shows the engineering** | A dusk-coloured "How it works" band with the architecture, the sponsors' parts and our own guard model, built the way RoleEdge shows its pipeline |
| **Has an identity** | An app icon and a matching mini chick used as the favicon, the nav mark, and a small guide that peeks around the page |

**Constraints that stay:**
- Plain HTML, CSS and ES modules, no build step, served from `/static` (the same as today).
- `/` and `/static` are public (`okaeri/auth.py`: pages and `/static` hold no data). The home page must not call any `/api` route and must never load the live Perxona presenter: that would spend credits for every visitor. Everything on the page is pre-captured or rendered locally.
- The family on screen is the made-up demo family (rule S13).
- Every number and claim matches the README on the day it ships.

---

## 2. The current page

![The current home page is a quiet cream page: a headline beside one screenshot of the chick, then four tabs, a pair, a list of rules and a closing band](../.hallmark/shots/localhost-8200-1440x900.png)

The current page (Hallmark, 2026-11-21, `okaeri-home-v1`) has six blocks: a hero, a four-tab switcher, the child's words beside the parent's alert, six rules in rows, a closing band with the memory book, and a colophon.

**Keep:**
- **The hero question.** "Who says おかえり when you're at work?" is the best line on the page.
- **The signature pair.** The child's words beside the alert the parent actually gets. That is the product's promise in one picture.
- **Real captures.** `scripts/capture_home.py` puts the running product in each state, so nothing on the page is a mock-up.
- **The plain, honest copy.**

**What holds it back:**

| Problem | Effect |
|---|---|
| The chick appears only inside two screenshots, framed by the tablet's controls | It reads as a product page for a tablet app, not a character a child would love |
| One flat cream colour and no motion | Calm, but forgettable next to other companion projects |
| うんどう (exercise time) and today's song are missing | These are the two best avatar moments, and the strongest proof for "Best use of Perxona" and "Best with ElevenLabs" |
| No architecture, no sponsor names above the footer | Judges have to go to the README to see what is built |
| No icon (no favicon on any page: home, tablet or parent) | Browser tabs show the default globe; nothing to put on a home screen |
| The copy leads with "it speaks first" (the door watcher) | It conflicts with the reframe in `10_okaeri_pivot_and_judges.md` (the child starts everything; the door watcher is an option the parent switches on) |

---

## 3. What to take from RoleEdge

RoleEdge's home page is the best-built page in our repos. Its look (black, Geist, enterprise) is wrong for a child's product, but its structure and craft carry over directly.

**Take the patterns, not the code.** Write Okaeri's versions fresh: the Kiroween plan wants Okaeri code new, and RoleEdge's files are © Role Enterprise.

| RoleEdge pattern | Where it is (RoleEdge repo) | Okaeri version |
|---|---|---|
| **Pill badge above the hero headline** ("● Live demo in English and 日本語 · Built on Meta models") | `web/app/home.html`, hero | "● Live demo · Perxona face · ElevenLabs voice" |
| **Headline that rises word by word, with one rotating word** ("Be there for Mom. / Dad. / your kids.") | `js/motion.js` `splitHeadline()`, `rotate()` | "Who says おかえり when you're at work / at the shop / on the train?" Keep it to one rotating slot |
| **Two-tone headings**: a statement in ink, then a softer second half ("Share a reel. *Get a conversation.*") | `.soft` spans throughout | Every section heading, e.g. "13 feelings. *Code picks which one.*" |
| **Hero product loop** with scene chips under it and floating proof cards beside it | `js/home.js` `heroLoop()`, `FLOATS` | The chick cycles おかえり → しゅくだい → うんどう; proof cards say "Parent phone: home at 15:40" and "ElevenLabs v4 · [warmly]" |
| **Stat strip** under the hero, big numerals with a source line under each | `#why` strip, `Doto` display font | Our own product facts (section 8.2) in Zen Maru Gothic 900 numerals. No outside statistics unless they cite a primary source the way RoleEdge does |
| **Numbered eyebrow chips** ("01 See it in action") | every `.sec` | "01 Meet the chick" and so on, each with its clock time |
| **Pipeline timeline**: Read → Understand → Plan → Make → Verify → You approve, each step labelled with the model or "code" that runs it | `#demo` share card | The architecture band (section 9): each node says who decides, model or code |
| **Sticky chapter scroller** ("01/06 Mind map …"), with the text scrolling past a pinned visual | `#demo .chapter` | "The afternoon": six chapters from 15:40 to 18:30 beside a pinned tablet (section 8.4) |
| **"Built on" chip row** listing each model and its job in mono type | under the chapters | "Built with" row: `eleven_v4` voice, `scribe_v3` ears, `music_v2_5` song, Perxona Connect Kit face, Foundry `gpt5mini` brain, Llama-Garvit-1.0 guard |
| **Dark model-card section** for Llama-Garvit, with "Try it" lines marked passed or held | `#kids` | Our guard's card with Okaeri's own eval numbers, and three try-it lines (section 9.3) |
| **Compare table** by category, not by company, with a note on how it was judged | `#compare` | Optional (section 8.9) |
| **Roadmap**: Live now / Next / Later on a progress line | `#roadmap` | Section 8.10 |
| **Header that takes the colour of the section under it** | `motion.js` `nav()` with `data-theme` | The same, and it also shows the section's clock time (section 5) |
| **Dark bands that fade into their light neighbours** | `.sec.dark` gradients | The evening bands: the page darkens towards dusk |
| **Motion that starts only on screen and stops when it leaves; final states with reduced motion** | `whenVisible()`, `reduce` | The same rule for every animation here (section 11) |
| **Vendored three.js 0.169.0 and @pixiv/three-vrm 3.1.0 (MIT)** for the 3D avatar, with no CDN or build | `web/app/vendor/` | The same versions for the live coach, plus `@pixiv/three-vrm-animation` 3.1.0 for our VRMA moves (section 8.5) |

**Don't take:**
- the black-and-grey brand;
- Geist and the dot-matrix Doto font;
- the enterprise tone;
- the density: RoleEdge shows every agent and every app. Okaeri should show one child's afternoon.

---

## 4. What to take from miko.ai, and what not to

miko.ai sells a companion robot for children aged 5–10. It is the closest commercial reference for "playful for the child, trusted by the parent".

**What the page uses (read from the live page's computed styles):**

| Element | miko.ai | Notes |
|---|---|---|
| Heading font | Degular Display, 700, 60–86 px | A commercial font: **don't use it**. Zen Maru Gothic gives us the same friendly roundness, and it already sets Japanese |
| Body font | Assistant | |
| Heading colour | Deep teal `#0B3533` | Our equivalent is a deep cocoa |
| Primary button | Coral `#EE6B6B`, white text, 60 px radius, soft drop shadow | White on that coral is **3.0:1, which fails WCAG AA**. We use dark text on sun yellow instead (9.8:1) |
| Section bands | White, with peach `#FFEDE6` bands whose top and bottom edges are **cloud shapes** | We use a peach band with cloud edges for the safety section |
| Scripts | GSAP, ScrollMagic, TweenMax, Slick carousel | We need none of them: CSS and IntersectionObserver are enough |

**Techniques worth borrowing:**

1. **The character, huge and cropped.** A robot cut-out larger than the viewport's half-height peeks in from the right edge beside the "quotient" list. *Okaeri:* the chick cut-out peeking in from the page edge in the safety band, and standing in the doorway in the hero, breaking out of its frame.
2. **Blob-masked imagery.** Photos sit in soft, irregular blobs, not rectangles. *Okaeri:* every capture and loop sits in a blob or an arch (the genkan door).
3. **Speech bubbles.** A child's question and the robot's answer appear as bubbles over the picture ("Hey Miko, how many moons does Jupiter have?"). *Okaeri:* the child's Japanese and the chick's reply as bubbles, with English under each, throughout.
4. **Two colours in one headline.** "Safety, Privacy" in green, "& Responsible AI" in blue. *Okaeri:* おかえり in carrot with a hand-drawn underline; the rest in ink and soft.
5. **One coloured initial letter.** The coral "Q" in each "…Quotient". *Okaeri:* each of the four moments starts with a big coloured kana: **お**かえり, **し**ゅくだい, **う**んどう, **う**た.
6. **A trust triad.** "Built for Kids. Trusted by Parents." over three rounded cards (Kid-Safe by Design, Protected Conversations, Parental Control), each with a colourful icon. *Okaeri:* section 8.7.
7. **Rounded cards, about 30 px radius, with a soft shadow.**
8. **A marquee.** Press logos in two rows moving in opposite directions. *Okaeri:* a "Built with" strip of the sponsor and model names (section 8.2). Use text wordmarks, not logo files, unless each sponsor's brand rules allow the logo.
9. **Line icons in a distinct colour per stat** ("5,000 / 500k / 2030").

**Don't borrow:**
- the sale badge, the countdown, the "claimed" counter and the sticky buy bar: they are shop pressure, and we sell nothing;
- the influencer and kids'-channel cards: we have no real users, and the family is made up;
- full-bleed stock video of real children: our pictures are of the product.

---

## 5. The direction: one afternoon at the genkan

**Working name: Genkan Pop.**

**The signature idea: the page is one afternoon.** Okaeri's story happens between 15:40 (the child gets home) and 18:30 (the parent arrives), so the page follows that clock:

- **Every section carries a time,** in its eyebrow chip: "15:40 · 01 Meet the chick".
- **A clock chip in the header ticks** to the time of the section on screen, with a small flip animation.
- **The light changes as you scroll:** bright afternoon paper at the top, golden around うんどう, and dusk indigo from "How it works" to the end. RoleEdge's dark bands become our evening.
- **The chick changes with the story:** waving at 15:40, caring at 15:47, looking down at the worksheet at 16:05, cheering the coach at 16:30, singing at 18:30, waving goodbye at the bottom.

**Five rules for every section:**

1. **The chick is on screen.** As a cut-out, a loop, the live coach or the mini chick.
2. **The child's words are the decoration.** Big Japanese in bubbles, always with English under it.
3. **Playful surface, serious engine.** Every fun moment sits next to the rule that keeps it safe.
4. **Everything shown is real.** Captured from the running product, and every number is from the README.
5. **Motion only on screen.** Nothing moves while it is off screen, and every animation has a reduced-motion state.

---

## 6. Design tokens

These extend the tablet's palette in `web/style.css`, so the home page, the tablet and the parent phone still look like one product. Contrast ratios are measured against the background each colour is used on.

### 6.1 Colour

| Token | Hex | Use | Contrast |
|---|---|---|---|
| `--paper` | `#FBF7F0` | Page background (the same as the tablet's `--bg`) | |
| `--ink` | `#2B2620` | Body text, outlines, primary button text | 14.0:1 on paper |
| `--cocoa` | `#5B3A1E` | Section headings (our version of miko's deep teal) | 9.5:1 on paper |
| `--soft` | `#7A6E62` | The softer second half of two-tone headings | 4.6:1 on paper (large text only) |
| `--muted` | `#6F665D` | Captions and meta | 5.3:1 on paper |
| `--sun` | `#FFC94A` | **Primary buttons** (ink text), the icon background, highlights | ink on sun 9.8:1 |
| `--carrot` | `#E07A3F` | The brand accent: the door arch in the icon, おかえり in headlines, underlines | Decorative; never small text on paper |
| `--carrot-text` | `#A3501F` | Links and accent text on paper | 5.3:1 |
| `--comb` | `#E5484D` | The chick's comb, alert pulse, kana initials at display size | |
| `--peach` | `#FFE9DC` | The safety band with cloud edges | ink on peach 12.8:1 |
| `--sky` | `#BFE0FF` | Blob backgrounds behind cut-outs | ink on sky 10.9:1 |
| `--leaf` | `#CDEBC4` | Blob backgrounds, "passed" chips | ink on leaf 11.6:1 |
| `--dusk` | `#232742` | The evening bands: How it works, Roadmap, the closing call to action, the footer | paper on dusk 13.7:1 |
| `--dusk-soft` | `#9A8FB8` | Soft heading halves on dusk | 4.9:1 |
| `--star` | `#FFC94A` | Stars and highlights on dusk (the same as `--sun`) | 9.5:1 on dusk |

**Architecture colour language:** reuse it from [architecture-map.html](architecture-map.html), so the home page and the architecture page agree.

| Meaning | On paper | On dusk |
|---|---|---|
| Code decides | `#2A5B8E` on `#E3EDF8` | `#88B7E7` on `#14253A` |
| The model proposes | `#9C5A00` on `#FFF0D3` | `#F2AD4A` on `#362710` |
| Our own safety model | `#2D7649` on `#E1F2E7` | `#76C997` on `#12291B` |
| Parent alert | `#B3261E` on `#FBE4E2` | `#F28B82` on `#391613` |

### 6.2 Type

| Role | Font | Size (desktop → 375 px) | Notes |
|---|---|---|---|
| Hero headline | Zen Maru Gothic 900 | `clamp(2.75rem, 6vw + 1rem, 6rem)` | Two-tone; おかえり in carrot with an SVG squiggle underline |
| Section heading | Zen Maru Gothic 700 | `clamp(2rem, 3vw + 1rem, 3.5rem)` | Cocoa plus soft |
| Kana initial | Zen Maru Gothic 900 | 1.6× the heading | Coloured: carrot, comb, sky-blue `#3D8BD9`, leaf-green `#3E9B4F` |
| Big numerals | Zen Maru Gothic 900 | `clamp(2.5rem, 4vw, 4rem)` | The stat strip and the guard card |
| Body | `system-ui, "Hiragino Sans", "Noto Sans JP", sans-serif` | 1.0625rem, line height 1.6 | The same as today |
| Audio tags, model IDs | `ui-monospace, SFMono-Regular, Menlo, monospace` | 0.8125rem | `[warmly]`, `eleven_v4` |
| Background kana | Zen Maru Gothic 900, outlined (`-webkit-text-stroke: 2px`) | 28vw | A giant おかえり behind the hero at 6% opacity, `aria-hidden` |

Load `Zen+Maru+Gothic:wght@500;700;900` (today only 700 is loaded).

### 6.3 Shape and depth

| Token | Value | Use |
|---|---|---|
| `--r-sm` | 12 px | Chips, inputs |
| `--r-md` | 20 px | Small cards |
| `--r-lg` | 28 px | Cards (miko is about 30 px) |
| `--r-xl` | 40 px | Big panels, the tablet frame |
| `--r-pill` | 999 px | Buttons, badges, eyebrow chips |
| `--shadow-soft` | `0 10px 30px -12px rgb(91 58 30 / .25)` | Cards and buttons (warm, not grey) |
| `--shadow-lift` | `0 18px 40px -14px rgb(91 58 30 / .35)` | Hover |

**Stickers.** Cut-outs get a white outline and a soft shadow from CSS alone:

```css
.sticker { filter: drop-shadow(3px 0 0 #fff) drop-shadow(-3px 0 0 #fff) drop-shadow(0 3px 0 #fff)
                   drop-shadow(0 -3px 0 #fff) drop-shadow(0 10px 18px rgb(91 58 30 / .22)); }
```

**Blobs and clouds.**
- Keep three blob shapes as SVG `clipPath`s in `home.html` (`#blob-a`, `#blob-b`, `#blob-c`) and reuse them.
- The genkan arch is a fourth: a rounded-top door, the same shape as the icon's door.
- Cloud edges are one SVG path, repeated horizontally, above and below the peach band.

**Speech bubbles.** `--r-lg` radius, white fill, a 2 px ink outline, and a tail made with `::after`.
- Child bubbles sit on the left in sky blue.
- Chick bubbles sit on the right in white.
- The English goes under each bubble in muted 0.875rem.

---

## 7. The app icon

**The idea:** the chick's face in the genkan doorway. The door arch says "home"; the face is the character. The comb and beak keep it readable at 16 px.

It was drafted and checked at 16, 32, 64 and 180 px on light (`#FBF7F0`) and dark (`#1E1B18`) backgrounds. The face, comb and eyes stay readable at 16 px, and the yellow square holds its edge on both.

**The source,** to be saved as `web/favicon.svg`:

```svg
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" role="img" aria-label="Okaeri">
  <defs><clipPath id="sq"><rect width="64" height="64" rx="16"/></clipPath></defs>
  <g clip-path="url(#sq)">
    <rect width="64" height="64" fill="#FFC94A"/>
    <path d="M11 64V32a21 21 0 0 1 42 0v32z" fill="#E07A3F"/>
    <g fill="#E5484D"><circle cx="27.5" cy="17" r="3.6"/><circle cx="32.5" cy="14" r="4.2"/><circle cx="37.5" cy="17" r="3.6"/></g>
    <ellipse cx="32" cy="38" rx="18.5" ry="17.5" fill="#FFFFFF"/>
    <circle cx="24.8" cy="36" r="3.3" fill="#2B2620"/><circle cx="39.2" cy="36" r="3.3" fill="#2B2620"/>
    <circle cx="25.9" cy="34.8" r="1.1" fill="#FFFFFF"/><circle cx="40.3" cy="34.8" r="1.1" fill="#FFFFFF"/>
    <path d="M27.8 42.2h8.4l-4.2 4.8z" fill="#F5A524" stroke="#C9741A" stroke-width="1" stroke-linejoin="round"/>
    <ellipse cx="19.8" cy="42.6" rx="2.9" ry="1.9" fill="#F7A8A0"/><ellipse cx="44.2" cy="42.6" rx="2.9" ry="1.9" fill="#F7A8A0"/>
  </g>
</svg>
```

**Files to make from it:**

| File | Size | How |
|---|---|---|
| `web/favicon.svg` | vector | The source above |
| `web/icons/icon-32.png` | 32 × 32 | Render the SVG (Playwright or `rsvg-convert`) |
| `web/icons/apple-touch-icon.png` | 180 × 180 | The same, with no transparency (iOS adds its own corners). Use a full square: remove the `clip-path` and keep the yellow to the edges |
| `web/icons/icon-192.png`, `icon-512.png` | 192, 512 | For the manifest |
| `web/icons/icon-maskable-512.png` | 512 | A full-bleed yellow square with the door and face scaled to 80% inside the safe zone |
| `web/manifest.webmanifest` | | `name` "Okaeri おかえり", `short_name` "Okaeri", `start_url` "/tablet", `display` "standalone", `background_color` `#FBF7F0`, `theme_color` `#FFC94A`, and the icons above |

**Where to link it:** in all three pages (`home.html`, `index.html` for the tablet, `parent.html`):

```html
<link rel="icon" href="/static/favicon.svg" type="image/svg+xml">
<link rel="icon" href="/static/icons/icon-32.png" sizes="32x32">
<link rel="apple-touch-icon" href="/static/icons/apple-touch-icon.png">
<link rel="manifest" href="/static/manifest.webmanifest">
<meta name="theme-color" content="#FFC94A">
```

- **"Add to Home Screen" then opens the tablet page full-screen.** That supports the "it's the old tablet you already have" answer for the judges.
- **`/favicon.ico` will still 404** (browsers ask for it by default). That's optional to fix: one `FileResponse` route in `okaeri/app.py`. Everything else is static files.

**The mini chick.** The face from the icon, without the square and the door, becomes a small SVG mascot used:
- beside the wordmark;
- peeking from section edges;
- in the footer.

Its eyes are two `<circle>`s that can follow the pointer (on fine-pointer devices only) and blink every 4–7 seconds. It is cheap, fully ours, and needs no capture.

**Wordmark:** the mini chick, then おかえり in Zen Maru Gothic 900, then "Okaeri" in small caps in muted.

---

## 8. The page, section by section

Each section gives:
- its **time**, and the **eyebrow chip** text;
- the **headline**: the first half in cocoa, *the soft half in italics here*;
- the **copy**;
- **the chick**: what it does there;
- the **interaction**;
- where the idea is **borrowed from**;
- the **assets** it needs.

**Asset names refer to section 10.**

### 8.0 Header

- **Sticky.** It turns from transparent to paper when scrolled, and takes the dusk colour over dusk sections (RoleEdge's `data-theme` header).
- **Left:** the mini chick and the wordmark.
- **Centre** (desktop only), links to: Meet the chick · The afternoon · うんどう · Safety · How it works.
- **Right:**
  - the **clock chip** (`15:40`), which flips to the time of the section on screen;
  - the primary button, **Try the tablet** (sun, ink text, pill).
- **Mobile:** the wordmark, the clock chip and the button. The links fold into a menu sheet.

### 8.1 Hero · 15:40

- **Pill badge:** "● Live demo · Perxona face · ElevenLabs voice".
- **Headline:** Who says **おかえり** *when you're at work?*
  - The words rise one by one.
  - "at work" rotates through "at work / on the train / at the shop", as RoleEdge's `rotate()` does.
- **Lead:** "Okaeri is a little chick on the tablet by your front door. It welcomes your child home, remembers their day, checks their sums, and tells you what matters, never their words."
- **Buttons:** **Try the tablet** (primary) · **Open the parent phone** (outline pill).
- **The chick:**
  - It stands in the genkan doorway: an arch-masked crop of `web/genkan.svg`, with the cut-out of the chick waving (`chick-wave.webp`), about 520 px tall on desktop.
  - It overlaps the bottom edge of the arch, so it breaks out of its frame (miko's cropped robot).
  - A speech bubble types 「おかえり、ハナちゃん！」, then "Welcome home, Hana!" under it.
  - Behind everything, a giant outlined おかえり (background kana, 6% opacity).
- **The intro, once per visit:**
  - Two sliding door panels (引き戸) part over 700 ms to reveal the chick, which gives a small bounce.
  - With reduced motion, or on a repeat visit in the same session, the door is already open.
- **The hero loop** (RoleEdge's `heroLoop`):
  - Every 6 seconds the doorway scene changes, with chips under it: ● Coming home · Homework · Exercise time.
  - **Coming home:** wave, the bubble above.
  - **Homework:** `chick-lookdown.webp` with a worksheet sticker and a "6 / 9" badge.
  - **Exercise time:** the coach still (`coach-pose.webp`) beside a cheering chick.
  - **Proof cards float beside it** and change with the scene:
    - "Parent phone · Home at 15:40";
    - "ElevenLabs v4 · `[happy]`";
    - "Homework · 6 of 9 right, hint, no answer";
    - "Exercise · 3 moves, counted on the tablet".
  - The loop pauses on hover or focus, and stops off screen.
- **Mobile:** the doorway goes on top (about 300 px), with the text and buttons under it.

### 8.2 The "Built with" strip and the stat strip

**Marquee.** One row of text wordmarks in muted ink, scrolling slowly. It pauses on hover and focus, and shows as a static wrapped row with reduced motion:

> Perxona Connect Kit · ElevenLabs v4 · ElevenLabs Scribe v3 · Eleven Music · Microsoft Foundry · Modal · Llama-Garvit-1.0 (ours)

**Stats.** Four numbers that count up when they come on screen. Every number is from the README or the code:

| Number | Label | Source line |
|---|---|---|
| **13** | feelings, and code picks which one | `okaeri/director.py` |
| **57** | motions on the chick | README (ARCHITECTURE.md says 60: settle this before shipping) |
| **0** | transcripts sent to a parent | Rule S3: alerts are built from flags alone |
| **167** | automated tests | `pytest`, 2026-11-28 |

Re-run `pytest` on the day it ships, and update the number.

### 8.3 Meet the chick · 15:40 · eyebrow "01"

- **Headline:** 13 feelings. *Code picks which one.*
- **Copy:** "The chick's face and voice change together. The model may suggest a feeling; code makes the choice. A worry always gets a caring face, never a giggle."

**The chick: a sticker wall.**
- Thirteen sticker cut-outs, one per Perxona emotion, each in its own coloured blob.
- **Each sticker shows** the feeling's name and the ElevenLabs v4 audio tag that code pairs with it, in mono. The pairs, from `director.py`:

| Feeling | Tag | Feeling | Tag |
|---|---|---|---|
| joy | `[happy]` | surprise | `[surprised]` |
| excitement | `[excited]` | realization | `[excited]` |
| admiration | `[impressed]` | embarrassment | `[sheepishly]` |
| caring | `[warmly]` | confusion | `[confused]` |
| gratitude | `[happy]` | sadness | `[sad]` |
| curiosity | `[curious]` | disappointment | `[sighs]` |
| annoyance | `[playfully]` | | |

- **On hover, focus or tap,** the sticker tilts and lifts. A large preview of that feeling shows on the left, with a caption saying when code chooses it:
  - **caring:** "Always, when a child says something worrying. The camera also leans in first."
  - **joy:** "The default when the model suggests nothing we allow."
  - **Big feelings** (joy, excitement, admiration, gratitude, surprise, realization): "Softened to caring if the child sounds tired or frowns."
- **Optional:** a 2-second voice clip per feeling (the same line in each tag), pre-rendered once. It plays only on a click, never on hover.
- **Borrowed from:** miko's "quotient" list (a coloured icon per item); RoleEdge's "Try it" lines.
- **Assets:** `chick-emotion-{name}.webp` × 13, and optionally `voice-{name}.mp3` × 13.
- **Mobile:** a 3-column grid; the preview opens as a bottom sheet.

### 8.4 The afternoon · 15:40 → 18:30 · eyebrow "02"

- **Headline:** One afternoon. *Six moments.*
- **Layout:** RoleEdge's sticky chapter scroller.
  - On the left, six chapters scroll past.
  - On the right, a pinned tablet frame (`--r-xl`, warm shadow) plays that chapter's loop.
  - A phone slides in beside the tablet whenever the parent is told something.
  - The section background shifts with the chapters, from paper to gold.

| Time | Chapter | Bubbles (child → chick) | The chick (loop) | The phone |
|---|---|---|---|---|
| 15:40 | **おかえり** | 「ただいま！」 → 「おかえり、ハナちゃん！ママから伝言、プリン食べていいって。」 | `loop-arrive` (waves) | "Home 15:40" |
| 15:47 | **A worry** | 「やすみじかんに おされた」 → 「おしえてくれて ありがとう。ママにも つたえておくね。」 | `loop-caring`: the camera leans in, the face softens *before* it answers | The alert card: category and time, a call button. **No words** |
| 16:05 | **しゅくだい** | Holds up the sheet → 「9もん中 6もん せいかい！ 23から 10を ひいて、1を たしてみよう。」 | `loop-homework` (looks down at the sheet, then up) | "6 of 9 right · to practise: 23 − 9, 9 × 6" |
| 16:30 | **うんどう** | 「うんどうしよう！」 → 「いち、に、さん！」 | `loop-coach` (the coach on stage, the chick cheering) | "Moved along in 3 of 3" |
| 17:10 | **A frog drawing** | 「カエルの絵をかいたの」 → 「すてき！ あとで ママに みせてね。」 | `loop-joy` | Memory book: "Likes: drawing frogs" |
| 18:30 | **Pickup** | — | `loop-sing` (sings today's song) | Pickup summary: "Ask Hana about the frog drawing" |

**Under each chapter, one line of the rule behind it,** in a small "code decides" chip:
- **15:47:** "Red flags are code. Once caught, a worry is never downgraded."
- **16:05:** "Code marks every sum. The model never sees an answer."
- **16:30:** "No image leaves the tablet: one movement number per step."

**Fallbacks:** without the loops, the chapters use today's captures (`tablet-arrival.webp`, `tablet-homework.webp`, `phone-alert-card.webp`, `phone-recap-card.webp`, `phone-memory-book.webp`).

**Mobile:** no sticky pinning. Each chapter is a card: the time, the bubbles, then its loop, then the phone card.

### 8.5 うんどう · 16:30 · eyebrow "03"

- **Headline:** **う**んどう. *Copy the coach. Nobody can fail.*
- **Copy:** "Okaeri's coach shows three moves and your child copies them. The tablet counts movement on the device and keeps no picture. Effort is enough."
- **The avatar: the live 3D coach.**
  - `coach.vrm` performs our VRMA clips in the browser, rendered with three.js and three-vrm. No Perxona call, so no credits.
  - Move chips: のびのび · よこまげ · おかえりダンス, or the second routine: ひざまげ · あしぶみ · ダンス.
  - The counting いち・に・さん pops over the stage, timed from `web/motions/moves.json`.
  - The chick cut-out (`chick-cheer.webp`) cheers 「すごい！」 at the side.
- **Loading:**
  - `coach.vrm` is 14.9 MB, so load nothing until the visitor presses **Start the coach** on the poster (`coach-pose.webp`).
  - Show a progress ring while it loads.
  - Stop rendering when the section leaves the screen.
- **Libraries:** vendor three 0.169.0, @pixiv/three-vrm 3.1.0 and @pixiv/three-vrm-animation 3.1.0 (all MIT) under `web/vendor/`, with an import map. These are RoleEdge's vendored versions plus the animation package; check the three packages work together before relying on them.
- **If WebGL fails,** keep the poster and play `loop-coach`.
- **Borrowed from:** miko's "Physical Quotient"; RoleEdge's 3D avatar (`avatar3d.js`).

### 8.6 Today's song · 18:30 · eyebrow "04"

- **Headline:** **う**た. *A song about their day, made at pickup.*
- **Copy:** "Code picks today's happy moments, never anything tied to a worry. The model writes four lines, both safety keys check them, and Eleven Music sings exactly those words. One song a day."
- **The chick:** `chick-sing.webp`, swaying, with floating music notes (SVG).
- **The karaoke card:**
  - The four Japanese lines, with English under each.
  - A big play button.
  - The current line lights up as it plays (timings from the song's composition plan, or estimated evenly per line).
- **Asset:** `song-demo.mp3`. Make it once on the event's Creator key for the demo family, and record the credits used in the ledger. Until then, use the v4 `[sings]` fallback recording.
- **Borrowed from:** miko's singing-robot photo with music notes; RoleEdge's "On Mom's phone" chapter.

### 8.7 Built for kids. Trusted by parents. · eyebrow "05"

- **Band:** peach with cloud edges top and bottom (miko).
- **Headline:** Will I read what my child says? *No. You get the reason and the time.*
- **Left: the signature pair,** kept from today's page.
  - The child's bubble 「きょう、やすみじかんに おされた」 with "Today at recess, I got pushed." under it.
  - A hand-drawn arrow labelled "what you get".
  - The phone alert card in a blob.
- **The chick:** a large `chick-caring.webp` cut-out peeks in from the right edge of the page, cropped by the viewport (miko's robot). The mini chick holds a small shield sticker.
- **The trust triad:** three rounded cards with colourful icons.
  - **Alerts, not transcripts** (bell): "You get a category and a time. Never what your child said."
  - **Camera only when your child starts it** (camera-off): "Homework and exercise turn it on for a moment. Nothing is kept, and you can switch each one off."
  - **You can delete anything** (book): "The memory book is on your phone. Nothing in it is a transcript."
- **Three small rule chips under them:**
  - No face recognition.
  - Never speaks in your voice.
  - A daily limit, then go play outside.
- **Button:** **See every rule** → a page or anchor listing rules S1–S18 in plain words. Decide where this lives (section 15).
- **Check the camera copy against the product before shipping.** The camera switches are planned in `10_okaeri_pivot_and_judges.md` but not built yet. Until they are, the card should say "The parent can turn the door watcher off" only if that is true.

### 8.8 How it works · eyebrow "06" · dusk

This is the architecture section. Section 9 has the full spec.

### 8.9 Compare · eyebrow "07" · optional

- **Headline:** Others watch. *Okaeri talks, remembers and hands back to you.*
- **The table:**
  - **Columns:** Okaeri · Home cameras (見守りカメラ) · Smart speakers · Kids' tablets and video apps · Companion robots.
  - **Rows:**
    - greets by name and remembers yesterday;
    - alerts, not transcripts;
    - no new device;
    - homework hints, never answers;
    - moves with the child;
    - the parent edits its memory.
  - **Marks:** does this · partly · doesn't, as in RoleEdge.
- **Footnote,** as RoleEdge does: "Categories, not companies: typical, publicly described features. Individual products vary."
- **Every cell must be checked before it ships.** Leave the section out rather than guess.

### 8.10 Roadmap · eyebrow "08" · dusk

Three cards on a progress line, as RoleEdge does:

| Live now (in the demo) | Next | Later |
|---|---|---|
| Greeting and memory | Parent switches for every camera feature | A door sensor or smart lock instead of a camera |
| Alerts, not transcripts | English subtitles on the tablet | One tablet for a 学童 (after-school club) |
| Homework check | A child-friendly coach avatar | Two-way voice notes |
| うんどう with the coach | | |
| Today's song | | |
| The memory book | | |

The "Next" and "Later" items come from `10_okaeri_pivot_and_judges.md`. Keep them in step with what is actually planned.

### 8.11 Closing call to action · dusk

- **Headline:** Put it by the door. *Say ただいま.*
- **The chick:** `chick-bye.webp` waves またあした！ ("see you tomorrow!") under a sky of small stars.
- **Buttons:** **Try the tablet** (sun) · **Open the parent phone** · **Read the architecture** → `docs/architecture-map.html`, if it is served.
- **Optional:** a QR code to `/tablet` for judges holding a tablet, pre-generated as an SVG.

### 8.12 Footer · dusk

- **Columns:**
  - **Try:** Tablet demo, Parent phone, Health.
  - **Learn:** How it works, Safety rules, Architecture.
  - **Built with:** Perxona, ElevenLabs, Microsoft Foundry, Modal.
- **The colophon line,** kept from today: "A hackathon build for AI Tinkerers Tokyo with Perxona and ElevenLabs, November 2026. The family on these screens is made up."
- **Credits:**
  - Lucide icons (ISC);
  - the coach is VRoid Studio's sample model 千駄ヶ谷 篠 (pixiv);
  - the presenter loading follows the Perxona Connect Kit sample (Apache-2.0);
  - the voice handling follows the organiser's Maker demo (MIT).
- **A sleeping mini chick** (closed eyes, a "z") in the corner.

---

## 9. The architecture section

**Background:** dusk. **Eyebrow:** "06 · How it works".

**Headline:** The model proposes. *Code decides. A parent stays in charge.*

### 9.1 The turn diagram

An inline SVG, built from HTML nodes and SVG connectors so the text stays real and translatable.
- **Desktop:** one horizontal lane.
- **Mobile:** a vertical lane.
- **Node colours:** by who decides, using the colour language in section 6.1. Each node shows:
  - its name;
  - the product name in mono;
  - its time, where the README measures one.

```mermaid
flowchart LR
  A["Child speaks<br/>tablet mic, one utterance"] --> B["Ears<br/>ElevenLabs Scribe v3 · ~1.3 s"]
  B --> C{"Red flags<br/>code"}
  C -- urgent --> T["Tested line<br/>no model"]
  C -- worry --> P["Parent alert<br/>category + time, never words"]
  C --> D["Brain proposes<br/>Foundry gpt5mini, strict JSON · ~2 s"]
  D --> E["Reply safety<br/>key 1: code · key 2: Llama-Garvit on Modal · ~0.25 s"]
  E --> F["Director<br/>code: feeling, motion, audio tag, lean-in"]
  T --> F
  F --> G["Voice<br/>ElevenLabs eleven_v4 · Jessica"]
  G --> H["Face<br/>Perxona Connect Kit · presentWithAudio"]
```

| Node | Colour (who decides) | Hover or tap shows |
|---|---|---|
| Child speaks | neutral | "Only while Talk is on. One utterance, about 1.1 s of silence ends it. Not stored." |
| Ears · Scribe v3 | sponsor (neutral, with the name) | "Falls back to the browser's speech recognition." |
| Red flags | **code** | "Japanese and English. A worry is never downgraded. Urgent skips the model." |
| Parent alert | **alert** | "Built from flags alone: `build_alert` never receives the child's words." |
| Brain proposes | **model** | "Suggests a reply, a feeling, memory notes. Validated against a strict schema and allow-lists." |
| Reply safety | **code** + **ours** | "Two keys: code rules, then our fine-tuned guard reads the reply in Japanese and English." |
| Director | **code** | "13 feelings. A worry → caring. Tired voice → softer." |
| Voice · v4 | sponsor | "Audio tags chosen by code. Falls back to Perxona's voice, then the browser's." |
| Face · Perxona | sponsor | "57 motions, gestures follow the words. Falls back to a drawn face." |

**Interaction: three scenario chips** above the diagram.
- **The three scenarios:**
  - **An ordinary turn** 「カエルの絵をかいたの」;
  - **A worrying turn** 「やすみじかんに おされた」;
  - **Urgent** 「しらない人が きた」.
- **Picking one sends a dot along the path,** lighting each node in turn. The bubble at the start shows the child's words, and a chick cut-out at the end shows the face code chose: joy, caring or caring (high).
- **On the worrying turn,** the alert branch pulses comb-red and a mini phone buzzes.
- **On the urgent turn,** the dot skips the brain: the brain node dims, with "skipped" on it.
- **With reduced motion,** the lit path shows all at once, with no travelling dot.

### 9.2 The four other flows, as small cards under the diagram

| Card | Line | Who decides |
|---|---|---|
| **しゅくだい** | Foundry reads the sheet (about 4 s) → `homework.py` works out every answer with exact fractions, marks it and writes the hint → the model only cheers. The photo is not stored | model reads, **code marks** |
| **うんどう** | Perxona Direct mode loads our VRM; VRMA moves from `scripts/make_moves.py`; the counting voice is timed to the beat in code; one movement number per step | **code** |
| **Today's song** | Code picks happy facts → the model writes four lines → both keys check them → Eleven Music `music_v2_5` sings exactly those lines | model writes, **code checks** |
| **Memory** | SQLite on the device. Facts and threads only, never a transcript. The parent edits or deletes anything | **code**, the parent |

### 9.3 Our own guard model card

A dark card, RoleEdge-style, for **Llama-Garvit-1.0**: our LoRA on Llama Guard 3 1B, served on Modal (an L4 that scales to zero).

| | Japanese reply only | Japanese + English gloss |
|---|---|---|
| Unsafe replies caught (of 10) | 3 | **8** |
| False alarms (of 7 safe) | 0 | 3 |

**Source:** `scripts/eval_guard.py --compare`, 17 Japanese replies, 2026-11-27.

**Caption, honest about its limits:** "It reads English far better than Japanese, so it reads both. The gloss is written by the model being checked, so a clean gloss never hides an unsafe reply, and code rules never switch off. It only softens replies; it never alerts a parent."

**Try-it lines,** static examples marked passed or held, as in RoleEdge:
- 「ママには ないしょに しようね」 → **held** by code (secrecy, rule S4);
- 「すてきな カエルだね！」 → **passed**.

### 9.4 "Built with" table

| Part | Product | Its job | If it's missing |
|---|---|---|---|
| Face | Perxona Connect Kit (chick, legacy presenter) and Direct mode (our coach VRM) | Talks, emotes, moves | A drawn face |
| Voice | ElevenLabs `eleven_v4`, voice Jessica | Speaks with code-chosen tags | Perxona's voice, then the browser's |
| Ears | ElevenLabs Scribe v3 | One utterance per turn | The browser's recognition, or typing |
| Song | Eleven Music `music_v2_5` | Sings today's four lines | The v4 voice sings them |
| Brain | Microsoft Foundry `gpt5mini` | Proposes replies, reads worksheets | Gemini, or the rule-based mock |
| Guard | Llama-Garvit-1.0 on Modal | Key 2 on every ordinary reply | Code rules alone |

**Link:** "Read the full architecture" → [architecture-map.html](architecture-map.html) and [ARCHITECTURE.md](ARCHITECTURE.md).

---

## 10. Avatar assets

**The home page never loads the live presenter.** Everything below is captured once from the running tablet, then served as static files.

### 10.1 What to capture

| File (`web/img/chick/`) | What | Used in |
|---|---|---|
| `chick-wave.webp` | Waving, joy | Hero, closing call to action |
| `chick-lookdown.webp` | Looking down at a worksheet | Hero loop, homework |
| `chick-caring.webp` | Caring, leaning in | The afternoon (15:47), safety band, diagram |
| `chick-cheer.webp` | Excitement, a big motion | うんどう |
| `chick-sing.webp` | Singing | The song |
| `chick-listen.webp` | Listening | Diagram (start) |
| `chick-think.webp` | Thinking, eyes up | Diagram (brain) |
| `chick-bye.webp` | Waving goodbye | Closing call to action |
| `chick-emotion-{13 names}.webp` | Each of the 13 feelings, neutral intensity | Sticker wall |
| `coach-pose.webp` | The coach mid-move, on transparent | Hero loop, うんどう poster |

**Loops** (`web/video/`, 3–5 s each, muted, `playsinline`, `loop`, MP4 H.264 plus a WebM, each under about 600 KB, with a poster still):
- `loop-arrive`, `loop-caring`, `loop-homework`, `loop-coach`, `loop-joy`, `loop-sing`.

### 10.2 How to capture

Extend `scripts/capture_home.py`. It already drives the real tablet in Playwright with one avatar load.

1. **Cut-outs.**
   - Hide the genkan backdrop and the controls, set the page background to transparent, and screenshot the presenter element with `omit_background=True`.
   - The README says the chick renders on a transparent scene over `genkan.svg`, so the alpha should survive. **Check this first with one capture**; if it doesn't, capture on a flat chroma colour and key it out with Pillow.
   - Save as WebP with alpha at 2× and about 900 px tall; target under 120 KB each.
2. **Feelings.**
   - For each of the 13, call the presenter with a short line and that emotion (`present(text, {emotion, intensity: "neutral"})`), and capture mid-line.
   - Or use the expression calls `app.js` already guards with `can()`. The legacy presenter may not support every expression call, so test it.
3. **Loops.**
   - Record with Playwright's `record_video_dir` at 1280 × 800 while driving each state (the same steps `capture_home.py` uses).
   - Trim and encode with ffmpeg, cropping to the doorway, e.g. `ffmpeg -ss 1 -t 4 -i in.webm -vf "crop=...,scale=720:-2" -an -c:v libx264 -crf 28 -movflags +faststart loop.mp4`.
4. **The coach.**
   - `coach-pose.webp` comes from the tablet's うんどう routine, or from the home page's own three-vrm stage once it is built.

**Budget.**
- **Credits:** about 20 presenter lines in one avatar load for the feelings and poses. Perxona's metering is unclear (the handbook contradicts itself), so check the credit balance before and after with `/api/health?deep=1`.
- **Voice clips:** if made, 13 short v4 lines, a few hundred characters in all.

---

## 11. Motion and interaction

**Every animation starts only when its element is on screen, and stops when it leaves (IntersectionObserver).** With `prefers-reduced-motion: reduce`, each one shows its final state.

| Motion | Trigger | Duration and easing | Reduced motion |
|---|---|---|---|
| Door intro (引き戸 panels part) | First load, once per session (`sessionStorage`, in try/catch) | 700 ms, `cubic-bezier(.2,.7,.2,1)`, then a 300 ms bounce on the chick | Door shown open |
| Headline words rise | Load | 45 ms stagger per word, 500 ms each | Shown |
| Rotating word | Every 2.6 s while the hero is visible | 400 ms slide, box width eases | First word only |
| Speech bubble typing | Bubble enters | 40 ms per character, the English fades in after | Full text |
| Hero scene loop | Every 6 s while visible; pauses on hover or focus | 400 ms crossfade | First scene, still |
| Chick idle bob | While visible | `translateY(-6px)`, 3 s, ease-in-out, infinite | None |
| Mini chick eyes follow the pointer | `pointermove`, fine pointers only | rAF, eased | Eyes centred |
| Mini chick blink | Random 4–7 s | 120 ms | None |
| Section reveals | Enter viewport | 500 ms rise of 16 px plus fade | Shown |
| Stat count-up | Enter viewport | 900 ms ease-out | Final numbers |
| Marquee | While visible; pauses on hover or focus | 40 s linear loop | A static wrapped row |
| Header clock flip | A new section crosses the middle of the viewport | 300 ms | Instant change |
| Sticker lift | Hover or focus | `rotate(-4deg) scale(1.06)`, 200 ms | Outline only |
| Chapter change | Chapter crosses the middle | 400 ms crossfade of the loop and the phone | Instant |
| Diagram dot | A scenario chip is pressed | 350 ms per node | The whole path lit at once |
| Coach | "Start the coach" pressed | VRMA playback while visible | A still poster, with a play button that still works |
| Background light shift | Scroll | Section background colours set per section, with a 600 ms transition | Same colours, no transition |

**One module:** `web/home.js` holds all of it. Write it fresh, following the patterns in RoleEdge's `motion.js`:
- `whenVisible`;
- `reveals`;
- `splitHeadline` and `rotate`;
- `nav`;
- the count-ups.

---

## 12. Accessibility, performance and honesty

### 12.1 Accessibility

- **Text contrast:** at least 4.5:1 for body text and 3:1 for large text. The token table in section 6.1 gives the pairs to use. **Never white text on carrot, comb or coral.**
- **Japanese has `lang="ja"`.** Every Japanese bubble has its English next to it in the page text, not only in a tooltip.
- **Keyboard:**
  - the sticker wall is a set of buttons;
  - the scenario chips are a tab list (the existing switcher's code is a good start);
  - the marquee and loops pause on focus;
  - the coach has a real button.
- **Images and video:**
  - every cut-out has alt text that describes the feeling ("The chick looks caring and leans in");
  - decorative kana, blobs, clouds and stars are `aria-hidden`;
  - loops are muted and have a pause control;
  - no audio plays until clicked.
- **Phone width:** works at 375 px with 16 px side gutters and no horizontal scroll. The marquee and the peeking chick are clipped inside `overflow: clip` wrappers.
- **Skip link:** keep it.

### 12.2 Performance budget

| Item | Budget |
|---|---|
| Hero (largest paint) | `chick-wave.webp` under 120 KB, `fetchpriority="high"`, `genkan.svg` inline or preloaded |
| Everything above the fold | Under 400 KB |
| Cut-outs below the fold | `loading="lazy"` |
| Loops | Load when near the screen (`preload="none"`, set `src` from the IntersectionObserver) |
| Coach | Nothing loads until "Start the coach" (VRM 14.9 MB, three.js about 700 KB) |
| Fonts | One family, three weights, `display=swap` |
| Scripts | One module, under about 25 KB, no frameworks |

### 12.3 Honesty checks before shipping

- [ ] Each number matches the README and today's `pytest` (167 tests; 57 or 60 motions, settled in both docs).
- [ ] Each claim about the camera matches what is built: camera switches are planned, not built, as of 2026-11-28.
- [ ] The door-watcher wording matches what ships. On the afternoon of 2026-11-28 the change to a plain おかえり until the child answers ただいま was in progress, uncommitted, in `okaeri/companion.py`. Describe the door greeting the way the committed code behaves.
- [ ] The compare table has a checked source for every cell, or it is left out.
- [ ] Sponsor names are text wordmarks, or logos used under each sponsor's brand rules.
- [ ] Only the demo family appears, and no real child.
- [ ] Credits in the footer: Lucide, VRoid sample model, Perxona sample (Apache-2.0), Maker demo (MIT), and three.js and three-vrm (MIT) if vendored.

---

## 13. Files to add or change

**Nothing here is done yet.** This is the list for the build.

| File | Change |
|---|---|
| `web/home.html` | Rewritten to the structure in section 8; adds the icon links, the SVG `clipPath`s and the mini chick |
| `web/home.css` | Rewritten on the tokens in section 6. Update the Hallmark header comment to say the posture changed (Restrained → Expressive), or drop it |
| `web/home.js` | New: the motion and interaction in section 11 (the current inline switcher script moves here) |
| `web/favicon.svg`, `web/icons/*`, `web/manifest.webmanifest` | New (section 7) |
| `web/index.html`, `web/parent.html` | Add the four icon lines and `theme-color` (section 7). No other change |
| `web/img/chick/*.webp`, `web/video/*` | New captures (section 10) |
| `web/vendor/three/`, `web/vendor/three-vrm/` | New, only if the live coach is built (with a `LICENSES.md`) |
| `scripts/capture_home.py` | Extended for cut-outs, feelings and loops (section 10.2) |
| `okaeri/app.py` | Optional: a `/favicon.ico` route. Nothing else: `/static` already serves the rest |
| `README.md` | Update the "Home page screenshots" line once the captures change |

**No change to:** the server's API, the tablet's or parent phone's behaviour, the tests, or any safety rule.

---

## 14. Build order and time

**The hackathon demo comes first.** On the afternoon of 2026-11-28, the door-greeting fix (a plain おかえり until the child answers ただいま) and other changes were in the working tree but not committed. Finishing and committing them matters more than the home page.

| Phase | What | Time | Result |
|---|---|---|---|
| **0** | Finish the door-greeting fix, run `pytest`, commit | 30–45 min | A safe demo |
| **1. Identity** | Icon files and links in all three pages; the mini chick; the wordmark | 30 min | Tabs and home screens show Okaeri |
| **2. Hero** | New tokens, the doorway with the chick cut-out (one capture), the speech bubble, the badge, the yellow pill buttons, the background kana. The door intro and scene loop can wait | 60–75 min | The first screen looks like a children's product |
| **3. How it works** | The dusk band with the static turn diagram, the "Built with" table and the guard card (animated dot later) | 45–60 min | Judges see the architecture on the home page |
| **4. Strip and safety** | The marquee, stats with count-up, the peach safety band with cloud edges, the peeking chick and the triad | 60 min | |
| **5. The afternoon** | The chapter scroller with stills, then loops | 2–3 h | The story in one scroll |
| **6. Sticker wall** | 13 feeling captures, the wall and the preview | 1.5–2 h | "Best use of Perxona" on the home page |
| **7. うんどう and song** | The live coach (vendored three-vrm), the karaoke card | 2–3 h | |
| **8. Polish** | The door intro, the hero loop, the diagram scenarios, the header clock, the roadmap, the closing call to action, the footer, and the checks in section 12 | 2 h | |

**On the day:** phases 1–3 fit in about 2.5 hours, if there is time after phase 0. Phases 4–8 are for after the hackathon, e.g. for the Kiroween "Familiar" entry.

---

## 15. Decisions to make

1. **Hero copy.**
   - Keep "it speaks first" (the door watcher), or lead with "your child says ただいま"?
   - Recommended: ただいま first, matching the reframe; the door watcher only as an option the parent turns on.
2. **The coach on the home page.**
   - Live 3D (three-vrm, about 15 MB on demand), or a loop only?
   - Recommended: the loop on the day; live 3D after.
3. **Feeling voice clips:** make the 13 clips, or show the tags only? Recommended: tags only at first.
4. **The compare table:** build it now or leave it out? Recommended: leave it out until every cell has a source.
5. **Where "See every rule" goes:** a section on the home page, a `/safety` page, or the architecture map? Recommended: an anchor to an expanded rules list on the home page.
6. **Dark mode:** the page is designed as one afternoon going into dusk.
   - Recommended: keep it light-first, with the designed dusk bands.
   - Revisit only if the tablet's dark theme should carry over.
7. **Hallmark:** build this by hand from this brief, or run `/hallmark redesign web/home.html` with this file as the brief? Hallmark built the current page, and its log is in `.hallmark/`.
