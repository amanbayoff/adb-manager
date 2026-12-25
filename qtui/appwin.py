"""One phone app in its own window on the PC (scrcpy with a virtual display)."""
from PySide6.QtCore import QBuffer, QSize, Qt

import adbcore as core
import debloat
import shortcut
from i18n import t
from qtui.devices import field
from qtui.widgets import Table, add, label

RECENT = 6


class AppWinMixin:
    """Window methods."""
    def open_app(self, pkg):
        """Start the app in a window. The phone itself stays free."""
        s = self.need()
        if not s:
            return
        name, scale = self.app_label(pkg), self.devicePixelRatio()
        self.appwins = [p for p in self.appwins if p[1].poll() is None]
        busy = any(x == s for x, _ in self.appwins)  # sound comes once, with the first window

        def work():
            err, proc = core.scrcpy_app(s, pkg, name, self.cfg, scale, sound=not busy)
            if proc:
                self.later(self.appwins.append, (s, proc))
            return err

        def done(err):
            if err:
                core.log(f"{t('appwin.title')} {pkg}: {err}")
                return self.error(t("appwin.title"), t("appwin.fail", name=name) + "\n\n" + core.short(err, 400))
            core.log(f"{t('appwin.title')}: {name} ({pkg})")
            old = self.cfg.get("recent_apps")
            self.put("recent_apps", [pkg, *(x for x in (old if isinstance(old, list) else []) if x != pkg)][:RECENT])
            self.say(t("appwin.started", name=name))
            self.check_input(s)
        self.task(work, done, busy=t("appwin.busy", name=name))

    def app_shortcut(self, pkg):
        """Shortcut on the desktop with the app's own icon."""
        s = self.need()
        if not s:
            return
        if not shortcut.available():
            return self.info(t("short.btn"), t("short.exe"))
        data = QBuffer()
        data.open(QBuffer.OpenModeFlag.WriteOnly)
        img = self.app_icon(pkg, 256).toImage()
        img.setDevicePixelRatio(1)
        img.scaled(256, 256, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation).save(data, "PNG")
        name, png = self.app_label(pkg), bytes(data.data())
        self.task(lambda: shortcut.create(s, pkg, name, png, 256), lambda n: self.info(t("short.btn"), t("short.done", name=n)), busy=t("short.btn"))

    def pick_app(self):
        """Panel: apps of the phone that have an icon; a click opens one."""
        s = self.need()
        if not s:
            return
        p = self.panel(t("appwin.title"), 460)
        q = field(t("apps.find"))
        q.setClearButtonEnabled(True)
        p.table = Table([(t("col.name"), 0)], multi=False)
        p.table.setIconSize(QSize(36, 36))
        p.table.setHeaderHidden(True)
        p.table.setMinimumHeight(200)
        p.found, p.q = [], q
        p.note = label(t("wait.list"), "dim", wrap=True)
        add(p.body, label(t("appwin.pick"), "dim", wrap=True), q, p.note)
        p.body.addWidget(p.table, 1)

        def paint():
            text = q.text().strip().lower()
            old = self.cfg.get("recent_apps")
            old = [x for x in old if x in p.found] if isinstance(old, list) else []
            rest = sorted((x for x in p.found if x not in old), key=lambda x: self.app_label(x).lower())
            p.table.put([(x, [self.app_label(x)], None, self.app_icon(x, 36)) for x in old + rest
                         if text in f"{self.app_label(x)} {x}".lower()])

        def done(found):
            if not p.gone:
                p.found = found
                p.note.setText(t("apps.empty"))
                p.note.setVisible(not found)
                paint()
        p.icons = paint  # called when names and icons arrive
        q.textChanged.connect(lambda: paint())

        def go(it):
            pkg = p.table.id(it)
            p.dismiss()
            self.open_app(pkg)
        p.table.itemClicked.connect(lambda it, _: go(it))
        p.table.itemActivated.connect(lambda it, _: None if p.gone else go(it))
        self.load_icons(s)
        self.task(lambda: sorted((debloat.with_icon(s) or core._pm(s, "-3")) & core._pm(s, "-e")), done)
        q.setFocus()
