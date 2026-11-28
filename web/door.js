// The door watcher, and the movement meter for うんどう.
//
// Everything happens on the tablet. Five times a second a 64×48 grey copy of the camera frame is compared with the
// previous one, in memory; nothing is stored or sent. It cannot tell who is there (no face recognition, rule S11):
// it only measures how much moved. The door watcher turns the camera off as soon as someone is seen; the meter turns
// it off when exercise time ends.

const W = 64, H = 48;
const PIXEL_CHANGE = 28;   // grey levels a pixel must change by to count as moved
const WARM_UP_MS = 2000;   // cameras adjust their exposure for a moment after starting

export const supported = () => !!navigator.mediaDevices?.getUserMedia;

// Start the camera and call onLevel(share of pixels that moved) five times a second. Returns stop().
async function sample(onLevel) {
  const stream = await navigator.mediaDevices.getUserMedia({ video: { width: 320, height: 240 }, audio: false });
  const video = Object.assign(document.createElement("video"), { muted: true, playsInline: true, srcObject: stream });
  await video.play();
  const canvas = Object.assign(document.createElement("canvas"), { width: W, height: H });
  const ctx = canvas.getContext("2d", { willReadFrequently: true });
  const started = performance.now();
  let prev = null;
  const timer = setInterval(() => {
    ctx.drawImage(video, 0, 0, W, H);
    const px = ctx.getImageData(0, 0, W, H).data;
    const grey = new Float32Array(W * H);
    let mean = 0;
    for (let i = 0; i < grey.length; i++) {
      grey[i] = 0.299 * px[i * 4] + 0.587 * px[i * 4 + 1] + 0.114 * px[i * 4 + 2];
      mean += grey[i];
    }
    mean /= grey.length;
    // Compare shapes, not brightness: each frame minus its own mean, so a light switching on is not a person.
    for (let i = 0; i < grey.length; i++) grey[i] -= mean;
    if (prev) {
      let moved = 0;
      for (let i = 0; i < grey.length; i++) if (Math.abs(grey[i] - prev[i]) > PIXEL_CHANGE) moved++;
      onLevel(moved / grey.length, performance.now() - started > WARM_UP_MS);
    }
    prev = grey;
  }, 200);
  return () => { clearInterval(timer); stream.getTracks().forEach((t) => t.stop()); };
}

/**
 * Watch until something moves, then call onMotion() once and stop.
 * threshold: the share of pixels that must move; frames: how many of the last five samples must be over it.
 * Returns a function that stops watching.
 */
export async function watch({ onMotion, onLevel, threshold = 0.07, frames = 3 } = {}) {
  let recent = [];
  let done = false;
  const stop = await sample((level, warm) => {
    if (done) return;
    onLevel?.(level);
    recent = [...recent.slice(-4), level > threshold];
    if (warm && recent.filter(Boolean).length >= frames) {
      done = true;
      stop();
      onMotion?.();
    }
  });
  return () => { done = true; stop(); };
}

/** Measure movement until stopped: onLevel(share, at) with performance.now() times. Returns stop(). */
export async function meter({ onLevel }) {
  return sample((level, warm) => warm && onLevel(level, performance.now()));
}
