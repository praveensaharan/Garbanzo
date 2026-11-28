// The home page's motion and interaction (docs/HOME_REDESIGN.md, section 11). Plain ES module, no build step, no
// calls to /api and never the live Perxona presenter: everything the chick does here is pre-captured or local.
// Each animation starts only while its part of the page is on screen; with reduced motion, every part is shown at its
// final state.

const $ = (s, root = document) => root.querySelector(s);
const $$ = (s, root = document) => [...root.querySelectorAll(s)];
const reduce = matchMedia("(prefers-reduced-motion: reduce)");
const fine = matchMedia("(hover: hover) and (pointer: fine)");
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
if (reduce.matches) document.documentElement.classList.add("reduce");

/** Run fn(visible) whenever el enters or leaves the screen. */
function whenVisible(el, fn, margin = "0px") {
  if (!el) return;
  new IntersectionObserver(([e]) => fn(e.isIntersecting), { rootMargin: margin }).observe(el);
}

// ───────────────────────────────────────────────────── images: fall back gracefully
const CHICK_FALLBACK = "/static/img/chick/chick-wave.webp";
function guardImages() {
  for (const img of $$("img")) {
    const onErr = () => {
      const next = img.dataset.fallback || (img.src.includes("/img/chick/") && !img.src.endsWith(CHICK_FALLBACK) ? CHICK_FALLBACK : "");
      if (next && !img.dataset.triedFallback) {
        img.dataset.triedFallback = "1";
        if (next.endsWith(".webp") && next.includes("tablet-")) img.classList.add("fallback");
        img.src = next;
      } else {
        img.style.visibility = "hidden";
      }
    };
    if (img.complete && img.naturalWidth === 0 && img.getAttribute("src")) onErr();
    else img.addEventListener("error", onErr);
  }
}

// ───────────────────────────────────────────────────── header: shadow, colour and clock
function header() {
  const top = $("#top");
  const clock = $("#clock");
  const onScroll = () => top.classList.toggle("scrolled", scrollY > 8);
  addEventListener("scroll", onScroll, { passive: true });
  onScroll();

  // The section (or afternoon chapter) crossing the middle of the screen sets the header's colour and the clock.
  let shown = clock.textContent;
  const setClock = (t) => {
    if (!t || t === shown) return;
    shown = t;
    if (reduce.matches) { clock.textContent = t; return; }
    clock.classList.remove("flip");
    void clock.offsetWidth;
    clock.classList.add("flip");
    setTimeout(() => { clock.textContent = t; }, 150);
  };
  const io = new IntersectionObserver((entries) => {
    for (const e of entries) {
      if (!e.isIntersecting) continue;
      const el = e.target;
      if (el.dataset.theme) top.dataset.theme = el.dataset.theme;
      if (el.dataset.time) setClock(el.dataset.time);
    }
  }, { rootMargin: "-45% 0px -54% 0px" });
  $$("main > section, footer, .ch").forEach((el) => io.observe(el));
}

// ───────────────────────────────────────────────────── the headline: words rise, one word rotates
function splitHeadline() {
  const h = $("[data-split]");
  if (!h) return;
  h.setAttribute("aria-label", h.textContent.replace(/\s+/g, " ").trim());
  let k = 0;
  const walk = (node) => {
    for (const child of [...node.childNodes]) {
      if (child.nodeType === 3) {
        const frag = document.createDocumentFragment();
        for (const part of child.textContent.split(/(\s+)/)) {
          if (!part) continue;
          if (/^\s+$/.test(part)) { frag.append(part); continue; }
          const w = document.createElement("span");
          w.className = "w"; w.textContent = part; w.style.setProperty("--d", `${(k++ * 0.055).toFixed(3)}s`);
          frag.append(w);
        }
        child.replaceWith(frag);
      } else if (child.classList?.contains("rot") || child.classList?.contains("ja-hi")) {
        child.classList.add("w"); child.style.setProperty("--d", `${(k++ * 0.055).toFixed(3)}s`);
      } else if (child.nodeType === 1) {
        walk(child);
      }
    }
  };
  walk(h);
  $$(".w", h).forEach((w) => w.setAttribute("aria-hidden", "true"));
  requestAnimationFrame(() => requestAnimationFrame(() => h.classList.add("in")));
  rotate($(".rot", h));
}

