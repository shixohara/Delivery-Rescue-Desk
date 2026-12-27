// Log out when nobody uses the desk. All open tabs share one clock, so working in one tab
// keeps the others logged in. The server checks the same limit by itself.
(() => {
  const { idleMinutes, csrf } = document.body.dataset;
  const limit = Number(idleMinutes) * 60_000;
  const warning = document.getElementById("idle");
  const KEY = "desk-last-active";
  let last = Date.now();
  let told = Date.now(); // opening the page already told the server
  let leaving = false;

  const save = () => { try { localStorage.setItem(KEY, String(last)); } catch { /* private mode */ } };
  const lastActive = () => {
    try { return Math.max(last, Number(localStorage.getItem(KEY)) || 0); } catch { return last; }
  };
  const post = (url) =>
    fetch(url, { method: "POST", headers: { "X-CSRF-Token": csrf }, redirect: "manual" });

  const active = () => {
    last = Date.now();
    save();
    warning.hidden = true;
    if (last - told < 20_000) return;
    told = last;
    post("/console/stay").catch(() => (told = 0)); // offline: tell the server on the next key press
  };

  const check = async () => {
    const idle = Date.now() - lastActive();
    if (idle >= limit && !leaving) {
      leaving = true;
      window.top.deskLeaving = true; // a half-written message must not keep the page open
      try { await post("/logout"); } catch { /* the server ends it anyway */ }
      location.href = "/login?why=idle";
      return;
    }
    warning.hidden = idle < limit - 60_000;
  };

  save();
  // While the warning shows, only its button counts, so a stray touch doesn't hide it unread.
  for (const kind of ["keydown", "pointerdown"]) {
    document.addEventListener(kind, () => warning.hidden && active(), { passive: true });
  }
  warning.querySelector("button").addEventListener("click", active);
  document.addEventListener("visibilitychange", () => document.hidden || check());
  setInterval(check, 1000);
})();
