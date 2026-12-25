// Customer chat. HTMX does the sending and polling; this adds the small touches around it.
(() => {
  const chat = document.getElementById("chat");
  const scroller = document.getElementById("scroller");
  const log = document.getElementById("log");
  const typing = document.getElementById("typing");
  const problem = document.getElementById("problem");
  let waiting = false;
  let slowTimer;
  let draft = "";
  let sent = "";

  const box = () => document.getElementById("text");
  const toBottom = () => (scroller.scrollTop = scroller.scrollHeight);

  function setWaiting(on) {
    waiting = on;
    clearTimeout(slowTimer);
    typing.hidden = !on;
    typing.querySelector(".typing-text").textContent = on ? typing.dataset.text : "";
    if (on) {
      slowTimer = setTimeout(() => {
        typing.querySelector(".typing-text").textContent = typing.dataset.slow;
        toBottom();
      }, 5000);
    }
    document.querySelectorAll("#send, [data-say]").forEach((b) => (b.disabled = on));
  }

  function showOwnMessage(text) {
    const bubble = document.createElement("div");
    bubble.className = "bubble from-customer";
    const p = document.createElement("p");
    p.textContent = text; // textContent, never innerHTML: this is user text
    const now = new Date();
    const time = document.createElement("time");
    time.dateTime = now.toISOString();
    time.textContent = now.toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit", timeZone: "Asia/Kolkata" });
    bubble.append(p, time);
    log.append(bubble);
  }

  // Used by the quick replies and by the voice call.
  function say(text) {
    const form = document.getElementById("send-form");
    if (waiting || !form) return false;
    draft = box().value; // keep whatever was half typed
    box().value = text.slice(0, box().maxLength);
    form.requestSubmit();
    return true;
  }
  window.rescueChat = { say, isWaiting: () => waiting };

  chat.addEventListener("click", (e) => {
    const button = e.target.closest("[data-say]");
    if (button) say(button.dataset.say);
  });
  chat.addEventListener("keydown", (e) => {
    const typingOnDesktop = matchMedia("(hover: hover)").matches;
    if (e.target.id === "text" && e.key === "Enter" && !e.shiftKey && !e.isComposing && typingOnDesktop) {
      e.preventDefault();
      if (!waiting) e.target.form.requestSubmit();
    }
  });

  document.body.addEventListener("htmx:beforeRequest", (e) => {
    if (e.detail.elt.hasAttribute("data-poll")) {
      if (document.hidden) e.preventDefault(); // don't poll from a background tab
      return;
    }
    if (waiting || !box().value.trim()) return e.preventDefault();
    problem.hidden = true;
    sent = box().value.trim();
    showOwnMessage(sent);
    box().value = draft;
    draft = "";
    setWaiting(true);
    toBottom();
  });

  document.body.addEventListener("htmx:afterRequest", (e) => {
    if (e.detail.requestConfig.verb !== "post") return; // the form may be gone after an opt-out
    setWaiting(false);
    if (!e.detail.successful) {
      if (box() && !box().value) box().value = sent; // so a long address is not typed twice
      problem.textContent = problem.dataset.text;
      problem.hidden = false;
      toBottom();
    }
  });

  let nearBottom = true;
  document.body.addEventListener("htmx:beforeSwap", () => {
    nearBottom = scroller.scrollHeight - scroller.scrollTop - scroller.clientHeight < 120;
  });
  document.body.addEventListener("htmx:afterSettle", () => {
    if (nearBottom) toBottom();
  });
  // The box below can grow after loading (the call button), which would hide the last message.
  new ResizeObserver(() => nearBottom && toBottom()).observe(scroller);
  scroller.addEventListener("scroll", () => {
    nearBottom = scroller.scrollHeight - scroller.scrollTop - scroller.clientHeight < 120;
  }, { passive: true });
  toBottom();
})();
