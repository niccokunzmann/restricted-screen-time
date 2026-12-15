"""The website build publishes the signing key and refuses any other key."""

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "packaging" / "pages"))

import prepare_site  # noqa: E402

FINGERPRINT = "C04C B052 7231 E7EE 4A4B  B6C8 DBB1 4FB8 A158 FD2E"


def test_published_key_has_the_fingerprint_of_the_readme():
    key = prepare_site.PUBLISHED_KEY.read_bytes()
    assert prepare_site.fingerprint(key) == FINGERPRINT
    assert FINGERPRINT in (ROOT / "README.md").read_text(encoding="utf-8")


def _run(monkeypatch, tmp_path, key: bytes):
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / "config").write_text("[core]\n")
    key_file = tmp_path / "public.gpg"
    key_file.write_bytes(key)
    monkeypatch.setattr(prepare_site, "GENERATED", tmp_path / "generated")
    monkeypatch.setattr(
        sys,
        "argv",
        ["prepare_site", "--repo", str(repo), "--version", "v1.2.3"]
        + ["--gpg-public-key", str(key_file)],
    )
    prepare_site.main()
    return tmp_path / "generated"


def test_site_offers_the_key_and_its_fingerprint(monkeypatch, tmp_path):
    key = prepare_site.PUBLISHED_KEY.read_bytes()
    generated = _run(monkeypatch, tmp_path, key)
    release = json.loads((generated / "data" / "release.json").read_text())
    assert release["version"] == "1.2.3"
    assert release["gpg_fingerprint"] == FINGERPRINT
    assert (generated / "static" / "child-time-keeper.gpg").read_bytes() == key


def test_another_key_stops_the_build(monkeypatch, tmp_path):
    key = bytearray(prepare_site.PUBLISHED_KEY.read_bytes())
    key[-1] ^= 0xFF  # still a key packet first, but not the same key
    key[12] ^= 0xFF  # a byte inside the public key material
    with pytest.raises(SystemExit, match="published key is C04C"):
        _run(monkeypatch, tmp_path, bytes(key))
