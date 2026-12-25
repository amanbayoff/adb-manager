"""Window methods that work with the chosen phone: actions, power menu, installing, names and pictures."""
import os
import re
import time

from PySide6.QtGui import QIcon

import adbcore as core
import tools
from common import ICON_RETRY
from i18n import t
from qtui.theme import pix
from qtui.widgets import letter, picture


def gone(out):
    """adb's answer means that the phone is no longer there."""
    return "not found" in out or "offline" in out


def why(out):
    """adb's error in words for the user."""
    return t("input.short") if "INJECT_EVENTS" in out else t("phone.gone") if gone(out) else t("act.timeout") if "timed out" in out else t("fail.short", e=core.short(out))


class PhoneMixin:
    def phone_state(self):
        """Everything read from phones this session, by serial."""
        self.info_of = {}  # serial: ([(label, value)], battery %, (used, total) bytes)
        self.names = {}  # serial: the commercial name
        self.pics = {}  # serial: ("wait" | "ok" | "live" | "none" | "offline" | "error", path)
        self.images = {}  # (serial, pkg, size): QPixmap
        self.input_told, self.finding, self.wifi_off, self.wifi_seen = set(), False, False, {}  # wifi_off: the user disconnected
        self.appwins = []  # (serial, process) of the apps open in a window
        self.vers, self.sizes = {}, {}  # serial: {pkg: version}; (serial, pkg): bytes
        self.facts = {}  # serial: core.read_info(): sizes, dates, source
        self.labels = {}  # serial: ({pkg: label}, {pkg: icon path}) from the helper
        self.icons_busy, self.icons_ok, self.icons_try, self.icons_told = set(), set(), {}, False

    def forget(self, serials):
        """Phones that went away: another state may come back with the same serial."""
        for s in serials:
            for d in (self.info_of, self.pics):
                d.pop(s, None)
            self.forget_apps(s)

    def forget_apps(self, s):
        """Versions and sizes of a phone's apps are read again."""
        self.vers.pop(s, None)
        self.sizes = {k: v for k, v in self.sizes.items() if k[0] != s}

    def phone_name(self, d):
        return self.names.get(d[0]) or d[2] or d[0]

    def app_label(self, pkg):
        return self.labels.get(self.serial, ({}, {}))[0].get(pkg) or core.app_name(pkg)

    def load_info(self, s, then=None):
        """Model, battery and storage of a phone, quietly in the background."""
        def done(r):
            if isinstance(r, Exception):
                core.log(t("error.x", e=r))
            elif s in [d[0] for d in self.devs]:
                self.info_of[s] = r
                name = dict(zip((k for k, _ in core.PROPS), (v for _, v in r[0]))).get("model")
                if name and name != "—":
                    self.names[s] = name
                self.paint_device()
            if then:
                then()
        self.run(lambda: (core.device_info(s), core.battery(s), core.storage(s)), done)

    # --- one action ---
    @staticmethod
    def result(title, ok, out):
        """Log line of one action."""
        core.log(f"{title}: " + ("OK" if ok else t("fail", e=core.short(out))))

    def run_act(self, title, fn, *a, done=None):
        """One adb action, fn(*a) -> (ok, output): log it, show the error, optional done()."""
        def work():
            ok, out = fn(*a)
            self.result(title, ok, out)
            return ok, out

        def fin(r):
            if not r[0]:
                self.error(title, why(r[1]))
                if gone(r[1]):
                    self.poll()
            elif done:
                done()
        self.task(work, fin, busy=title)

    def report(self, title, fails):
        """Failures of an action on several things: [(name, adb output)]."""
        if any(gone(out) for _, out in fails):
            self.poll()
        if fails:
            self.error(title, t("fail.n", n=len(fails)) + "\n\n" + "\n".join(f"{n}: {core.short(out)}" for n, out in fails[:10]))

    def check_input(self, s):
        """A window of the phone is open: if the phone ignores mouse and keyboard, say which switch is missing."""
        def done(blocked):
            if blocked is True and s not in self.input_told:
                self.input_told.add(s)
                core.log(t("input.short"))
                self.ask(t("input.title"), t("input.text"), t("input.open"),
                         lambda: self.run_act(t("input.open"), core.open_settings, s, "APPLICATION_DEVELOPMENT_SETTINGS"))
        self.run(lambda: core.input_blocked(s), done)

    # --- known phones on Wi-Fi ---
    def find_known(self):
        """Every few seconds: a phone used over Wi-Fi before comes back by itself, also with a new port."""
        cfg = self.cfg
        if self.finding or self.busy or self.wifi_off or not (core.ADB and cfg["wifi_auto"] and cfg["keep_history"]):
            return
        old = cfg.get("wifi_names")
        names = [x for x in old if isinstance(x, str)] if isinstance(old, list) else []
        serials = [d[0] for d in self.devs]
        if not names and not any(core.conn_type(x) != "USB" for x in serials):
            return
        self.finding = True

        def done(r):
            self.finding = False
            if isinstance(r, Exception) or self.wifi_off:
                return
            here, new = r
            wifi = [n for n in here if n not in names and not any(core.conn_type(x) == "USB" and x in n for x in serials)]
            if wifi and cfg["keep_history"] and cfg.get("wifi_names") is old:  # else the list was cleared meanwhile
                self.put("wifi_names", (wifi + names)[:10])
            for a in new:
                core.log(t("wifi.back", a=a))
            if new:
                self.poll()
        self.run(lambda: tools.wifi_look(names, serials, self.wifi_seen), done)

    # --- «Действия с телефоном» ---
    def power_menu(self, anchor):
        if not self.need():
            return
        m = self.menu()

        def group(key):
            m.addAction(t(key)).setEnabled(False)

        def item(key, ic, fn, color="fg"):
            return m.addAction(QIcon(pix(ic, color, 16)), t(key), fn)
        group("pw.screen")
        item("pw.on", "eye", lambda: self.press("pw.on", core.WAKE))
        item("pw.off", "eye_off", lambda: self.press("pw.off", core.SLEEP))
        m.addSeparator()
        group("reboot.title")
        for mode, ic in (("", "arrow_clockwise"), ("recovery", "wrench"), ("bootloader", "window_console"), ("fastboot", "usb")):
            item("reboot." + (mode or "normal"), ic, lambda mode=mode: self.reboot(mode))
        m.addSeparator()
        m.setDefaultAction(item("pw.shutdown", "power", self.shutdown, "err"))  # :default is red in the style sheet
        self.pop(m, anchor)

    def press(self, key, code):
        """Send one key press; key: i18n name of the action."""
        s = self.need()
        if s:
            self.run_act(t(key), core.key, s, code)

    def reboot(self, mode):
        s, name = self.need(), t("reboot." + (mode or "normal"))
        if s:
            self.ask(t("reboot.title"), t("reboot.ask", mode=name) + ("\n\n" + t("reboot.back") if mode else ""), t("reboot.do"),
                     lambda: self.run_act(t("reboot.log", mode=name), core.reboot, s, mode, done=self.poll), danger=True)

    def shutdown(self):
        s = self.need()
        if s:
            self.ask(t("pw.ask"), t("pw.ask.text", name=self.phone_name(self.device())), t("pw.do"),
                     lambda: self.run_act(t("pw.shutdown"), core.power_off, s, done=self.poll), danger=True)

    # --- things used on several pages ---
    def screenshot(self):
        s = self.need()
        dest = s and self.save_file(t("shot.save"), time.strftime("screen_%Y%m%d_%H%M%S.png"), "PNG (*.png)")
        if dest:
            def done():
                core.log(t("shot.saved", p=dest))
                self.say(t("shot.saved", p=dest))
            self.run_act(t("screenshot"), core.screenshot, s, dest, done=done)

    def clear_cache(self):
        """All apps' caches; the report compares the used space before and after."""
        s, title, m = self.need(), t("cache.clear"), {}
        if not s:
            return

        def work():
            ok, out, *m["r"] = core.clear_all_caches(s)
            return ok, out

        def done():
            freed, before, after = m["r"]
            text = t("cache.nodf") if freed is None else t("cache.report", x=t("mb", n=freed / 1e6), y=t("gb", n=before / 1e9),
                                                             z=t("gb", n=after / 1e9))
            core.log(f"{title}: {text}")
            self.info(title, text)
            self.load_info(s)
        self.ask(title, t("cache.ask"), t("do.clear"), lambda: self.run_act(title, work, done=done))

    def dump_log(self):
        s = self.need()
        path = s and self.save_file(t("dump.save"), time.strftime("logcat-%Y%m%d-%H%M%S.txt"), "TXT (*.txt)")
        if path:
            self.run_act(t("dump.save"), core.log_dump, s, path, done=lambda: self.info(t("dump.save"), t("dump.done", path=path)))

    def write_file(self, path, text):
        try:
            with open(path, "w", encoding="utf-8") as f:
                f.write(text)
        except OSError as e:
            return self.error("ADB Manager", t("error.x", e=e))
        core.log(t("dump.done", path=path))
        self.say(t("dump.done", path=path).replace("\n", " "))

    # --- installing apps ---
    def install(self):
        s = self.need()
        paths = s and self.open_files(t("apk.pick"), "APK, XAPK, APKS (*.apk *.xapk *.apks *.apkm)")
        if not paths:
            return
        one, many = [list(paths)], [[p] for p in paths]
        if len(paths) > 1 and all(p.lower().endswith(".apk") for p in paths):  # parts of one app, or several apps?
            self.choose_from(t("title.apk"), t("apk.which", n=len(paths)), [
                (t("apk.parts"), lambda: self.install_paths(s, one)), (t("apk.separate"), lambda: self.install_paths(s, many))])
        else:
            self.install_paths(s, many)

    def install_folder(self):
        s = self.need()
        folder = s and self.pick_folder(t("apk.folder"))
        if not folder:
            return
        try:
            paths = tools.folder_apps(folder)
        except OSError as e:
            return self.error(t("title.apk"), t("error.x", e=e))
        if not paths:
            return self.info(t("title.apk"), t("apk.folder.none"))
        self.ask_install(s, paths)

    def ask_install(self, s, paths):
        names = "\n".join(os.path.basename(p) for p in paths[:15]) + (t("more", n=len(paths) - 15) if len(paths) > 15 else "")
        self.ask(t("title.apk"), t("apk.folder.ask", n=len(paths)) + "\n\n" + names, t("do.install"),
                 lambda: self.install_paths(s, [[p] for p in paths]))

    def install_paths(self, s, groups):
        """groups: lists of files that make one app (one bundle file, one APK, or split parts)."""
        def work():
            res = []
            for i, g in enumerate(groups, 1):
                name = ", ".join(os.path.basename(p) for p in g)
                if len(groups) > 1:
                    self.later(self.step, i - 1, len(groups), t("apk.progress", i=i, n=len(groups), name=name))
                ok, out = tools.install_file(s, g[0]) if len(g) == 1 else core.install_apk(s, *g)
                self.result(f"{t('title.install')} {name}", ok, out)
                res.append((name, ok, out))
            return res

        def done(res):  # new or updated apps: ask versions and sizes again
            self.forget_apps(s)
            fails = [(name, out) for name, ok, out in res if not ok]
            if len(res) == 1:
                self.report(t("title.apk"), fails)
                if not fails:
                    self.info(t("title.apk"), t("apk.done", name=res[0][0]))
            else:  # one line per file
                if any(gone(out) for _, out in fails):
                    self.poll()
                lines = [f"✓ {name}" if ok else f"✗ {name}: {core.short(out, 120)}" for name, ok, out in res]
                self.info(t("title.apk"), t("apk.report", ok=len(res) - len(fails), n=len(res)) + "\n\n" + "\n".join(lines[:30]))
            self.reload_apps()
        self.task(work, done, busy=t("title.apk"))

    def load_icons(self, s, force=False):
        """App names and icons from the helper, in the background. A phone that gave nothing is asked again
        (not before ICON_RETRY s pass, unless force): one failed run must not last until restart."""
        if s in self.icons_busy or not force and (s in self.icons_ok or time.monotonic() - self.icons_try.get(s, -ICON_RETRY) < ICON_RETRY):
            return
        dest = os.path.join(core.cache_dir("icons"), re.sub(r"[^\w.-]", "_", s))
        if not self.labels.get(s):  # last session's names and icons at once; the helper refreshes them
            self.labels[s] = core.read_index(dest) or ({}, {})
            self.facts[s] = core.read_info(dest)
        self.icons_try[s] = time.monotonic()
        self.icons_busy.add(s)
        self.icons_changed()

        def done(r):
            ok, out, res = (False, str(r), None) if isinstance(r, Exception) else r
            self.icons_busy.discard(s)
            if res:
                self.labels[s] = res
                self.facts[s] = core.read_info(dest)
                self.icons_ok.add(s)
            self.icons_changed()
            if not ok and not self.icons_told:  # once per session: the list works without icons
                self.icons_told = True
                self.info(t("helper.title"), (t("helper.missing") if out == "missing" else t("fail.short", e=core.short(out)))
                          + "\n\n" + t("helper.text", p=os.path.dirname(core.helper_apk())))
        self.run(lambda: core.app_icons(s, dest), done)

    def app_icon(self, pkg, size):
        """Icon of an app of the chosen phone, else a tile with its letter."""
        key = self.serial, pkg, size
        if key not in self.images:
            path = self.labels.get(self.serial, ({}, {}))[1].get(pkg)
            self.images[key] = path and picture(path, size) or letter(self.app_label(pkg), pkg, size)
        return self.images[key]

    def icons_changed(self):
        self.images.clear()
        if hasattr(self.overlay, "icons"):  # an open panel with a list of apps
            self.overlay.icons()
        if "apps" in self.pages:
            self.pages["apps"].icons_changed()

    def reload_apps(self):
        """The app list is out of date: the open page reads it now, else when the user comes back to it."""
        p = self.pages.get("apps")
        if p:
            p.loaded = None
            if self.page == "apps":
                p.shown()

    # --- picture of the phone ---
    def load_picture(self, s, then):
        """Picture of the model from Wikipedia, asked once per phone this session; without one, its screen."""
        if s in self.pics:
            return
        self.pics[s] = ("wait", None)

        def work():
            try:
                r = core.device_image(s)
            except Exception as e:  # the phone is gone, a cut-off download, a disk error
                core.log(t("error.x", e=e))
                r = ("error", None)
            return r if r[0] == "ok" else self.grab_screen(s) or r
        self.run(work, lambda r: self.got_picture(s, r, then))

    def got_picture(self, s, r, then):
        if isinstance(r, Exception):
            r = ("error", None)
        if r and s in [d[0] for d in self.devs]:
            self.pics[s] = r
        then()

    def refresh_screen(self, s, then):
        self.run(lambda: self.grab_screen(s), lambda r: self.got_picture(s, r, then))

    @staticmethod
    def grab_screen(s):
        """("live", png of the phone's screen) or None."""
        dest = os.path.join(core.cache_dir("images"), "screen-" + re.sub(r"[^\w.-]", "_", s) + ".png")
        try:
            ok, _ = core.screen_png(s, dest)
        except OSError:
            return None
        return ("live", dest) if ok and os.path.isfile(dest) else None