function rotate(box) {
  if (!box || reduce.matches) return;
  const words = box.dataset.words.split("|");
  let i = 0, visible = true;
  whenVisible(box, (v) => { visible = v; });
  const measure = (text) => {
    const probe = Object.assign(document.createElement("span"), { textContent: text });
    probe.style.cssText = "position:absolute;visibility:hidden;white-space:nowrap";
    box.parentElement.append(probe);
    const w = probe.getBoundingClientRect().width;
    probe.remove();
    return w;
  };
  box.style.width = `${measure(words[0])}px`;
  addEventListener("resize", () => { box.style.width = `${measure(words[i])}px`; });
  setInterval(async () => {
    if (!visible || document.hidden) return;
    const cur = $(".rot-w", box);
    i = (i + 1) % words.length;
    cur.classList.add("out");
    box.style.width = `${measure(words[i])}px`;
    await wait(360);
    cur.textContent = words[i];
    cur.classList.remove("out");
    cur.classList.add("in");
    await wait(460);
    cur.classList.remove("in");
  }, 2800);
}

// ───────────────────────────────────────────────────── hero: door, video, scenes, bubble, floats
const HERO = {
  home: { say: "おかえり、ハナちゃん！", en: "Welcome home, Hana!", f1: ["Parent phone", "Home at 15:40"], f2: ["ElevenLabs v4", "[happy]"] },
  homework: { say: "9もん中 6もん せいかい！", en: "6 of 9 right! Here's a hint, not the answer.", f1: ["Homework · 16:05", "6 of 9 right, a hint each"], f2: ["Code marks it", "the model never sees an answer"] },
  undou: { say: "いっしょに うごこう！", en: "Let's move together!", f1: ["うんどう · 16:30", "3 moves, counted on the tablet"], f2: ["Counted on the tablet", "no picture leaves it"] },
};
function hero() {
  const stage = $("[data-hero]");
  if (!stage) return;
  const arch = $("#hero-arch"), video = $("#hero-video"), doors = $(".doors", arch);
  const say = $("#hero-say"), en = $("#hero-say-en"), f1 = $("#hero-f1"), f2 = $("#hero-f2");
  const chips = $$(".scene-chips button", stage);
  let scene = "home", videoOK = false, visible = true, typing = 0;

  // The door: opens once per visit (sessionStorage may be unavailable: then it just opens).
  let seen = false;
  try { seen = sessionStorage.getItem("okaeri-door") === "1"; sessionStorage.setItem("okaeri-door", "1"); } catch {}
  if (reduce.matches || seen) doors?.remove();
  else setTimeout(() => doors?.classList.add("open"), 350);

  // The video loop of the real chick, when it is there and can play; the cut-out stills otherwise.
  const useVideo = () => arch.classList.toggle("has-video", videoOK && scene === "home");
  video?.addEventListener("canplay", () => { videoOK = true; useVideo(); if (visible && !reduce.matches) video.play().catch(() => {}); }, { once: true });
  video?.addEventListener("error", () => { videoOK = false; useVideo(); }, true);
  if (video && !reduce.matches) video.preload = "auto";
  if (video && reduce.matches) video.removeAttribute("autoplay");

  const type = async (text) => {
    const run = ++typing;
    if (reduce.matches) { say.textContent = text; return; }
    say.textContent = "";
    for (const ch of text) {
      if (run !== typing) return;
      say.textContent += ch;
      await wait(55);
    }
  };
  const show = (name, focus = false) => {
    scene = name;
    $$(".arch-scene", arch).forEach((s) => s.classList.toggle("on", s.dataset.scene === name));
    chips.forEach((c) => { const on = c.dataset.go === name; c.setAttribute("aria-selected", String(on)); c.tabIndex = on ? 0 : -1; if (on && focus) c.focus(); });
    useVideo();
    const d = HERO[name];
    type(d.say); en.textContent = d.en;
    for (const [el, [b, s]] of [[f1, d.f1], [f2, d.f2]]) {
      el.classList.add("swap");
      setTimeout(() => { $("b", el).textContent = b; $("small", el).textContent = s; el.classList.remove("swap"); }, reduce.matches ? 0 : 250);
    }
  };
  show("home");

  let paused = false, timer = 0;
  const order = Object.keys(HERO);
  const next = () => { if (!paused && visible && !document.hidden) show(order[(order.indexOf(scene) + 1) % order.length]); };
  const start = () => { clearInterval(timer); if (!reduce.matches) timer = setInterval(next, 6500); };
  chips.forEach((c, i) => {
    c.addEventListener("click", () => { show(c.dataset.go); start(); });
    c.addEventListener("keydown", (e) => {
      const step = { ArrowRight: 1, ArrowLeft: -1 }[e.key];
      if (step) { e.preventDefault(); show(chips[(i + step + chips.length) % chips.length].dataset.go, true); start(); }
    });
  });
  stage.addEventListener("pointerenter", () => { paused = true; });
  stage.addEventListener("pointerleave", () => { paused = false; });
  stage.addEventListener("focusin", () => { paused = true; });
  stage.addEventListener("focusout", () => { paused = false; });
  whenVisible(stage, (v) => {
    visible = v;
    if (!video || !videoOK || reduce.matches) return;
    if (v) video.play().catch(() => {}); else video.pause();
  });
  start();
}

