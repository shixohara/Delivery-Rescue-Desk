// Show or hide the password. Without JavaScript the button stays hidden.
(() => {
  const field = document.getElementById("password");
  const button = document.getElementById("show-password");
  if (!field || !button) return;
  button.hidden = false;
  const show = (visible) => {
    field.type = visible ? "text" : "password";
    button.textContent = visible ? "Hide" : "Show";
    button.setAttribute("aria-label", visible ? "Hide password" : "Show password");
  };
  show(false);
  button.addEventListener("click", () => show(field.type === "password"));
  field.form.addEventListener("submit", () => show(false)); // so browsers save it as a password
})();

// A judge's link can fill the form in: /login#password=... The part after # stays in the
// browser: it is never sent to the server, so it is not in our logs.
(() => {
  const link = location.hash.match(/^#password=(.+)$/);
  const field = document.getElementById("password");
  const name = document.getElementById("name");
  if (!link || !field || !name) return;
  let password = link[1];
  try {
    password = decodeURIComponent(password);
  } catch {
    // A password with a bare % in it: use it as written.
  }
  field.value = password;
  if (!name.value) name.value = "Demo user";
})();
