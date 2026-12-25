"""Main window: title bar, navigation, phone picker, pages, messages and background work."""
import os
import shutil
import threading

from PySide6.QtCore import QEvent, QPoint, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QGuiApplication, QIcon, QKeySequence, QPalette, QShortcut
from PySide6.QtWidgets import (QApplication, QCompleter, QFileDialog, QHBoxLayout, QLineEdit, QMenu, QPushButton, QStackedWidget,
                               QVBoxLayout, QWidget)

import adbcore as core
import i18n
import tools
from common import res
from i18n import t
from qtui import config, theme
from qtui.appwin import AppWinMixin
from qtui.apps import AppsPage
from qtui.camera import Cam, CameraPage
from qtui.devices import DevicesPage
from qtui.diag import DiagPage
from qtui.files import FilesPage
from qtui.journal import JournalPage
from qtui.mirror import MirrorPage
from qtui.overview import OverviewPage
from qtui.phone import PhoneMixin
from qtui.scenarios import ScenarioMixin
from qtui.settings import SettingsPage
from qtui.toolspage import ToolsPage
from qtui.transfer import TransferPage
from qtui.updates import UpdatesMixin
from qtui.widgets import NO_SAFE, Dialog, NavItem, SidePanel, add, bar, box, button, icon, label, line

POLL = 2000  # ms between background "adb devices" checks; 0 = off
NARROW = 1000  # px: below this the navigation shows icons only
NAV = [("overview", "home"), ("devices", "phone"), ("apps", "apps"), ("files", "folder"), ("mirror", "desktop"), ("camera", "camera"),
       ("transfer", "phone_arrow_right"), ("tools", "wrench"), ("diag", "heart_pulse"), ("journal", "document_text"),
       ("settings", "settings")]
PAGES = {"overview": OverviewPage, "devices": DevicesPage, "apps": AppsPage, "files": FilesPage, "mirror": MirrorPage, "camera": CameraPage, "tools": ToolsPage,
         "diag": DiagPage, "transfer": TransferPage, "journal": JournalPage, "settings": SettingsPage}


class TitleBar(QWidget):
    """Our row in the native title bar area: Windows still draws and handles its own three buttons (snap layouts work)."""
    def __init__(self, native):
        super().__init__()
        self.native = native
        self.setAttribute(NO_SAFE, False)

    def mousePressEvent(self, e):
        if self.native and e.button() == Qt.MouseButton.LeftButton:
            self.window().windowHandle().startSystemMove()

    def mouseDoubleClickEvent(self, e):
        if self.native:
            w = self.window()
            w.showNormal() if w.isMaximized() else w.showMaximized()


