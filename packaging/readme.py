"""Keep the README's "Latest version" block in step with the app's version.

`python packaging\\build.py --setup` calls this, so the README on GitHub names the version
that's being released. The "New in X" list under it is written by hand for each release;
the build says so when it still names an older version.

    python packaging\\readme.py      # update README.md now
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
README = ROOT / "README.md"
REPO = "https://github.com/Teun-sudo1/Masterpiece"

START, END = "<!-- latest:start -->", "<!-- latest:end -->"
NEW = re.compile(r"^### New in (\d+\.\d+\.\d+)", re.M)


def latest_block(version: str) -> str:
    return (f"{START}\n**Latest version: {version}** · [Download the installer]({REPO}/releases/latest)"
            f" (Masterpiece-Setup-{version}.exe) · [All versions]({REPO}/releases)\n{END}")


def update(text: str, version: str) -> str:
    """The README text with its latest-version block naming this version."""
    block = re.compile(re.escape(START) + r".*?" + re.escape(END), re.S)
    if not block.search(text):
        raise ValueError("README.md has no <!-- latest:start --> … <!-- latest:end --> block")
    return block.sub(lambda _: latest_block(version), text, count=1)


def new_in(text: str) -> str | None:
    """The version the README's "New in …" list is about."""
    m = NEW.search(text)
    return m.group(1) if m else None


def main(version: str | None = None) -> int:
    if version is None:
        sys.path.insert(0, str(ROOT))
        from masterpiece import __version__ as version
    text = README.read_text(encoding="utf-8")
    new = update(text, version)
    if new != text:
        README.write_text(new, encoding="utf-8", newline="")
        print(f"README.md: latest version is {version} now")
    if new_in(new) != version:
        print(f"README.md: write what's new in {version} (it still says “New in {new_in(new)}”)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
