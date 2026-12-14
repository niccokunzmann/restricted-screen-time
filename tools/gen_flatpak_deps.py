#!/usr/bin/env python3
"""Generate packaging/flatpak/python3-deps.json from uv.lock.

The Flatpak build runs without network access, so every wheel is listed as
a source with URL + sha256. Versions come from uv.lock, so the Flatpak uses
exactly the same dependency versions as `uv sync`.

Usage:  uv run python tools/gen_flatpak_deps.py
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "packaging" / "flatpak" / "python3-deps.json"
PY = (3, 13)  # Python of org.freedesktop.Platform 25.08
ARCHES = ("x86_64", "aarch64")
WHEEL_RE = re.compile(
    r"^(?P<name>[^-]+)-(?P<ver>[^-]+)(-\d[^-]*)?-(?P<py>[^-]+)-(?P<abi>[^-]+)-(?P<plat>[^-]+)\.whl$"
)


def norm(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def linux_requirements() -> dict[str, str]:
    out = subprocess.run(
        [
            "uv",
            "export",
            "--frozen",
            "--no-dev",
            "--no-emit-project",
            "--no-hashes",
            "--no-header",
            "--no-annotate",
        ],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    reqs = {}
    for raw in out.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        spec, _, marker = line.partition(";")
        if re.search(r"sys_platform\s*==\s*'(win32|darwin)'", marker):
            continue
        name, ver = spec.strip().split("==")
        reqs[norm(name)] = ver.strip()
    return reqs


def score(fname: str, arch: str) -> int | None:
    """Higher is better; None = not installable on this arch / Python."""
    m = WHEEL_RE.match(fname)
    if not m:
        return None
    pys, abi, plats = m["py"].split("."), m["abi"], m["plat"].split(".")
    cp = f"cp{PY[0]}{PY[1]}"
    if plats == ["any"]:
        return 1 if any(p in ("py3", f"py{PY[0]}{PY[1]}", cp) for p in pys) else None
    if not any(p.startswith("manylinux") and p.endswith(arch) for p in plats):
        return None
    if cp in pys and abi in (cp, "none"):
        return 3
    if abi == "abi3" and any(p.startswith("cp3") and int(p[3:]) <= PY[1] for p in pys):
        return 2
    return None


def main() -> int:
    lock = tomllib.loads((ROOT / "uv.lock").read_text())
    packages = {norm(p["name"]): p for p in lock["package"]}
    sources = []
    for name, ver in sorted(linux_requirements().items()):
        pkg = packages.get(name)
        if not pkg or pkg.get("version") != ver:
            print(f"{name}=={ver} not found in uv.lock", file=sys.stderr)
            return 1
        picks = {}
        for arch in ARCHES:
            best = None
            for whl in pkg.get("wheels", []):
                fname = whl["url"].rsplit("/", 1)[1]
                s = score(fname, arch)
                if s is not None and (best is None or s > best[0]):
                    best = (s, whl)
            if best is None:
                print(f"No wheel for {name}=={ver} on {arch}", file=sys.stderr)
                return 1
            picks[arch] = best[1]
        urls = {w["url"] for w in picks.values()}
        for url in sorted(urls):
            whl = next(w for w in picks.values() if w["url"] == url)
            entry = {
                "type": "file",
                "url": url,
                "sha256": whl["hash"].removeprefix("sha256:"),
            }
            arches = [a for a, w in picks.items() if w["url"] == url]
            if len(arches) != len(ARCHES):
                entry["only-arches"] = arches
            sources.append(entry)
    module = {
        "name": "python3-deps",
        "buildsystem": "simple",
        "build-commands": [
            (
                "pip3 install --verbose --no-index --no-deps --no-build-isolation "
                "--prefix=${FLATPAK_DEST} *.whl"
            )
        ],
        "sources": sources,
    }
    OUT.write_text(json.dumps(module, indent=2) + "\n")
    print(f"Wrote {OUT.relative_to(ROOT)} with {len(sources)} wheels")
    return 0


if __name__ == "__main__":
    sys.exit(main())
