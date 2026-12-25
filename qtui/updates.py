"""Window methods for the program itself: first start, updates, missing parts."""
import http.client
import os
import subprocess
import sys
import time
import urllib.error

from PySide6.QtCore import QTimer

import adbcore as core
import components
import i18n
import updater
from i18n import t
from qtui.parts import PartsPanel


def frozen():
    """The built Windows program, not a run from source."""
    return core.WIN and getattr(sys, "frozen", False)


class UpdatesMixin:
    def startup(self):
        """Once after the window is shown."""
        core.log(t("log.start", v=core.VERSION))
        if core.WIN:
            self.cam.look()  # an installed camera is in Windows' list while the program is open
        updated = self.used and self.cfg.get("seen_version") != core.VERSION
        if self.cfg.get("seen_version") != core.VERSION:
            self.put("seen_version", core.VERSION)
        if updated and core.VERSION in updater.WHATS_NEW:
            self.info(t("whatsnew.title", v=core.VERSION), updater.WHATS_NEW[core.VERSION][i18n.LANG])
        if frozen():
            if not self.used:  # first start: how to connect a phone
                QTimer.singleShot(800, self.guide)
            if core.missing_parts() and self.cfg.get("parts_asked") != core.VERSION:  # only the exe was replaced
                self.put("parts_asked", core.VERSION)
                self.ask(t("parts.title"), t("parts.text", parts=", ".join(core.missing_parts())), t("do.install"),
                         lambda: self.task(core.run_setup, lambda _: self.close(), busy=t("parts.busy")))
            components.cleanup()
            if self.cfg["auto_update"] and components.due(self.cfg["comp_checked"]):
                self.run(lambda: components.check(("scrcpy", "adb")), self.parts_seen)
        if self.cfg["auto_update"]:  # silent unless there is something new
            self.run(core.check_update, lambda r: self.offer_update(r) if isinstance(r, tuple) else None)

    # --- scrcpy, adb and other parts ---
    def parts_seen(self, items):
        """Remember whether a newer part waits. No answer from a site: ask again at the next start."""
        if isinstance(items, Exception) or any(x["state"] == "error" for x in items if x["id"] in ("scrcpy", "adb")):
            return
        self.cfg["comp_checked"] = int(time.time())
        self.put("comp_new", any(x["state"] in ("new", "missing") for x in items if x["id"] in ("scrcpy", "adb")))
        self.paint_parts()

    def paint_parts(self):
        self.nav["settings"].set_dot(self.cfg["comp_new"], t("comp.has"))
        if "settings" in self.pages:
            self.pages["settings"].paint_parts()

    def parts(self):
        return self.panel(t("comp.title"), width=520, kind=PartsPanel)

    def check_update(self):
        self.task(core.check_update, lambda r: self.offer_update(r) if isinstance(r, tuple)
                  else self.info(t("upd.title"), t("upd." + r, v=core.VERSION)), busy=t("upd.busy"))

    def offer_update(self, r):
        ver, url = r

        def go():
            core.log(t("upd.log", v=ver))
            if frozen() and url.endswith(".exe"):
                self.task(lambda: self.delta_update(url), self.restart, busy=t("upd.download"))
            else:  # from source: the release page in the browser
                self.task(lambda: core.download_update(url), lambda quit_: quit_ and self.close(), busy=t("upd.download"))
        self.ask(t("upd.offer.title"), t("upd.offer", new=ver, v=core.VERSION), t("upd.do"), go)

    def delta_update(self, url):
        """Worker thread: only the changed parts; the whole exe if the release has no manifest."""
        try:
            got, size = updater.update(url, sys.executable, os.path.join(core.data_dir(), "update-cache"),
                                       lambda d, n: self.later(self.step, d, n))
        except urllib.error.HTTPError as e:
            if e.code != 404:
                raise
            core.log(t("upd.nomanifest"))
            return core.download_update(url) and "exit"
        except (OSError, http.client.HTTPException) as e:  # network gone mid-way; parts already saved stay
            raise RuntimeError(t("upd.net", e=e)) from e
        core.log(t("upd.got", got=got / 1e6, size=size / 1e6, saved=(size - got) / 1e6))
        return "restart"

    def restart(self, how):
        if how == "restart":
            subprocess.Popen([sys.executable], close_fds=True,
                             env=dict(os.environ, PYINSTALLER_RESET_ENVIRONMENT="1"))  # unpack the new exe fresh
        if how:
            self.close()