class Window(PhoneMixin, UpdatesMixin, AppWinMixin, ScenarioMixin, QWidget):
    done = Signal(object, object)  # (callback, result) from a worker thread to the window's thread

    def __init__(self):
        super().__init__()
        self.used = config.used()
        self.cfg = config.load()
        self.known = []
        self.devs, self.serial, self.polling, self.page, self.overlay, self.dead = [], None, False, "overview", None, False
        self.dev_error = ""
        self.dialog, self.queue = None, []  # message on screen; the ones waiting behind it
        self.busy, self.hint, self.pending = 0, "", False  # running tasks; status line text; a new look waits for them
        self.loglines, self.kept, self.pages, self.rec = [], {}, {}, None  # self.rec: (serial, process) of a screen recording
        self.phone_state()
        self.cam = Cam(self)
        self.setObjectName("win")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self.setAttribute(NO_SAFE, False)
        if core.WIN:
            self.setWindowFlags(self.windowFlags() | Qt.WindowType.ExpandedClientAreaHint | Qt.WindowType.NoTitleBarBackgroundHint)
        self.setWindowTitle(f"ADB Manager {core.VERSION}")
        self.setWindowIcon(QIcon(res("icon.png")))
        self.setMinimumSize(760, 520)
        room = QGuiApplication.primaryScreen().availableSize()
        self.resize(min(1180, room.width() - 40), min(760, room.height() - 60))
        self.root = QVBoxLayout(self)
        self.root.setContentsMargins(0, 0, 0, 0)
        self.main = None
        self.done.connect(self._finished)
        self.setAcceptDrops(True)
        core.on_log = lambda line: self.later(self.add_log, line)
        self.apply()
        QShortcut(QKeySequence("Ctrl+K"), self, activated=lambda: self.search.setFocus())
        QGuiApplication.styleHints().colorSchemeChanged.connect(self.system_theme)
        QApplication.instance().installEventFilter(self)
        self.timer = QTimer(self, interval=POLL or 1000, timeout=self.poll)
        self.finder = QTimer(self, interval=10_000, timeout=self.find_known)
        if POLL:
            self.timer.start()
            self.finder.start()
            self.poll()

    # --- look ---
    def dark(self):
        return self.cfg["theme"] == "dark" or self.cfg["theme"] == "system" and theme.system_dark()

    def system_theme(self):
        if self.cfg["theme"] == "system":
            self.apply_soon()

    def apply_soon(self):
        """apply() rebuilds every page: not under an open panel or question, and not while a task will still report to a page."""
        self.pending = True
        QTimer.singleShot(0, self._settle)  # not inside the clicked control either: apply() deletes it

    def _settle(self):
        if self.pending and not (self.dead or self.busy or self.overlay or self.dialog or self.queue):
            self.pending = False
            self.apply()

    def apply(self):
        """Language, theme, accent, font size and adb choice from self.cfg; rebuilds the window content."""
        i18n.LANG = self.cfg["lang"]
        theme.frame(self.cfg["theme"])
        theme.use(self.dark(), self.cfg["accent"])
        pal = QPalette()
        for role, c in ((QPalette.ColorRole.Window, "mica"), (QPalette.ColorRole.Base, "card"), (QPalette.ColorRole.Text, "fg"),
                        (QPalette.ColorRole.WindowText, "fg"), (QPalette.ColorRole.PlaceholderText, "dim")):
            pal.setColor(role, QColor(theme.C[c]))
        QApplication.setPalette(pal)
        QApplication.instance().setStyleSheet(theme.qss(self.cfg["font_size"]))
        self.setWindowOpacity(self.cfg["alpha"] / 100)
        core.ADB = self.cfg["adb"] == "path" and shutil.which("adb") or core.find_adb()
        self.build()

    def set(self, key, value):
        """One setting changed on the settings page: stored and visible at once."""
        if self.cfg[key] != value:
            self.cfg[key] = value
            config.save(self.cfg)
            self.apply_soon()

    def put(self, key, value):
        """A setting that changes nothing on the screen: only stored."""
        self.cfg[key] = value
        config.save(self.cfg)

    def build(self):
        for key, p in self.pages.items():
            self.kept[key] = p.keep()
        if self.main:
            self.main.hide()
            self.main.deleteLater()
        self.main, v = box()
        self.root.addWidget(self.main)
        v.addWidget(self.build_title())
        body, h = box(QHBoxLayout)
        v.addWidget(body, 1)
        h.addWidget(self.build_nav())
        layer, inner = box(name="layer", m=(28, 20, 28, 8))
        h.addWidget(layer, 1)
        self.stack = QStackedWidget()
        self.stack.setObjectName("clear")
        inner.addWidget(self.stack, 1)
        foot, fv = box(m=(0, 8, 0, 0), gap=6)
        self.progress = bar()
        self.status = label("", "dim")
        self.status.setSizePolicy(self.status.sizePolicy().Policy.Ignored, self.status.sizePolicy().verticalPolicy())
        add(fv, self.progress, self.status)
        inner.addWidget(foot)
        self.paint_busy()
        self.pages = {}
        self.narrow = None
        self.fit()
        self.show_page(self.page)
        self.paint_device()

    def build_title(self):
        bar = TitleBar(core.WIN)
        h = QHBoxLayout(bar)
        h.setContentsMargins(16, 0, 150 if core.WIN else 16, 0)  # 150: the native minimize/maximize/close buttons
        bar.setFixedHeight(48)
        logo = label("")
        pm = QIcon(res("icon.png")).pixmap(20, 20)
        logo.setPixmap(pm)
        self.search = QLineEdit()
        self.search.setPlaceholderText(t("search"))
        self.search.setMaximumWidth(360)
        self.search.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        names = {t("nav." + k): k for k, _ in NAV}
        comp = QCompleter(list(names), self.search)
        comp.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        comp.setFilterMode(Qt.MatchFlag.MatchContains)

        def go(name):
            self.show_page(names[name])
            QTimer.singleShot(0, self.search.clear)  # after the completer wrote its text
        comp.activated.connect(go)

        def enter():
            q = self.search.text().strip().lower()
            hit = next((n for n in names if q and q in n.lower()), None)
            if hit:
                go(hit)
            elif q:  # not a page: look for an app
                self.show_page("apps")
                self.pages["apps"].search(self.search.text().strip())
                QTimer.singleShot(0, self.search.clear)
        self.search.returnPressed.connect(enter)
        self.search.setCompleter(comp)
        if core.WIN:  # there Qt itself draws the icon and the title over this corner
            add(h, 150, None)
        else:
            add(h, logo, 6, label("ADB Manager"), None)
        h.addWidget(self.search, 4)
        h.addStretch(1)
        return bar

    def build_nav(self):
        self.nav_box, v = box(m=(6, 4, 6, 10), gap=3)
        self.pick = button("", name="", click=self.device_menu)
        self.pick.setFixedHeight(52)
        self.pick.setAccessibleName(t("nav.devices"))
        h = QHBoxLayout(self.pick)
        h.setContentsMargins(11, 0, 10, 0)
        h.setSpacing(10)
        self.pick_text, tl = box()
        self.pick_name, self.pick_state = label("", "b"), label("", "dim")
        add(tl, None, self.pick_name, self.pick_state, None)
        self.pick_arrow = icon("chevron_down", "dim", 16)
        self.pick_icon = icon("phone", "acc")
        add(h, self.pick_icon, self.pick_text, self.pick_arrow)
        h.setStretch(1, 1)
        for w in (self.pick_icon, self.pick_text, self.pick_arrow):
            w.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        add(v, self.pick, 6)
        self.nav = {}
        for key, ic in NAV:
            if key == "settings":
                add(v, None, line(), 3)
            self.nav[key] = NavItem(ic, t("nav." + key), lambda k=key: self.show_page(k))
            v.addWidget(self.nav[key])
        self.paint_parts()
        return self.nav_box

    def fit(self):
        narrow = self.width() < NARROW
        if narrow != self.narrow:
            self.narrow = narrow
            self.nav_box.setFixedWidth(56 if narrow else 248)
            for w in (self.pick_text, self.pick_arrow):
                w.setVisible(not narrow)
            for n in self.nav.values():
                n.set_compact(narrow)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if self.main:
            self.fit()

    def eventFilter(self, obj, e):  # focus frames in the navigation only for keyboard users
        if e.type() in (QEvent.Type.KeyPress, QEvent.Type.MouseButtonPress):
            self.setProperty("keys", e.type() == QEvent.Type.KeyPress)
        return False

    def show_page(self, key):
        self.page = key
        for k, n in self.nav.items():
            n.setChecked(k == key)
        if key not in self.pages:
            self.pages[key] = PAGES[key](self, key)
            self.stack.addWidget(self.pages[key])
            self.pages[key].restore(self.kept.pop(key, None))
            self.paint_busy()  # the new page's buttons
        self.stack.setCurrentWidget(self.pages[key])
        self.pages[key].shown()

    # --- messages, questions, side panel ---
    def panel(self, title, *a, closed=None, kind=SidePanel, **k):
        """The one side panel; opening another closes the first. kind: SidePanel or a class made from it."""
        if self.overlay:
            self.overlay.dismiss()

        def gone():
            self.overlay = None
            if closed:
                closed()
            self._settle()
        self.overlay = kind(self, title, *a, closed=gone, **k)
        return self.overlay

    def _dialog(self, *a, **k):
        """One message at a time; the next waits until this one is answered."""
        self.queue.append((a, k))
        if not self.dialog:
            self._next_dialog()

    def _next_dialog(self):
        if self.dead or not self.queue:
            return self._settle()
        a, k = self.queue.pop(0)

        def gone():
            self.dialog = None
            QTimer.singleShot(0, lambda: None if self.dialog else self._next_dialog())  # after the pressed button's action
        self.dialog = Dialog(self, *a, closed=gone, **k)

    def info(self, title, text):
        self._dialog(title, text, [(t("ok"), "acc", None)])

    error = info

    def ask(self, title, text, yes_text, yes, danger=False):
        """yes() runs only after the main button. A dangerous question starts on "Cancel": Enter must not confirm it."""
        self._dialog(title, text, [(t("cancel"), "", None), (yes_text, "danger" if danger else "acc", yes)], focus=0 if danger else 1)

    def choose_from(self, title, text, options):
        """options: [(text, action)], the last one is the main button; "Cancel" is added."""
        self._dialog(title, text, [(t("cancel"), "", None)] + [(tx, "acc" if i == len(options) - 1 else "", fn) for i, (tx, fn) in enumerate(options)])

    def open_files(self, title, flt=""):
        return QFileDialog.getOpenFileNames(self, title, "", flt)[0]

    def open_file(self, title, flt=""):
        return QFileDialog.getOpenFileName(self, title, "", flt)[0]

    def save_file(self, title, name, flt=""):
        return QFileDialog.getSaveFileName(self, title, name, flt)[0]

    def pick_folder(self, title):
        return QFileDialog.getExistingDirectory(self, title)

    def guide(self):
        p = self.panel(t("guide.title"))
        for i in range(1, 6):
            f, h = box(QHBoxLayout, "card", (14, 12, 14, 12), 12)
            add(h, label(str(i), "h2"), label(t(f"guide.{i}"), wrap=True))
            h.setStretch(1, 1)
            p.body.addWidget(f)
        p.body.addStretch(1)

    # --- background work ---
    def later(self, fn, *a):
        """fn(*a) in the window's thread; callable from any thread."""
        try:
            self.done.emit(lambda _: fn(*a), None)
        except (RuntimeError, TypeError):  # window already closed (PySide raises either)
            pass

    def run(self, fn, then):
        """Quiet work: fn() in a thread, then(result) in the window's thread. An exception arrives as the result."""
        def work():
            try:
                r = fn()
            except Exception as e:  # shown by the caller; the window must stay alive
                r = e
            try:
                self.done.emit(then, r)
            except (RuntimeError, TypeError):  # window already closed (PySide raises either)
                pass
        threading.Thread(target=work, daemon=True).start()

    def _finished(self, then, r):
        if not self.dead:
            then(r)

    def task(self, work, done=None, busy=""):
        """Work the user waits for: action buttons are off and the status line shows busy. done(result) only after success."""
        self.busy += 1
        busy = busy.rstrip("…")
        if busy:
            core.log(t("busy", what=busy))
            self.hint = t("busy", what=busy)
        self.paint_busy()

        def fin(r):
            self.busy -= 1
            self.hint = ""
            if isinstance(r, Exception):
                self.hint = str(r) if str(r).startswith(t("error")) else t("error.x", e=r)
                core.log(self.hint)
            self.paint_busy()
            if done and not isinstance(r, Exception):
                done(r)
            self._settle()
        self.run(work, fin)

    def btn(self, text, ic=None, name="", click=None):
        """Button of an adb action: off while a task runs (see enable)."""
        b = button(text, ic, name, click)
        b.setProperty("act", True)
        b.setEnabled(not self.busy)
        return b

    def enable(self, b, on):
        """Turn an action button on or off; a running task still keeps it off."""
        b.setProperty("off", not on)
        b.setEnabled(on and not self.busy)

    def paint_busy(self):
        for b in self.findChildren(QPushButton):
            if b.property("act"):
                b.setEnabled(not self.busy and not b.property("off"))
        self.progress.setRange(0, 0 if self.busy else 100)
        self.progress.setVisible(bool(self.busy))
        self.say(self.hint)

    def say(self, text):
        """Status line under the page."""
        self.status.setText(text)
        self.status.setToolTip(text)

    def step(self, i, n, text=""):
        """Progress of a running task."""
        self.progress.setRange(0, max(n, 1))
        self.progress.setValue(i)
        if text:
            self.say(text)

    def add_log(self, line):
        self.loglines = self.loglines[-999:] + [line]
        for p in self.pages.values():
            p.log_line(line)

    # --- phones ---
    def poll(self):
        if self.polling or self.busy:
            return
        if not core.ADB:
            core.ADB = core.find_adb()
        if not core.ADB:
            self.set_devices([], t("adb.missing"))
            return
        self.polling = True
        self.run(core.devices, self.polled)

    def polled(self, r):
        self.polling = False
        if isinstance(r, Exception):
            self.set_devices([], t("adb.server", e=r))
        else:
            self.set_devices(r)

    def set_devices(self, devs, error=""):
        if (devs, error) == (self.devs, self.dev_error):
            return
        if error and error != self.dev_error:
            core.log(error)
        self.devs, self.dev_error = devs, error
        old, new = {d[0] for d in self.known}, {d[0] for d in devs}
        for x in sorted(new - old):
            core.log(t("poll.on", s=x))
        for x in sorted(old - new):
            core.log(t("poll.off", s=x))
        self.forget([d[0] for d in self.known if d not in devs])
        self.known = devs
        if self.serial not in [d[0] for d in devs]:  # keep the choice; else the first ready phone
            self.serial = next((d[0] for d in devs if d[1] == "device"), devs[0][0] if devs else None)
        self.paint_device()

    def choose(self, serial):
        self.serial = serial
        self.paint_device()

    def device(self):
        """(serial, state, model) of the chosen phone or None."""
        return next((d for d in self.devs if d[0] == self.serial), None)

    def ready(self):
        """Serial of the chosen phone if adb can work with it, else None."""
        d = self.device()
        return d[0] if d and d[1] == "device" else None

    def need(self):
        """ready(), telling the user what to do when there is none."""
        s = self.ready()
        if not s:
            self.info("ADB Manager", self.device_hint())
        return s

    def device_hint(self):
        st = (self.device() or (0, None))[1]
        if self.dev_error:
            return t("adb.missing.text", dir=core.base_dir()) if not core.ADB else self.dev_error
        return t("hint." + (st or "none")) if st in (None, "device", "unauthorized", "offline") else t("hint.other", st=st)

    @staticmethod
    def state_text(st):
        return (t("state." + st) if f"state.{st}" in i18n.T else st or t("state.none")).capitalize()

    def paint_device(self):
        d = self.device()
        name = d and self.phone_name(d) or t("state.none").capitalize()
        state = self.state_text(d[1]) + " · " + core.conn_type(d[0]) if d else self.dev_error or t("guide.btn")
        self.pick.setToolTip(f"{name}\n{state}")
        self.pick_state.setObjectName("ok" if d and d[1] == "device" else "warn" if d else "err" if self.dev_error else "dim")
        self.pick_state.style().polish(self.pick_state)
        for w, text in ((self.pick_name, name), (self.pick_state, ("● " if d else "") + state)):  # 155: the room between the two icons
            w.setText(w.fontMetrics().elidedText(text, Qt.TextElideMode.ElideRight, 155))
        for p in self.pages.values():
            p.device_changed(d)

    def menu(self):
        """Empty rounded menu; pop(menu) shows it under anchor or at a global point."""
        m = QMenu(self)
        m.setWindowFlags(m.windowFlags() | Qt.WindowType.FramelessWindowHint | Qt.WindowType.NoDropShadowWindowHint)
        m.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        m.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.popup = m
        return m

    @staticmethod
    def pop(m, anchor):
        m.popup(anchor.mapToGlobal(QPoint(0, anchor.height() + 4)) if isinstance(anchor, QWidget) else anchor)

    def device_menu(self):
        m = self.menu()
        for d in self.devs:
            s, st, _ = d
            a = m.addAction(f"{self.phone_name(d)}   {self.state_text(st)} · {core.conn_type(s)}".replace("&", "&&"), lambda s=s: self.choose(s))
            if s == self.serial:
                a.setIcon(QIcon(theme.pix("checkmark", "acc", 16)))
        if self.devs:
            m.addSeparator()
        m.addAction(QIcon(theme.pix("arrow_sync", size=16)), t("find.phone"), self.poll)
        m.addAction(QIcon(theme.pix("question_circle", size=16)), t("guide.btn"), self.guide)
        self.pop(m, self.pick)

    # --- files dropped on the window ---
    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e):
        paths = [u.toLocalFile() for u in e.mimeData().urls()]
        QTimer.singleShot(50, lambda: self.dropped(paths))  # the drag source must not wait for our question

    def dropped(self, paths):
        good = [p for p in paths if p.lower().endswith((".apk",) + tools.BUNDLE_EXT) and os.path.isfile(p)]
        if not good:
            return self.info(t("title.apk"), t("drop.bad"))
        s = self.need()
        if s:
            self.ask_install(s, good)

    def closeEvent(self, e):
        self.dead = True
        self.timer.stop()
        self.finder.stop()
        if self.overlay:
            self.overlay.dismiss()
        for p in self.pages.values():
            p.closing()
        self.cam.close()
        if self.rec:  # the adb client only; the phone stops screenrecord itself within 3 minutes
            self.rec[1].kill()
        core.on_log = None
        QApplication.instance().removeEventFilter(self)
        if self.cfg["kill_adb"] and core.ADB:
            core.run(["kill-server"], timeout=5)
        super().closeEvent(e)
