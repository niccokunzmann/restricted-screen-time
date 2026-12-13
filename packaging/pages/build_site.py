#!/usr/bin/env python3
"""Assemble the GitHub Pages site: the OSTree Flatpak repository plus
.flatpakrepo / .flatpakref files and an install page."""

from __future__ import annotations

import argparse
import base64
import html
import shutil
from pathlib import Path

APP_ID = "io.github.childtimekeeper.ChildTimeKeeper"
TITLE = "Child Time Keeper"
REMOTE = "child-time-keeper"
FLATHUB = "https://dl.flathub.org/repo/flathub.flatpakrepo"
ROOT = Path(__file__).resolve().parents[2]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True, help="flatpak OSTree repo directory")
    ap.add_argument("--out", required=True)
    ap.add_argument("--url", required=True, help="public base URL of the site")
    ap.add_argument("--gpg-public-key", help="binary (non-armored) public key file")
    ap.add_argument("--bundle", help="single-file .flatpak bundle")
    ap.add_argument("--extra", nargs="*", default=[], help="more files to offer (Windows/macOS)")
    args = ap.parse_args()

    base = args.url.rstrip("/") + "/"
    out = Path(args.out)
    if out.exists():
        shutil.rmtree(out)
    shutil.copytree(args.repo, out / "repo", symlinks=False)
    (out / ".nojekyll").write_text("")
    shutil.copy(ROOT / "packaging/linux" / f"{APP_ID}.svg", out / "icon.svg")

    gpg_line = ""
    signed = bool(args.gpg_public_key)
    if signed:
        key = base64.b64encode(Path(args.gpg_public_key).read_bytes()).decode()
        gpg_line = f"GPGKey={key}\n"

    (out / f"{REMOTE}.flatpakrepo").write_text(
        "[Flatpak Repo]\n"
        f"Title={TITLE}\n"
        f"Url={base}repo/\n"
        f"Homepage={base}\n"
        "Comment=Screen-time keeper unlocked with an authenticator app\n"
        f"Icon={base}icon.svg\n"
        f"{gpg_line}")
    (out / f"{APP_ID}.flatpakref").write_text(
        "[Flatpak Ref]\n"
        f"Name={APP_ID}\n"
        "Branch=stable\n"
        f"Title={TITLE}\n"
        f"Url={base}repo/\n"
        f"SuggestRemoteName={REMOTE}\n"
        f"RuntimeRepo={FLATHUB}\n"
        "IsRuntime=false\n"
        f"{gpg_line}")

    downloads = []
    for f in ([args.bundle] if args.bundle else []) + args.extra:
        p = Path(f)
        if p.exists():
            shutil.copy(p, out / p.name)
            downloads.append(p.name)

    if signed:
        install = (f"flatpak install --user {base}{APP_ID}.flatpakref")
        add_remote = (f"flatpak remote-add --user --if-not-exists {REMOTE} "
                      f"{base}{REMOTE}.flatpakrepo\nflatpak install --user {REMOTE} {APP_ID}")
    else:
        install = (f"flatpak remote-add --user --if-not-exists flathub {FLATHUB}\n"
                   f"flatpak remote-add --user --if-not-exists --no-gpg-verify {REMOTE} {base}repo/\n"
                   f"flatpak install --user {REMOTE} {APP_ID}")
        add_remote = install
    dl_html = "".join(f'<li><a href="{html.escape(n)}">{html.escape(n)}</a></li>'
                      for n in downloads) or "<li>none</li>"
    warning = "" if signed else (
        '<p class="warn">This repository is not GPG signed. Set the '
        '<code>FLATPAK_GPG_PRIVATE_KEY</code> secret to sign it.</p>')
    (out / "index.html").write_text(f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{TITLE}</title>
<style>
 body{{font-family:system-ui,sans-serif;max-width:46rem;margin:2rem auto;padding:0 1rem;
      line-height:1.5;color:#1b1d24}}
 pre{{background:#1b1d24;color:#e8e8e8;padding:1rem;border-radius:8px;overflow-x:auto}}
 .warn{{background:#fff3cd;padding:.6rem 1rem;border-radius:6px}}
 img{{vertical-align:middle}}
</style></head><body>
<h1><img src="icon.svg" width="56" alt=""> {TITLE}</h1>
<p>Blocks the computer when the screen time is over. A parent unlocks it with a
code from an authenticator app.</p>
{warning}
<h2>Install on Linux (Flatpak)</h2>
<pre>{html.escape(install)}</pre>
<p>Or add the repository first and install from it (updates arrive with
<code>flatpak update</code>):</p>
<pre>{html.escape(add_remote)}</pre>
<p>Start it once from the app menu; it then registers itself to start at every login.</p>
<h2>Downloads</h2>
<ul>{dl_html}</ul>
</body></html>
""")
    print(f"Site written to {out} (signed: {signed})")


if __name__ == "__main__":
    main()
