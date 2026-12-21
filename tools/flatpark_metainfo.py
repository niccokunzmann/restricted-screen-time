#!/usr/bin/env python3
"""The metainfo for the FlatPark package: ours with only the newest release.

FlatPark reads the version from the newest <release> and adds a <release> for
each update itself, so a new package starts with one.

Usage:  python3 tools/flatpark_metainfo.py <metainfo.xml> <out.xml>
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

RELEASE = re.compile(r"\n[ \t]*<release\b[^>]*?(/>|>.*?</release>)", re.DOTALL)


def newest_release_only(xml: str) -> str:
    releases = list(RELEASE.finditer(xml))
    if not releases:
        raise SystemExit("no <release> in the metainfo")
    for m in reversed(releases[1:]):
        xml = xml[: m.start()] + xml[m.end() :]
    return xml


def main() -> None:
    src, out = map(Path, sys.argv[1:3])
    Path(out).write_text(
        newest_release_only(src.read_text(encoding="utf-8")), encoding="utf-8"
    )


if __name__ == "__main__":
    main()
