"""Masterpiece in its own app window (Edge WebView2 via pywebview) instead of a browser tab.

The window shows the same local pages as before. Closing it only hides it: Masterpiece
keeps running in the tray, and "Open Masterpiece" brings the window back. Links to
museum websites open in your normal browser.

Without pywebview / WebView2, Masterpiece falls back to the browser (see tray.py).
"""

from __future__ import annotations

import threading

import webview

from . import cache

TITLE = "Masterpiece"


def available() -> bool:
    """Is the Edge WebView2 runtime installed? (It is on every Windows 11 and most Windows 10.)"""
    try:
        import winreg
        keys = [
            (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}"),
            (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}"),
            (winreg.HKEY_CURRENT_USER, r"SOFTWARE\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}"),
        ]
        for root, path in keys:
            try:
                with winreg.OpenKey(root, path) as k:
                    if winreg.QueryValueEx(k, "pv")[0] not in ("", "0.0.0.0"):
                        return True
            except OSError:
                continue
    except ImportError:
        pass
    return False


class AppWindow:
    def __init__(self, url: str):
        self.base = url
        self.window = None
        self.quitting = False
        self.on_first_hide = None          # set by the tray: "still running in the tray" note
        self._hidden_once = False

    def create(self, hidden: bool = False) -> None:
        webview.settings["OPEN_EXTERNAL_LINKS_IN_BROWSER"] = True   # museum pages -> your browser
        self.window = webview.create_window(
            TITLE, self.base, width=1440, height=920, min_size=(860, 560),
            hidden=hidden, background_color="#000000", text_select=True)
        self.window.events.closing += self._on_closing

    # ------------------------------------------------------------ black window
    # After sleep (or a full-screen game resetting the graphics driver) WebView2 can lose the
    # process that draws the page: the window stays black until the page is loaded again.
    # So the page is loaded again when the window is opened and after a sleep (tray.py).
    # (Listening to WebView2's ProcessFailed from Python made the window hang: not used.)

    def reload(self) -> None:
        """Load the page that's open again (the same page, freshly drawn)."""
        if not self.window:
            return
        try:
            if not self.window.events.shown.is_set():
                return            # never shown yet (started in the tray): its first page is fresh anyway,
        except AttributeError:    # and pywebview would wait 20 s for it to be shown
            pass
        try:
            url = self.window.get_current_url() or ""
        except Exception:
            url = ""
        if not url.startswith(self.base):        # nothing yet, or an error page: start again
            url = self.base
        try:
            self.window.load_url(url)
        except Exception:
            pass

    def _on_closing(self):
        if self.quitting:
            return True
        # Close button = hide; the tray keeps Masterpiece (and the server) running
        threading.Thread(target=self.window.hide, daemon=True).start()
        if not self._hidden_once and self.on_first_hide:
            self._hidden_once = True
            self.on_first_hide()
        return False

    def show(self, path: str = "") -> None:
        was_shown = self.window.events.shown.is_set()
        self.window.show()                  # first: pywebview only loads pages in a window that's been shown
        self.window.restore()               # un-minimise
        if path:
            self.window.load_url(self.base + path.lstrip("/"))
        elif was_shown:
            self.reload()                   # never a black window from before (sleep, a game)
        try:
            self.window.on_top = True       # bring to front, then behave normally again
            self.window.on_top = False
        except Exception:
            pass

    def quit(self) -> None:
        self.quitting = True
        if self.window:
            self.window.destroy()

    def run(self, on_start=None) -> None:
        """Blocks (must be the main thread) until quit()."""
        webview.start(on_start, private_mode=False,
                      storage_path=str(cache.cache_dir().parent / "window"))