// ───────────────────────────────────────────────────── reveals, count-ups, the marquee
function reveals() {
  const io = new IntersectionObserver((entries) => {
    for (const e of entries) if (e.isIntersecting) { e.target.classList.add("in"); io.unobserve(e.target); }
  }, { rootMargin: "0px 0px -10% 0px" });
  $$("[data-reveal]").forEach((el) => io.observe(el));
}
function counters() {
  for (const el of $$("[data-count]")) {
    const end = Number(el.dataset.count);
    if (reduce.matches || !end) continue;
    el.textContent = "0";
    let done = false;
    whenVisible(el, (v) => {
      if (!v || done) return;
      done = true;
      const t0 = performance.now(), dur = 1000;
      const step = (t) => {
        const p = Math.min(1, (t - t0) / dur);
        el.textContent = String(Math.round(end * (1 - (1 - p) ** 3)));
        if (p < 1) requestAnimationFrame(step);
      };
      requestAnimationFrame(step);
    });
  }
  const track = $(".marquee-track");
  whenVisible($(".marquee"), (v) => { if (track) track.style.animationPlayState = v ? "" : "paused"; });
}

// ───────────────────────────────────────────────────── 01 the 13 feelings
// From okaeri/director.py: the audio tag code pairs with each feeling, and when code chooses it.
const BIG = "Softened to caring if the child sounds tired or frowns.";
const FEELINGS = [
  ["caring", "[warmly]", "Always, when a child says something worrying. The camera leans in first, and the voice goes warm.", "#ffe9dc"],
  ["joy", "[happy]", `The everyday feeling, and the default when the model suggests one we don't allow. ${BIG}`, "#fff3d6"],
  ["excitement", "[excited]", `When there's news to share: a race won, a drawing finished. ${BIG}`, "#ffe1a8"],
  ["admiration", "[impressed]", `When the child did something hard. ${BIG}`, "#cdebc4"],
  ["gratitude", "[happy]", `When the child tells it something, or helps. ${BIG}`, "#e4ddff"],
  ["curiosity", "[curious]", "When it wants to hear more about a story.", "#bfe0ff"],
  ["surprise", "[surprised]", `When something unexpected happens. ${BIG}`, "#ffd6e0"],
  ["realization", "[excited]", `When a sum clicks: "oh, I see!". ${BIG}`, "#fff3d6"],
  ["embarrassment", "[sheepishly]", "When it didn't catch what the child said.", "#ffe9dc"],
  ["confusion", "[confused]", "When a worksheet photo is too dark to read.", "#e4ddff"],
  ["sadness", "[sad]", "When a pet is ill or a friend moved away. The camera leans in too.", "#bfe0ff"],
  ["disappointment", "[sighs]", "Gently, when rain stopped the game outside.", "#cdebc4"],
  ["annoyance", "[playfully]", "Only ever playful: teasing about a forgotten lunchbox.", "#ffd6e0"],
];
function feelings() {
  const box = $(".stickers");
  if (!box) return;
  const img = $("#feel-img"), name = $("#feel-name"), tag = $("#feel-tag"), when = $("#feel-when"), blob = $(".feel-blob");
  const pick = (i) => {
    const [n, t, w, bg] = FEELINGS[i];
    $$(".sticker", box).forEach((s, k) => s.setAttribute("aria-pressed", String(k === i)));
    img.classList.add("swap");
    setTimeout(() => {
      img.src = `/static/img/chick/chick-emotion-${n}.webp`;
      img.alt = `The chick shows ${n}`;
      img.onload = () => img.classList.remove("swap");
      setTimeout(() => img.classList.remove("swap"), 400);
    }, reduce.matches ? 0 : 160);
    name.textContent = n; tag.textContent = t; when.textContent = w; blob.style.background = bg;
  };
  FEELINGS.forEach(([n, t, , bg], i) => {
    const b = document.createElement("button");
    b.type = "button"; b.className = "sticker"; b.setAttribute("aria-pressed", String(i === 0));
    b.innerHTML = `<span class="st-face" style="--bg:${bg}"><img src="/static/img/chick/chick-emotion-${n}.webp" alt="" loading="lazy"></span><b>${n}</b><code>${t}</code>`;
    b.addEventListener("click", () => pick(i));
    b.addEventListener("mouseenter", () => { if (fine.matches) pick(i); });
    box.append(b);
  });
  const note = document.createElement("p");
  note.className = "st-note";
  note.innerHTML = "<b>Only these 13.</b>Any other feeling the model suggests becomes joy, in code.";
  box.append(note);
  guardImages();
}

