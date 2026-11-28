// The family passcode, asked once per device (rule A10).
//
// The server answers a right passcode with an HttpOnly cookie that lasts 30 days, so the passcode itself is never
// kept in the browser. A tablet gets tablet access (it can talk, but can't open the memory book); a phone gets
// parent access. With no passcode set on the server, only the computer it runs on is answered.

const ASK = {
  tablet: "A parent types this once to set up the tablet. It can't open the memory book.",
  parent: "Enter the family passcode to see alerts and the memory book on this phone.",
};

export async function ensureLogin(role) {
  let r;
  try {
    r = await fetch(`/api/whoami?role=${role}`);
  } catch {
    return; // offline: the page shows its own connection errors
  }
  if (r.ok) return;
  const { detail = "", demo_passcode: demoPasscode = "" } = await r.json().catch(() => ({}));
  const noPasscode = detail.includes("OKAERI_PASSCODE");

  return new Promise((resolve) => {
    const form = document.createElement("form");
    form.className = "login";
    form.innerHTML = `
      <div class="login-card" role="dialog" aria-modal="true" aria-labelledby="login-title">
        <h2 id="login-title">Family passcode</h2>
        <p class="hint"></p>
        <label for="login-pass">Passcode</label>
        <input id="login-pass" type="password" autocomplete="current-password" required>
        <button type="submit">Unlock this device</button>
        <p class="login-error" role="alert"></p>
      </div>`;
    const input = form.querySelector("input");
    const button = form.querySelector("button");
    const error = form.querySelector(".login-error");
    form.querySelector(".hint").textContent = noPasscode ? detail : ASK[role];
    input.disabled = button.disabled = noPasscode;
    if (demoPasscode) {   // a public demo with a made-up family: the passcode is shown and filled in
      const note = Object.assign(document.createElement("p"), { className: "demo-pass" });
      note.innerHTML = `This is a demo with a made-up family. The demo passcode is <b></b>: it's filled in, just press Unlock.`;
      note.querySelector("b").textContent = demoPasscode;
      form.querySelector(".hint").after(note);
      input.type = "text";
      input.value = demoPasscode;
    }

    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      button.disabled = true;
      error.textContent = "";
      const res = await fetch("/api/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ passcode: input.value, role }),
      }).catch(() => null);
      button.disabled = false;
      if (res?.ok) {
        form.remove();
        return resolve();
      }
      const data = res ? await res.json().catch(() => ({})) : {};
      error.textContent = data.detail || "Okaeri didn't answer. Check the connection and try again.";
      input.select();
    });
    document.body.append(form);
    if (!noPasscode) input.focus();
  });
}
