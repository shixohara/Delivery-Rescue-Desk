// Voice call: speaks each reply, listens, and sends what it heard as a normal message.
// The customer starts it, or the page rings once when they have not replied to the reminder.
// Uses only the browser's own speech tools; the microphone opens only after a button press.
(() => {
  const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  const panel = document.getElementById("voice");
  if (!panel || !Recognition || !window.speechSynthesis) return; // stays hidden

  const LANGS = { en: "en-IN", hinglish: "hi-IN", hi: "hi-IN", ta: "ta-IN" };
  const log = document.getElementById("log");
  const button = document.getElementById("call");
  const status = document.getElementById("call-status");
  let onCall = false;
  let recognition = null;
  let silences = 0;
  let spokenUpTo = 0;
  panel.hidden = false;

  const replies = () => [...log.querySelectorAll(".from-agent p, .from-staff p")];

  // Follow the script of the last reply, because the customer may switch language mid-chat.
  function language() {
    const last = replies().at(-1)?.textContent || "";
    if (/[\u0B80-\u0BFF]/.test(last)) return "ta-IN";
    if (/[\u0900-\u097F]/.test(last)) return "hi-IN";
    const start = document.getElementById("chat").dataset.lang;
    return start === "hinglish" ? "hi-IN" : "en-IN";
  }

  function end(message = "") {
    onCall = false;
    speechSynthesis.cancel();
    recognition?.abort();
    recognition = null;
    button.textContent = panel.dataset.start;
    button.setAttribute("aria-pressed", "false");
    status.textContent = message;
  }

  function speakNew() {
    if (!onCall) return;
    const fresh = replies().slice(spokenUpTo);
    if (!fresh.length) return;
    spokenUpTo += fresh.length;
    recognition?.abort(); // don't let the microphone hear our own voice
    recognition = null;
    status.textContent = panel.dataset.speaking;
    const speech = new SpeechSynthesisUtterance(fresh.map((p) => p.textContent).join(" "));
    speech.lang = language();
    speech.onend = speech.onerror = () => onCall && !speechSynthesis.pending && listen();
    speechSynthesis.speak(speech);
  }

  function listen() {
    if (!onCall || window.rescueChat.isWaiting()) return;
    const current = new Recognition();
    recognition = current;
    current.lang = language();
    let heard = "";
    current.onresult = (e) => (heard = e.results[0][0].transcript.trim());
    current.onerror = (e) => {
      if (["not-allowed", "service-not-allowed", "audio-capture", "network"].includes(e.error)) {
        end(panel.dataset.error);
      }
    };
    current.onend = () => {
      if (!onCall || recognition !== current) return; // replaced or ended
      recognition = null;
      if (heard) {
        silences = 0;
        status.textContent = "";
        window.rescueChat.say(heard);
      } else if (++silences >= 3) {
        end();
      } else {
        listen();
      }
    };
    status.textContent = panel.dataset.listening;
    current.start();
  }

  function start() {
    onCall = true;
    silences = 0;
    button.textContent = panel.dataset.end;
    button.setAttribute("aria-pressed", "true");
    spokenUpTo = Math.max(0, replies().length - 1); // start by reading the last reply aloud
    // A bare reminder asks nothing, so on our own call read the question before it too.
    if (rang) spokenUpTo = Math.max(0, spokenUpTo - 1);
    rang = false;
    replies().length ? speakNew() : listen();
  }

  button.addEventListener("click", () => {
    if (onCall) return end();
    if (!ringBox.hidden) return hangUp("answered");
    start();
  });

  // --- The one call to a customer who has not replied. The server decides if it may ring. ---
  const RING_MS = 30000;
  const ringBox = document.getElementById("ring");
  let rang = false;
  let asked = false;
  let ringTimer;

  const report = (event) =>
    fetch(ringBox.dataset.url, { method: "POST", body: new URLSearchParams({ event }), keepalive: true });

  async function ringIfDue() {
    if (asked || onCall || document.hidden || !document.querySelector("[data-ring]")) return;
    asked = true;
    const allowed = await report("ringing").then((r) => r.ok, () => false);
    if (!allowed) return;
    if (onCall || window.rescueChat.isWaiting()) return report("declined"); // already talking to us
    ringBox.hidden = false;
    document.getElementById("ring-answer").focus();
    ringTimer = setTimeout(() => hangUp("missed"), RING_MS);
  }

  function hangUp(result) {
    if (ringBox.hidden) return;
    clearTimeout(ringTimer);
    ringBox.hidden = true;
    report(result).catch(() => {});
    if (result !== "answered") return;
    rang = true;
    start();
  }

  document.getElementById("ring-answer").addEventListener("click", () => hangUp("answered"));
  document.getElementById("ring-decline").addEventListener("click", () => hangUp("declined"));
  ringBox.addEventListener("keydown", (e) => e.key === "Escape" && hangUp("declined"));
  document.addEventListener("visibilitychange", ringIfDue);
  document.body.addEventListener("htmx:afterSettle", ringIfDue);
  document.body.addEventListener("htmx:beforeRequest", (e) => {
    if (e.detail.requestConfig.verb === "post") hangUp("declined"); // they typed instead
  });
  ringIfDue();

  document.body.addEventListener("htmx:afterSettle", () => {
    if (!onCall) return;
    if (!document.getElementById("send-form")) return end(); // opted out: silence
    speakNew();
  });
  document.body.addEventListener("htmx:afterRequest", (e) => {
    if (!onCall || e.detail.requestConfig.verb !== "post") return;
    if (!e.detail.successful) return end();
    // No new reply came back (a person is handling it), so go on listening.
    setTimeout(() => onCall && !recognition && !speechSynthesis.speaking && listen(), 300);
  });
  window.addEventListener("pagehide", () => {
    hangUp("missed");
    end();
  });
})();
