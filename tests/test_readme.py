"""The README's "Latest version" block: the build keeps it at the app's version."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "packaging"))
import readme  # noqa: E402


def test_the_readme_has_a_latest_version_block_and_whats_new():
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    assert readme.START in text and readme.END in text
    assert readme.new_in(text)                                    # a "### New in X.Y.Z" list


def test_update_names_the_new_version_and_changes_nothing_else():
    text = "intro\n" + readme.latest_block("0.7.5") + "\n\n### New in 0.7.5\n- a thing\n"
    new = readme.update(text, "0.8.0")
    assert "**Latest version: 0.8.0**" in new and "Masterpiece-Setup-0.8.0.exe" in new
    assert "0.7.5" in new.split(readme.END)[1]                    # what's new is written by hand
    assert new.split(readme.START)[0] == "intro\n"
    assert readme.update(new, "0.8.0") == new                     # nothing to do the second time


def test_build_says_when_whats_new_is_behind(tmp_path, monkeypatch, capsys):
    f = tmp_path / "README.md"
    f.write_text("x\n" + readme.latest_block("0.7.5") + "\n### New in 0.7.5\n", encoding="utf-8")
    monkeypatch.setattr(readme, "README", f)
    readme.main("0.7.6")
    out = capsys.readouterr().out
    assert "latest version is 0.7.6" in out and "write what's new in 0.7.6" in out
    assert "**Latest version: 0.7.6**" in f.read_text(encoding="utf-8")
