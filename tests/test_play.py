"""The Play tab: years read from museum dates, best scores, and both games played in a headless Edge.

The browser check runs the real page against an in-process server with made-up paintings, so
no museum is contacted and the user's settings and wallpaper are never touched.
"""

from __future__ import annotations

import html
import json
import re
import shutil
import subprocess
import threading
from pathlib import Path

import pytest

from masterpiece import cache, games, server, settings

EDGE = next((p for p in (r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
                         r"C:\Program Files\Microsoft\Edge\Application\msedge.exe") if Path(p).exists()), None)
CHECK = Path(__file__).with_name("play_check.html")


@pytest.mark.parametrize("text,year", [
    ("1665", 1665), ("c. 1665", 1665), ("ca. 1890–1895", 1890), ("1835-1839", 1835),
    ("17th century", 1650), ("early 16th century", 1520), ("late 19th century", 1880),
    ("Edo period (1615–1868)", 1615), ("about 500 BC", -500), ("", None), ("Edo period", None),
    ("n.d.", None), (None, None), (1503, 1503),
])
def test_year_number(text, year):
    assert games.year_number(text) == year


def test_best_scores_keep_only_your_best():
    assert games.record("older", 4)["new"] is True
    assert games.record("older", 2)["new"] is False            # a longer streak is better
    assert games.record("older", 7)["best"] == 7
    assert games.record("puzzle-16", 120)["new"] is True
    assert games.record("puzzle-16", 150)["new"] is False      # a faster puzzle is better
    assert games.record("puzzle-16", 90)["best"] == 90
    assert games.record("puzzle-16", 0)["new"] is False         # no puzzle is done in no time
    assert games.best() == {"older": 7, "puzzle-16": 90}
    for bad in (("chess", 1), ("older", -1), ("older", "lots"), ("older", 10 ** 9)):
        with pytest.raises(ValueError):
            games.record(*bad)


def _collection(tmp_path):
    PIL = pytest.importorskip("PIL.Image")
    folder = tmp_path / "pictures"
    folder.mkdir()
    years = ["1503", "c. 1640", "1665", "1700-1710", "18th century", "1830", "1874", "1889", "1905", "Edo period"]
    for i, y in enumerate(years):
        name = f"aic-{i}.jpg"
        PIL.new("RGB", (800, 600), (30 + i * 20, 90, 120)).save(folder / name)
        cache.kv().set(f"art:{name}", {"id": f"aic-{i}", "title": f"Painting {i}", "maker": f"Artist {i}",
                                       "year": y, "museum": "X"})
        cache.kv().set(f"labelled:{name}", False)
    settings.save({"introSeen": True, "tourVersion": "9.9.9", "folder": str(folder), "label": False})
    return folder


def test_games_api_lists_the_paintings_with_years(tmp_path):
    _collection(tmp_path)
    ps = {p["name"]: p for p in games.paintings()}
    assert len(ps) == 10
    assert ps["aic-0.jpg"]["yearNum"] == 1503 and ps["aic-9.jpg"]["yearNum"] is None
    assert ps["aic-4.jpg"]["yearNum"] == 1750 and ps["aic-2.jpg"]["width"] == 800
    assert ps["aic-1.jpg"]["clean"] is True                       # no label on it
    cache.kv().set("labelled:aic-1.jpg", True)                    # labelled, no original: it would show the year
    assert {p["name"]: p for p in games.paintings()}["aic-1.jpg"]["clean"] is False


@pytest.mark.skipif(not EDGE, reason="needs Microsoft Edge")
def test_both_games_can_be_played(tmp_path, monkeypatch):
    _collection(tmp_path)
    web = tmp_path / "web"
    shutil.copytree(server.WEB_DIR, web)
    shutil.copy(CHECK, web / CHECK.name)
    monkeypatch.setattr(server, "WEB_DIR", web)
    srv = server.make_server(0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        out = subprocess.run(
            [EDGE, "--headless=new", "--disable-gpu", "--no-first-run", f"--user-data-dir={tmp_path / 'edge'}",
             "--window-size=1400,1000", "--virtual-time-budget=60000", "--dump-dom",
             f"http://127.0.0.1:{srv.server_address[1]}/{CHECK.name}?name=aic-3.jpg&ratio={800 / 600}"],
            capture_output=True, text=True, encoding="utf-8", timeout=180)
    finally:
        srv.shutdown()
        srv.server_close()
    m = re.search(r'<pre id="result">(.+?)</pre>', out.stdout, re.S)
    assert m, f"the check page didn't finish:\n{out.stdout[-1500:]}\n{out.stderr[-1500:]}"
    res = json.loads(html.unescape(m.group(1)))
    assert not res["problems"], "\n".join(res["problems"])
    assert res["olderTab"] is True
    assert "3 right in a row" in res["olderOver"] and "best" in res["olderOver"].lower()
    assert res["puzzleDone"] and "Done in" in res["puzzleOver"] and "Painting 3" in res["puzzleOver"]
    assert res["best"]["older"] == 3 and res["best"]["puzzle-9"] >= 1
    # playing didn't change what's on the desktop
    assert not cache.kv().get("current:shown", 1e12)
