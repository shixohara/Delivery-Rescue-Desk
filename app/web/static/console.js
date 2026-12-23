// Desk console. HTMX does the updates; this handles scrolling, filters, copying and errors.
(() => {
  const problem = document.getElementById("problem");
  const scroller = document.querySelector("[data-stick]");
  const toBottom = () => scroller && (scroller.scrollTop = scroller.scrollHeight);
  toBottom();

  document.getElementById("filters")?.addEventListener("change", (e) => {
    if (e.target.type !== "search") e.currentTarget.requestSubmit();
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

  let atBottom = true;
  document.body.addEventListener("htmx:beforeSwap", () => {
    if (scroller) atBottom = scroller.scrollHeight - scroller.scrollTop - scroller.clientHeight < 80;
  });
  document.body.addEventListener("htmx:afterSettle", () => atBottom && toBottom());
})();