// ───────────────────────────────────────────────────── 02 the afternoon: pinned tablet and phone
function afternoon() {
  const chapters = $$(".ch");
  const scenes = $$(".pin .scene");
  const cards = $$(".ph-screen .note-card");
  if (!chapters.length) return;
  // Phones and narrow screens get each chapter's scene and phone card inline, under its text.
  chapters.forEach((ch, i) => {
    const v = document.createElement("div");
    v.className = "ch-visual";
    v.setAttribute("aria-hidden", "true");
    const screen = document.createElement("div");
    screen.className = "tab-screen";
    if (scenes[i]) { const s = scenes[i].cloneNode(true); s.classList.add("on"); screen.append(s); }
    v.append(screen);
    if (cards[i]) { const c = cards[i].cloneNode(true); c.classList.remove("on", "was"); v.append(c); }
    ch.append(v);
    const vid = v.querySelector("video");
    if (vid) whenVisible(v, (on) => { if (on && !reduce.matches && v.offsetParent) vid.play().catch(() => {}); else vid.pause(); });
  });
  for (const vid of $$(".scene-video")) {
    if (reduce.matches) continue;
    vid.addEventListener("playing", () => vid.classList.add("ready"), { once: true });
  }
  // Recorded loops play only while their scene is shown, and never with reduced motion. A loop that can't load
  // stays invisible, so the cut-out under it shows instead.
  const syncVideos = () => {
    for (const v of $$(".pin .scene-video")) {
      const on = v.closest(".scene")?.classList.contains("on") && !reduce.matches;
      if (on) v.play().catch(() => {}); else v.pause();
    }
  };
  const show = (i) => {
    chapters.forEach((c, k) => c.classList.toggle("on", k === i));
    scenes.forEach((s, k) => s.classList.toggle("on", k === i));
    cards.forEach((c, k) => { c.classList.toggle("on", k === i); c.classList.toggle("was", k === i - 1); });
    syncVideos();
  };
  show(0);
  const io = new IntersectionObserver((entries) => {
    for (const e of entries) if (e.isIntersecting) show(Number(e.target.dataset.i));
  }, { rootMargin: "-45% 0px -50% 0px" });
  chapters.forEach((c) => io.observe(c));
}

