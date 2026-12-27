// Chat windows: several chats open at once on top of the console, like a messenger.
// Each window is our own chat page in a frame, so every rule and check stays the same.
(() => {
  const dock = document.getElementById("dock");
  const problem = document.getElementById("problem");
  const KEY = "desk-windows";
  const LARGE = 396; // widths in console.css, plus the gap
  const SMALL = 252;
  // One large window and as many small ones as the screen has room for, four at most.
  const max = () => Math.min(4, Math.max(1, 1 + Math.floor((innerWidth - 32 - LARGE) / SMALL)));
  let open = [];
  try { open = JSON.parse(sessionStorage.getItem(KEY)) || []; } catch { /* start empty */ }

  const save = () => { try { sessionStorage.setItem(KEY, JSON.stringify(open)); } catch { /* private mode */ } };
  const url = (id) => `/console/c/${encodeURIComponent(id)}/window`;
  const find = (id) => [...dock.children].find((w) => w.dataset.id === id);
  const fits = () => open.reduce((sum, w) => sum + (w.small ? SMALL : LARGE), 0) <= innerWidth - 32;

  function control(label, text, act) {
    const b = document.createElement("button");
    b.type = "button";
    b.textContent = text;
    b.title = label;
    b.setAttribute("aria-label", label);
    b.addEventListener("click", act);
    return b;
  }

  // Only as many as fit stay large. The one opened or used last always does.
  function arrange(keep) {
    for (const w of open) {
      if (fits()) break;
      if (w.id !== keep) w.small = true;
    }
    for (const w of open) {
      const box = find(w.id);
      box.classList.toggle("is-small", Boolean(w.small));
      if (!w.small) box.classList.remove("has-news");
      box.querySelector(".dock-title").setAttribute("aria-expanded", String(!w.small));
    }
    document.body.classList.toggle("has-dock", open.length > 0);
    save();
  }

  function toggle(w) {
    w.small = !w.small;
    arrange(w.id);
  }

  function unsent(box) {
    try { return box.querySelector("iframe").contentDocument.getElementById("staff-text")?.value.trim(); }
    catch { return ""; }
  }

  function close(w) {
    const box = find(w.id);
    if (unsent(box) && !confirm("Your message is not sent yet. Close this window?")) return false;
    box.remove();
    open = open.filter((x) => x !== w);
    arrange();
    return true;
  }

  function build(w) {
    const box = document.createElement("section");
    box.className = "dock-window";
    box.dataset.id = w.id;
    box.setAttribute("aria-label", `Chat ${w.awb}`);
    const bar = document.createElement("header");
    const title = control("Make smaller or larger", "", () => toggle(w));
    title.className = "dock-title";
    title.setAttribute("aria-label", `${w.title}, ${w.awb}`);
    const name = document.createElement("strong");
    name.textContent = w.title; // textContent: brand and city come from the courier's data
    const awb = document.createElement("span");
    awb.textContent = w.awb;
    title.append(name, awb);
    bar.append(
      title,
      control("Open in its own browser window", "\u2197", () => {
        if (close(w)) window.open(url(w.id), `chat-${w.id}`, "popup,width=480,height=780");
      }),
      control("Close window", "\u00d7", () => close(w)),
    );
    const frame = document.createElement("iframe");
    frame.src = url(w.id);
    frame.title = `Chat ${w.awb}`;
    box.append(bar, frame);
    dock.append(box);
  }

  document.addEventListener("click", (e) => {
    const button = e.target.closest("[data-window]");
    if (!button) return;
    const { window: id, title, awb } = button.dataset;
    let w = open.find((x) => x.id === id);
    if (!w && open.length >= max()) {
      problem.textContent = `No room for another chat window (${open.length} open). Close one first.`;
      problem.hidden = false;
      return;
    }
    if (!w) {
      w = { id, title, awb };
      open.push(w);
      build(w);
    }
    w.small = false;
    arrange(id);
    if ("leave" in button.dataset) return void (location.href = "/console");
    find(id).querySelector(".dock-title").focus();
  });

  // A small window lights up when its customer writes.
  addEventListener("message", (e) => {
    if (e.origin !== location.origin || e.data?.desk !== "customer-wrote") return;
    const box = [...dock.children].find((b) => b.querySelector("iframe").contentWindow === e.source);
    if (box?.classList.contains("is-small")) box.classList.add("has-news");
  });

  open.forEach(build);
  arrange();
  addEventListener("resize", () => arrange());
})();
