// Select the visitor's operating system tab, and add copy buttons to code.
(() => {
  const agent = (navigator.userAgent || "").toLowerCase();
  const platform = (
    navigator.userAgentData?.platform || navigator.platform || ""
  ).toLowerCase();
  const os = /android/.test(agent) ? "android"
    : /iphone|ipad|ipod/.test(agent) ? "ios"
    : platform.includes("win") ? "windows"
    : platform.includes("mac") ? "macos"
    : platform.includes("linux") ? "linux" : null;
  for (const group of ["child", "parent"]) {
    const tab = os && document.getElementById(`${group}-${os}`);
    if (tab) tab.checked = true;
  }

  for (const pre of document.querySelectorAll("pre")) {
    const code = pre.querySelector("code") || pre;
    const button = document.createElement("button");
    button.type = "button";
    button.className = "copy";
    button.textContent = "Copy";
    button.setAttribute("aria-label", "Copy to the clipboard");
    button.addEventListener("click", async () => {
      try {
        await navigator.clipboard.writeText(code.innerText.trimEnd());
        button.textContent = "Copied";
      } catch {
        // No clipboard access (e.g. plain http): select the text instead.
        getSelection().selectAllChildren(code);
        button.textContent = "Press Ctrl+C";
      }
      setTimeout(() => { button.textContent = "Copy"; }, 2000);
    });
    // The button sits in a wrapper so it stays put while the code scrolls.
    const box = document.createElement("div");
    box.className = "code";
    pre.replaceWith(box);
    box.append(pre, button);
  }
})();

// A link to a folded section (for example #version-0.1.15 in the gallery)
// opens it.
function openTarget() {
  const id = decodeURIComponent(location.hash.slice(1));
  const target = id && document.getElementById(id);
  if (!target) return;
  // The target, or a step inside a folded earlier version.
  const folded = target.tagName === "DETAILS" ? target : target.closest("details");
  if (folded && !folded.open) {
    folded.open = true;
    target.scrollIntoView();
  }
}
window.addEventListener("hashchange", openTarget);
openTarget();


// How it works: a small presentation that moves on by itself.
for (const fig of document.querySelectorAll(".hiw")) {
  const steps = fig.querySelectorAll(".hiw-steps li");
  const dots = fig.querySelectorAll(".hiw-go");
  const play = fig.querySelector(".hiw-play");
  const list = fig.querySelector(".hiw-steps");
  const last = steps.length;
  const still = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  let step = 1;
  let timer = null;
  function show(n) {
    step = ((n - 1 + last) % last) + 1;
    fig.dataset.step = String(step);
    for (const el of [...steps, ...dots]) {
      el.classList.toggle("current", el.dataset.step === String(step));
    }
    for (const dot of dots) {
      dot.setAttribute("aria-current", dot.dataset.step === String(step) ? "step" : "false");
    }
  }
  function setPlaying(on) {
    clearInterval(timer);
    timer = on ? setInterval(() => show(step + 1), 4200) : null;
    play.textContent = on ? play.dataset.pause : play.dataset.play;
    play.setAttribute("aria-pressed", String(!on));
    // Read the step aloud only when someone moves through it by hand.
    list.setAttribute("aria-live", on ? "off" : "polite");
  }
  function go(n) { setPlaying(false); show(n); }
  fig.classList.add("js");
  fig.querySelector(".hiw-controls").hidden = false;
  fig.querySelector(".hiw-prev").addEventListener("click", () => go(step - 1));
  fig.querySelector(".hiw-next").addEventListener("click", () => go(step + 1));
  for (const dot of dots) dot.addEventListener("click", () => go(Number(dot.dataset.step)));
  play.addEventListener("click", () => setPlaying(timer === null));
  show(1);
  void fig.getBoundingClientRect();  // apply slide 1 without fading
  fig.classList.add("ready");
  setPlaying(!still);
}

// Language: on the first visit, show the site in the browser's language if
// there is a translation; a choice in the language menu is remembered.
(function () {
  const KEY = "lang";
  const page = document.documentElement.lang.slice(0, 2);
  const links = {};
  for (const l of document.querySelectorAll('link[rel="alternate"][hreflang]')) {
    links[l.hreflang] = l.href;
  }
  for (const a of document.querySelectorAll(".lang a[data-lang]")) {
    a.addEventListener("click", () => {
      try { localStorage.setItem(KEY, a.dataset.lang); } catch (e) { /* private mode */ }
    });
  }
  let chosen = null;
  try { chosen = localStorage.getItem(KEY); } catch (e) { return; }
  if (chosen) return;  // chosen before, or detected on an earlier visit
  const wanted = (navigator.languages || [navigator.language || ""])
    .map((l) => l.slice(0, 2).toLowerCase())
    .find((l) => l === "en" || links[l]);
  try { localStorage.setItem(KEY, wanted || page); } catch (e) { return; }
  if (wanted && wanted !== page && links[wanted]) {
    location.replace(links[wanted] + location.hash);
  }
})();