// ───────────────────────────────────────────────────── 03 うんどう: the live 3D coach
const COUNT = ["いち", "に", "さん", "し", "ご", "ろく", "しち", "はち"];
async function undou() {
  const stage = $("#coach-stage"), go = $("#coach-go"), load = $("#coach-load"), loadT = $("#coach-load-t");
  const count = $("#coach-count"), sayEl = $("#coach-say"), chipsBox = $(".moves");
  if (!stage) return;
  let steps = [];
  try { steps = (await (await fetch("/static/motions/moves.json")).json()).steps || []; } catch {}
  const order = ["nobi", "yoko", "dance", "hiza", "ashibumi"];
  steps.sort((a, b) => order.indexOf(a.id) - order.indexOf(b.id));
  let coach = null, current = null, counter = 0, visible = true;

  const runCount = (step) => {
    clearInterval(counter);
    if (reduce.matches) { count.textContent = ""; return; }
    let n = 0;
    const per = (step.duration_ms || 4800) / (step.counts || 8);
    const tick = () => {
      if (!visible) return;
      count.textContent = COUNT[n % COUNT.length];
      count.classList.remove("pop"); void count.offsetWidth; count.classList.add("pop");
      n++;
    };
    tick();
    counter = setInterval(tick, per);
  };
  const choose = async (step) => {
    current = step;
    $$(".move-chip", chipsBox).forEach((c) => c.setAttribute("aria-pressed", String(c.dataset.id === step.id)));
    sayEl.textContent = step.say || "";
    if (!coach) return;
    try { await coach.play(step.file); runCount(step); } catch (err) { console.warn("coach move", err); }
  };
  for (const step of steps) {
    const b = document.createElement("button");
    b.type = "button"; b.className = "move-chip"; b.dataset.id = step.id; b.setAttribute("aria-pressed", "false");
    b.innerHTML = `<b lang="ja">${step.name}</b><small>${step.en}</small>`;
    b.addEventListener("click", async () => { if (!coach) await start(); choose(step); });
    chipsBox.append(b);
  }
  if (steps[0]) { chipsBox.firstElementChild.setAttribute("aria-pressed", "true"); current = steps[0]; }

  let starting = null;
  const start = () => starting ??= (async () => {
    go.hidden = true; load.hidden = false;
    try {
      const { createCoach } = await import("./coach3d.js");
      coach = await createCoach(stage, { onProgress: (p) => { loadT.textContent = `Loading the coach… ${Math.round(p * 100)}%`; } });
      stage.classList.add("live");
      load.hidden = true;
      whenVisible(stage, (v) => { visible = v; coach.setVisible(v); });
      await choose(current || steps[0]);
    } catch (err) {
      console.warn("coach", err);
      loadT.textContent = "The 3D coach needs WebGL. Try it on the tablet demo.";
      $(".ring", load)?.remove();
    }
  })();
  go.addEventListener("click", start);
}

// ───────────────────────────────────────────────────── 04 today's song: a music box plays the example
// The app sings with Eleven Music; the home page makes no paid call, so a tiny WebAudio music box plays the tune.
const TUNE = [ // one line each: [semitones from C5, beats]
  [[4, 1], [4, 1], [7, 1], [7, 1], [9, 1], [7, 1], [4, 2]],
  [[2, 1], [2, 1], [4, 1], [7, 1], [4, 1], [2, 1], [0, 2]],
  [[4, 1], [7, 1], [9, 1], [12, 1], [9, 1], [7, 1], [4, 2]],
  [[2, 1], [4, 1], [7, 1], [4, 1], [2, 1], [-1, 1], [0, 2]],
];
function song() {
  const btn = $("#kara-play"), lines = $$(".kara-lines li");
  if (!btn) return;
  let ctx = null, playing = false, timers = [];
  const icon = (name) => { $("use", btn).setAttribute("href", `#i-${name}`); };
  const stop = () => {
    playing = false; timers.forEach(clearTimeout); timers = [];
    lines.forEach((l) => l.classList.remove("on")); icon("play"); btn.setAttribute("aria-label", "Play the example song");
  };
  const note = (t, semi, len) => {
    const f = 523.25 * 2 ** (semi / 12);
    for (const [mult, gain, type] of [[1, 0.22, "triangle"], [2, 0.06, "sine"], [4.01, 0.02, "sine"]]) {
      const o = ctx.createOscillator(), g = ctx.createGain();
      o.type = type; o.frequency.value = f * mult;
      g.gain.setValueAtTime(0, t); g.gain.linearRampToValueAtTime(gain, t + 0.01);
      g.gain.exponentialRampToValueAtTime(0.0001, t + Math.max(0.5, len * 1.6));
      o.connect(g).connect(ctx.destination); o.start(t); o.stop(t + len * 1.8 + 0.1);
    }
  };
  btn.addEventListener("click", () => {
    if (playing) { stop(); return; }
    try { ctx ??= new (window.AudioContext || window.webkitAudioContext)(); } catch { ctx = null; }
    playing = true; icon("pause"); btn.setAttribute("aria-label", "Stop the song");
    const beat = 0.36;
    let t = (ctx?.currentTime ?? 0) + 0.08, offset = 0;
    TUNE.forEach((line, li) => {
      timers.push(setTimeout(() => lines.forEach((l, k) => l.classList.toggle("on", k === li)), offset * 1000));
      for (const [semi, beats] of line) {
        if (ctx) note(t, semi, beats * beat);
        t += beats * beat; offset += beats * beat;
      }
      t += beat * 0.5; offset += beat * 0.5;
    });
    timers.push(setTimeout(stop, offset * 1000 + 600));
  });
}

