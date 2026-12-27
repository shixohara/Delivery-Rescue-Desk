// Desk console. HTMX does the updates; this handles scrolling, filters, copying and errors.
(() => {
  const problem = document.getElementById("problem");
  const scroller = document.querySelector("[data-stick]");
  const toBottom = () => scroller && (scroller.scrollTop = scroller.scrollHeight);
  toBottom();

  document.getElementById("filters")?.addEventListener("change", (e) => {
    if (e.target.type !== "search") e.currentTarget.requestSubmit();
  });

  // On a phone the filters start closed, unless one is in use.
  const box = document.getElementById("filter-box");
  if (box && matchMedia("(max-width: 48rem)").matches && !box.querySelector('a[href^="/console"]')) {
    box.open = false;
  }

  // A saved reply fills an empty box only. Staff still read it and press Send.
  document.addEventListener("click", (e) => {
    const reply = e.target.closest("[data-fill]");
    const text = document.getElementById("staff-text");
    if (!reply || !text) return;
    if (!text.value.trim()) text.value = reply.dataset.fill;
    text.focus();
  });

  document.addEventListener("click", async (e) => {
    const button = e.target.closest("[data-copy]");
    if (!button) return;
    try {
      await navigator.clipboard.writeText(new URL(button.dataset.copy, location.origin).href);
      button.textContent = "Link copied";
    } catch {
      button.textContent = "Copy failed";
    }
    setTimeout(() => (button.textContent = "Copy link"), 2000);
  });

  document.body.addEventListener("htmx:beforeRequest", (e) => {
    if (e.detail.elt.hasAttribute("data-poll") && document.hidden) e.preventDefault();
  });

  document.body.addEventListener("htmx:afterRequest", (e) => {
    problem.hidden = e.detail.successful;
    if (e.detail.successful) return;
    problem.textContent = e.detail.elt.hasAttribute("data-poll")
      ? "Live updates stopped. Trying again every few seconds."
      : "That did not go through. Reload the page and check before you try again.";
  });

  // In a chat window: tell the console when the customer writes, and guard a half-written message.
  if (document.body.classList.contains("in-window")) {
    document.body.classList.toggle("framed", window.parent !== window);
    const heard = () => document.querySelectorAll("#log .from-customer").length;
    let count = heard();
    document.body.addEventListener("htmx:afterSettle", () => {
      if (heard() > count && window.parent !== window) {
        window.parent.postMessage({ desk: "customer-wrote" }, location.origin);
      }
      count = heard();
    });
    addEventListener("beforeunload", (e) => {
      const text = document.getElementById("staff-text");
      if (text?.value.trim() && !window.top.deskLeaving) e.preventDefault();
    });
  }

  // The share bar on the history page. Set here because the page allows no inline styles.
  document.querySelectorAll("[data-share]").forEach((part) => (part.style.flexGrow = part.dataset.share));

  let atBottom = true;
  document.body.addEventListener("htmx:beforeSwap", () => {
    if (scroller) atBottom = scroller.scrollHeight - scroller.scrollTop - scroller.clientHeight < 80;
  });
  document.body.addEventListener("htmx:afterSettle", () => atBottom && toBottom());
})();
