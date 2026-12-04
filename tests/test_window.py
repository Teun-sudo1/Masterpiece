"""The app window never stays black: opening it (and waking from sleep) loads the page again."""

from __future__ import annotations

import pytest

window = pytest.importorskip("masterpiece.window")

BASE = "http://127.0.0.1:8765/"


class Flag:
    def __init__(self, on):
        self.on = on

    def is_set(self):
        return self.on


class Events:
    def __init__(self, shown):
        self.shown = Flag(shown)


class FakeWebview:
    def __init__(self, url=BASE + "curator.html", shown=True):
        self.url, self.loaded, self.shown = url, [], 0
        self.events = Events(shown)

    def get_current_url(self):
        return self.url

    def load_url(self, url):
        self.loaded.append(url)

    def show(self):
        self.shown += 1

    def restore(self):
        pass


def make(url=BASE + "curator.html"):
    w = window.AppWindow(BASE)
    w.window = FakeWebview(url)
    return w


def test_opening_the_window_reloads_the_page_it_was_on():
    w = make()
    w.show()
    assert w.window.loaded == [BASE + "curator.html"] and w.window.shown == 1


def test_opening_a_page_loads_that_page():
    w = make()
    w.show("settings.html")
    assert w.window.loaded == [BASE + "settings.html"]


def test_reload_falls_back_to_the_start_page():
    for odd in ("", None, "about:blank", "https://example.org/"):
        w = make(odd)
        w.reload()
        assert w.window.loaded == [BASE], odd


def test_a_window_never_shown_is_not_reloaded():
    """Started in the tray: its first page is fresh, and pywebview would wait 20 s for it."""
    w = window.AppWindow(BASE)
    w.window = FakeWebview(shown=False)
    w.reload()
    assert w.window.loaded == []
    w.show()                                       # first time open: just shown
    assert w.window.loaded == [] and w.window.shown == 1


def test_reload_without_a_window_does_nothing():
    w = window.AppWindow(BASE)
    w.reload()                                     # no window yet: no error


def test_the_tray_reloads_the_window_after_sleep(monkeypatch):
    from masterpiece import tray
    t = tray.Tray.__new__(tray.Tray)
    t.win = make()
    now = [1000.0]
    monkeypatch.setattr(tray.time, "time", lambda: now[0])
    ticks = []

    def sleep(_):                                  # a normal minute, then a night asleep
        ticks.append(1)
        if len(ticks) > 2:
            raise SystemExit                       # stop the endless loop after two minutes
        now[0] += 60 if len(ticks) == 1 else 8 * 3600
    monkeypatch.setattr(tray.time, "sleep", sleep)
    monkeypatch.setattr(tray, "UPDATE_REPO", "")
    monkeypatch.setattr(tray.settings, "load", lambda: {})
    t.refresh = lambda: None
    with pytest.raises(SystemExit):
        t._keep_fresh()
    assert t.win.window.loaded == [BASE + "curator.html"]   # once: after the sleep, not the normal minute