// ───────────────────────────────────────────────────── 06 how it works: send a turn through
const RUNS = {
  ordinary: {
    path: ["in", "ears", "flags", "brain", "keys", "director", "out"], skip: [],
    face: "joy", title: "An ordinary turn",
    text: "No flag. The brain suggests joy and code allows it: the voice gets [happy], the face gets joy, and the frog goes in the memory book.",
  },
  worry: {
    path: ["in", "ears", "flags", "alert", "brain", "keys", "director", "out"], skip: [],
    face: "caring", title: "A worry",
    text: "Code finds a flag first and alerts the parent: a category and a time, never the words. Whatever the brain suggested, the director picks caring, and the camera leans in.",
  },
  urgent: {
    path: ["in", "ears", "flags", "alert", "tested", "director", "out"], skip: ["brain", "keys"],
    face: "caring", title: "Urgent",
    text: "A stranger at the door skips the model entirely. A fixed, tested line tells the child what to do, the parent is alerted at once, and the face is caring.",
  },
};
function how() {
  const lane = $("#lane");
  if (!lane) return;
  const tabs = $$(".flow-tabs button");
  const face = $("#flow-face"), title = $("#flow-title"), text = $("#flow-text");
  const node = (n) => $(`[data-n="${n}"]`, lane);
  let run = 0;
  const go = async (name) => {
    const r = RUNS[name], me = ++run;
    tabs.forEach((t) => { const on = t.dataset.run === name; t.setAttribute("aria-selected", String(on)); t.tabIndex = on ? 0 : -1; });
    $$(".node", lane).forEach((n) => n.classList.remove("lit", "skip"));
    r.skip.forEach((n) => node(n)?.classList.add("skip"));
    title.textContent = r.title; text.textContent = r.text;
    face.src = `/static/img/chick/chick-emotion-${r.face}.webp`;
    if (reduce.matches) { r.path.forEach((n) => node(n)?.classList.add("lit")); return; }
    for (const n of r.path) {
      if (me !== run) return;
      node(n)?.classList.add("lit");
      await wait(n === "alert" ? 700 : 380);
    }
  };
  tabs.forEach((t, i) => {
    t.addEventListener("click", () => go(t.dataset.run));
    t.addEventListener("keydown", (e) => {
      const step = { ArrowRight: 1, ArrowLeft: -1 }[e.key];
      if (step) { e.preventDefault(); const nx = tabs[(i + step + tabs.length) % tabs.length]; nx.focus(); go(nx.dataset.run); }
    });
  });
  let started = false;
  whenVisible(lane, (v) => { if (v && !started) { started = true; go("ordinary"); } }, "0px 0px -20% 0px");
}

// ───────────────────────────────────────────────────── the chick peeking in, the mini chick's eyes
function peek() {
  const p = $(".peek");
  if (p) whenVisible($("#safety"), (v) => { if (v) p.classList.add("in"); }, "0px 0px -25% 0px");
}
function miniChicks() {
  const minis = $$(".mini");
  if (reduce.matches) return;
  const blink = () => {
    minis.forEach((m) => { m.classList.add("blink"); setTimeout(() => m.classList.remove("blink"), 140); });
    setTimeout(blink, 3500 + Math.random() * 3500);
  };
  setTimeout(blink, 2000);
  if (!fine.matches) return;
  let raf = 0, px = 0, py = 0;
  addEventListener("pointermove", (e) => {
    px = e.clientX; py = e.clientY;
    if (raf) return;
    raf = requestAnimationFrame(() => {
      raf = 0;
      for (const m of minis) {
        const r = m.getBoundingClientRect();
        if (r.bottom < 0 || r.top > innerHeight) continue;
        const dx = px - (r.left + r.width / 2), dy = py - (r.top + r.height / 2);
        const d = Math.hypot(dx, dy) || 1, k = Math.min(1, d / 240) * 2.2;
        $$(".eye", m).forEach((eye) => { eye.style.transform = `translate(${(dx / d) * k}px, ${(dy / d) * k}px)`; });
      }
    });
  }, { passive: true });
}

// ───────────────────────────────────────────────────── start
guardImages();
header();
splitHeadline();
hero();
reveals();
counters();
feelings();
afternoon();
undou();
song();
how();
peek();
miniChicks();
