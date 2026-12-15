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
  if (target && target.tagName === "DETAILS") target.open = true;
}
window.addEventListener("hashchange", openTarget);
openTarget();
