#!/usr/bin/env python3
"""Build the tree FlatPark repackages: child-time-keeper-<v>-flatpark-<arch>.tar.xz

FlatPark (https://flatpark.org) does not build apps. Its package downloads
this archive from the GitHub release at install time and unpacks it to
/app/extra/child-time-keeper. So the archive is built here, from the same
manifest as our own Flatpak, with every module installed under that prefix
instead of /app:

    bin/child-time-keeper                       the launcher
    share/child-time-keeper/child_time_keeper   the app
    lib/python3.14/site-packages                its Python dependencies (wheels)
    lib/libportaudio.so.2                       PortAudio (voice messages)
    lib/libmtdev.so.1                           mtdev (multitouch input)
    share/applications, metainfo, icons         as in the Flatpak

The FlatPark package's launcher puts site-packages on PYTHONPATH and runs
bin/child-time-keeper on org.freedesktop.Platform, the runtime of our manifest.

Usage:  uv run python tools/flatpark_payload.py [--arch x86_64]
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import re
import shlex
import shutil
import subprocess
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
# FlatPark packages the app under its old ID.
APP_ID = "io.github.childtimekeeper.ChildTimeKeeper"
MANIFEST = ROOT / "packaging" / "flatpak" / f"{APP_ID}.yml"
PREFIX = "/app/extra/child-time-keeper"
OUT = ROOT / "build-flatpark"


def version() -> str:
    text = (ROOT / "child_time_keeper" / "__init__.py").read_text(encoding="utf-8")
    return re.search(r'^__version__ = "([^"]+)"', text, re.MULTILINE).group(1)


def relocate(module: dict | str, base: Path) -> dict:
    """The module with ${FLATPAK_DEST} replaced by PREFIX, sources made absolute."""
    if isinstance(module, str):  # an included file such as python3-deps.json
        path = base / module
        module = (
            json.loads(path.read_text())
            if path.suffix == ".json"
            else yaml.safe_load(path.read_text())
        )
        base = path.parent
    module = dict(module)
    module["build-commands"] = [
        c.replace("${FLATPAK_DEST}", PREFIX) for c in module.get("build-commands", [])
    ]
    sources = []
    for original in module.get("sources", []):
        source = dict(original)
        if "path" in source:
            source["path"] = str((base / source["path"]).resolve())
        sources.append(source)
    module["sources"] = sources
    if "modules" in module:
        module["modules"] = [relocate(m, base) for m in module["modules"]]
    return module


def payload_manifest() -> dict:
    manifest = yaml.safe_load(MANIFEST.read_text(encoding="utf-8"))
    options = dict(manifest.get("build-options", {}))
    # Autotools modules (PortAudio) install under the prefix too.
    options["prefix"] = PREFIX
    manifest["build-options"] = options
    manifest["modules"] = [relocate(m, MANIFEST.parent) for m in manifest["modules"]]
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--arch", default=platform.machine())
    args = parser.parse_args()

    OUT.mkdir(exist_ok=True)
    spec = OUT / "payload.json"
    spec.write_text(json.dumps(payload_manifest(), indent=2), encoding="utf-8")
    build = OUT / "build"
    # flatpak-builder on the PATH (CI), else the Flathub app org.flatpak.Builder.
    builder = os.environ.get("FLATPAK_BUILDER") or (
        "flatpak-builder"
        if shutil.which("flatpak-builder")
        else "flatpak run --user org.flatpak.Builder"
    )
    subprocess.run(  # noqa: S603 - our own manifest and paths
        [
            *shlex.split(builder),
            "--user",
            "--install-deps-from=flathub",
            "--force-clean",
            "--disable-rofiles-fuse",
            "--build-only",
            f"--arch={args.arch}",
            f"--state-dir={ROOT / '.flatpak-builder'}",
            str(build),
            str(spec),
        ],
        check=True,
    )
    tree = build / "files" / PREFIX.removeprefix("/app/")
    for f in (
        "bin/child-time-keeper",
        "share/child-time-keeper/child_time_keeper/__main__.py",
        "lib/libportaudio.so.2",
        "lib/libmtdev.so.1",
    ):
        if not (tree / f).exists():
            raise SystemExit(f"missing from the tree: {f}")
    for junk in ("include", "lib/pkgconfig"):
        shutil.rmtree(tree / junk, ignore_errors=True)
    for la in tree.glob("lib/*.la"):
        la.unlink()
    archive = ROOT / f"child-time-keeper-{version()}-flatpark-{args.arch}.tar.xz"
    # Owner 0: FlatPark unpacks it as root without capabilities, which can't
    # restore another owner.
    subprocess.run(  # noqa: S603 - fixed command line
        [
            "tar",
            "-C",
            str(tree),
            "--owner=0",
            "--group=0",
            "--sort=name",
            "-cJf",
            str(archive),
            ".",
        ],
        check=True,
    )
    print(archive.name)


if __name__ == "__main__":
    main()
