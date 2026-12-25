"""Main window: title bar, navigation, phone picker, pages and background work."""
import shutil
import threading

from PySide6.QtCore import QEvent, QPoint, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QGuiApplication, QIcon, QKeySequence, QPalette, QShortcut
from PySide6.QtWidgets import QApplication, QCompleter, QHBoxLayout, QLineEdit, QMenu, QStackedWidget, QVBoxLayout, QWidget

import adbcore as core
import i18n
from common import res
from i18n import t
from qtui import config, theme
from qtui.pages import SettingsPage, SoonPage
from qtui.widgets import NO_SAFE, Dialog, NavItem, SidePanel, add, box, button, icon, label, line

POLL = 2000  # ms between background "adb devices" checks; 0 = off
NARROW = 1000  # px: below this the navigation shows icons only
NAV = [("overview", "home"), ("devices", "phone"), ("apps", "apps"), ("files", "folder"), ("mirror", "desktop"),
       ("transfer", "phone_arrow_right"), ("tools", "wrench"), ("diag", "heart_pulse"), ("journal", "document_text"),
       ("settings", "settings")]
PAGES = {"settings": SettingsPage}  # stage 3 adds the others; until then SoonPage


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


class Window(QWidget):
    done = Signal(object, object)  # (callback, result) from a worker thread to the window's thread

    def __init__(self):
        super().__init__()
        self.cfg = config.load()
        self.devs, self.serial, self.polling, self.page, self.overlay, self.dead = [], None, False, "overview", None, False
        self.dev_error = ""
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
        self.apply()
        QShortcut(QKeySequence("Ctrl+K"), self, activated=lambda: self.search.setFocus())
        QGuiApplication.styleHints().colorSchemeChanged.connect(self.system_theme)
        QApplication.instance().installEventFilter(self)
        self.timer = QTimer(self, interval=POLL or 1000, timeout=self.poll)
        if POLL:
            self.timer.start()
            self.poll()

    # --- look ---
    def dark(self):
        return self.cfg["theme"] == "dark" or self.cfg["theme"] == "system" and theme.system_dark()

    def system_theme(self):
        if self.cfg["theme"] == "system":
            self.apply()

    def apply(self):
        """Language, theme, accent, font size and adb choice from self.cfg; rebuilds the window content."""
        i18n.LANG = self.cfg["lang"]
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
            QTimer.singleShot(0, self.apply)  # not inside the clicked control: apply() deletes it

    def build(self):
        if self.overlay:
            self.overlay.dismiss()
        if self.main:
            self.main.hide()
            self.main.deleteLater()
        self.main, v = box()
        self.root.addWidget(self.main)
        v.addWidget(self.build_title())
        body, h = box(QHBoxLayout)
        v.addWidget(body, 1)
        h.addWidget(self.build_nav())
        layer, inner = box(name="layer", m=(28, 20, 28, 20))
        h.addWidget(layer, 1)
        self.stack = QStackedWidget()
        self.stack.setObjectName("clear")
        inner.addWidget(self.stack)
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
        self.search.returnPressed.connect(enter)
        self.search.setCompleter(comp)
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
        return self.nav_box

    def fit(self):
        narrow = self.width() < NARROW
        if narrow != self.narrow:
            self.narrow = narrow
            self.nav_box.setFixedWidth(56 if narrow else 232)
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
            self.pages[key] = PAGES.get(key, SoonPage)(self, key)
            self.stack.addWidget(self.pages[key])
        self.stack.setCurrentWidget(self.pages[key])

    # --- overlays ---
    def _overlay(self, make):
        if self.overlay:
            self.overlay.dismiss()
        o = self.overlay = make()

        def gone():
            if self.overlay is o:
                self.overlay = None
        o.destroyed.connect(gone)
        old = o.closed
        o.closed = lambda: (gone(), old and old())
        return o

    def panel(self, title, width=420, closed=None):
        return self._overlay(lambda: SidePanel(self, title, width, closed))

    def ask(self, title, text, yes_text, yes, danger=False):
        return self._overlay(lambda: Dialog(self, title, text, yes_text, yes, danger))

    def guide(self):
        p = self.panel(t("guide.title"))
        for i in range(1, 6):
            f, h = box(QHBoxLayout, "card", (14, 12, 14, 12), 12)
            add(h, label(str(i), "h2"), label(t(f"guide.{i}"), wrap=True))
            h.setStretch(1, 1)
            p.body.addWidget(f)
        p.body.addStretch(1)

    # --- background work ---
    def run(self, fn, then):
        """fn() in a thread, then(result) in the window's thread. An exception is logged and arrives as the result."""
        def work():
            try:
                r = fn()
            except Exception as e:  # shown by the caller; the window must stay alive
                r = e
            try:
                self.done.emit(then, r)
            except RuntimeError:  # window already closed
                pass
        threading.Thread(target=work, daemon=True).start()

    def _finished(self, then, r):
        if not self.dead:
            then(r)

    # --- phones ---
    def poll(self):
        if self.polling:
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
            self.set_devices([], str(r))
        else:
            self.set_devices(r)

    def set_devices(self, devs, error=""):
        if (devs, error) == (self.devs, self.dev_error):
            return
        if error and error != self.dev_error:
            core.log(error)
        self.devs, self.dev_error = devs, error
        if self.serial not in [d[0] for d in devs]:  # keep the choice; else the first ready phone
            self.serial = next((d[0] for d in devs if d[1] == "device"), devs[0][0] if devs else None)
        self.paint_device()

    def choose(self, serial):
        self.serial = serial
        self.paint_device()

    def device(self):
        """(serial, state, model) of the chosen phone or None."""
        return next((d for d in self.devs if d[0] == self.serial), None)

    @staticmethod
    def state_text(st):
        return (t("state." + st) if f"state.{st}" in i18n.T else st or t("state.none")).capitalize()

    def paint_device(self):
        d = self.device()
        name = d and (d[2] or d[0]) or t("state.none").capitalize()
        state = self.state_text(d[1]) + " · " + core.conn_type(d[0]) if d else self.dev_error or t("guide.btn")
        self.pick_name.setText(self.fontMetrics().elidedText(name, Qt.TextElideMode.ElideRight, 140))
        self.pick_state.setText(self.fontMetrics().elidedText(("● " if d else "") + state, Qt.TextElideMode.ElideRight, 150))
        self.pick_state.setObjectName("ok" if d and d[1] == "device" else "warn" if d else "err" if self.dev_error else "dim")
        self.pick_state.style().polish(self.pick_state)
        self.pick.setToolTip(f"{name}\n{state}")
        for p in self.pages.values():
            p.device_changed(d)

    def device_menu(self):
        m = QMenu(self)
        m.setWindowFlags(m.windowFlags() | Qt.WindowType.FramelessWindowHint | Qt.WindowType.NoDropShadowWindowHint)
        m.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        for s, st, model in self.devs:
            a = m.addAction(f"{model or s}   {self.state_text(st)} · {core.conn_type(s)}".replace("&", "&&"), lambda s=s: self.choose(s))
            if s == self.serial:
                a.setIcon(QIcon(theme.pix("checkmark", "acc", 16)))
        if self.devs:
            m.addSeparator()
        m.addAction(QIcon(theme.pix("arrow_sync", size=16)), t("find.phone"), self.poll)
        m.addAction(QIcon(theme.pix("question_circle", size=16)), t("guide.btn"), self.guide)
        m.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.menu = m
        m.popup(self.pick.mapToGlobal(QPoint(0, self.pick.height() + 4)))

    def closeEvent(self, e):
        self.dead = True
        self.timer.stop()
        QApplication.instance().removeEventFilter(self)
        if self.cfg["kill_adb"] and core.ADB:
            core.run(["kill-server"], timeout=5)
        super().closeEvent(e)
