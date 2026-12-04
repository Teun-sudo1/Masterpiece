"""The Play tab: "Older or newer?" and the jigsaw puzzle.

Both are made from the paintings already on your PC (your collection and the Curator's), so
playing never contacts a museum. Only your best scores are kept.
"""

from __future__ import annotations

import re

from . import cache, settings, wallpaper

# game -> lower is better? ("older": the longest streak; a puzzle: the fastest time in seconds)
GAMES = {"older": False, "puzzle-9": True, "puzzle-16": True, "puzzle-36": True}
BEST_KEY = "games:best"
MIN_GAP = 5                  # "Older or newer?" never asks about two paintings this close in time

_CENTURY = re.compile(r"(\d{1,2})(?:st|nd|rd|th)\s+century", re.I)
_YEAR = re.compile(r"(?<!\d)(\d{3,4})(?!\d)")


def year_number(text) -> int | None:
    """The year a painting was made, as a number: "c. 1665" -> 1665, "1835-1839" -> 1835,
    "17th century" -> 1650, "late 16th century" -> 1580, "Edo period" -> None."""
    s = str(text or "")
    years = [int(y) for y in _YEAR.findall(s) if 100 <= int(y) <= 2100]
    if years:
        y = years[0]
        return -y if re.search(r"\bB\.?\s?C\.?(E\.?)?\b", s) else y
    m = _CENTURY.search(s)
    if m:
        base = (int(m.group(1)) - 1) * 100
        low = s.lower()
        if "early" in low or "first half" in low:
            return base + 20
        if "late" in low or "second half" in low:
            return base + 80
        return base + 50
    return None


def paintings() -> list[dict]:
    """Every painting on your PC, with its year as a number where there is one."""
    folder = wallpaper.resolve_folder(settings.load().get("folder"))
    out = []
    for i in wallpaper.collection(folder):
        # its picture without the label (which shows the year: no use for "Older or newer?")
        clean = (wallpaper.originals_dir() / i["name"]).exists() or not cache.kv().get(f"labelled:{i['name']}", 1e12)
        out.append({k: i.get(k) for k in ("name", "title", "maker", "year", "museum", "width", "height")}
                   | {"yearNum": year_number(i.get("year")), "clean": bool(clean)})
    return out


def best() -> dict:
    return dict(cache.kv().get(BEST_KEY, 1e12) or {})


def record(game: str, score) -> dict:
    """Remember a score if it is your best. Returns {"best": ..., "new": True when it was}."""
    if game not in GAMES:
        raise ValueError("Unknown game")
    try:
        score = int(score)
    except (TypeError, ValueError):
        raise ValueError("Not a score") from None
    if not 0 <= score <= 1_000_000:
        raise ValueError("Not a score")
    b = best()
    old = b.get(game)
    lower = GAMES[game]
    new = old is None or (score < old if lower else score > old)
    if lower and score == 0:             # a puzzle can't be done in no time
        new = False
    if new:
        b[game] = score
        cache.kv().set(BEST_KEY, b)
    return {"best": b.get(game), "new": new, "all": b}
