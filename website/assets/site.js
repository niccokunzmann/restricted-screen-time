// Select the visitor's operating system tab, and add copy buttons to code.
(() => {
  const platform = (
    navigator.userAgentData?.platform || navigator.platform || ""
  ).toLowerCase();
  const os = platform.includes("win") ? "windows"
    : platform.includes("mac") ? "macos" : null;
  const tab = os && document.getElementById(`tab-${os}`);
  if (tab) tab.checked = true;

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
