"""Devices page: phones on USB and Wi‑Fi."""
import threading

from PySide6.QtCore import QRectF
from PySide6.QtGui import QColor, QImage, QPainter, QPixmap
from PySide6.QtWidgets import QHBoxLayout, QLineEdit

import adbcore as core
import tools
from i18n import t
from qtui import config
from qtui.pages import Page
from qtui.phone import why
from qtui.widgets import Combo, add, badge, box, button, icon, label, scroll


def field(hint="", enter=None, name=""):
    """One-line input."""
    e = QLineEdit()
    e.setPlaceholderText(hint)
    e.setAccessibleName(name or hint)
    if enter:
        e.returnPressed.connect(enter)
    return e


class DevicesPage(Page):
    def build(self):
        win = self.win
        self.set_sub(t("dev.sub"))
        self.many = win.btn(t("sc.many"), "people", click=lambda: win.fleet())
        add(self.head, self.many, button(t("guide.btn"), "question_circle", click=win.guide), button(t("find.phone"), "arrow_sync", "acc", win.poll))
        inner, v = box(m=(0, 0, 8, 0), gap=12)
        self.list, self.list_lay = box(gap=6)
        v.addWidget(self.list)

        f, w = box(name="card", m=(20, 16, 20, 16), gap=8)
        self.wireless = win.btn(t("wifi.switch"), "phone_link_setup", "acc", self.go_wireless)
        row, h = box(QHBoxLayout, gap=8)
        add(h, self.wireless, None)
        add(w, label(t("dev.wifi"), "b"), label(t("wifi.switch_tip"), "dim", wrap=True), row)
        v.addWidget(f)

        f, w = box(name="card", m=(20, 16, 20, 16), gap=8)
        self.addr = Combo()
        self.addr.setEditable(True)
        self.addr.lineEdit().setPlaceholderText("192.168.1.5:5555")
        self.addr.setAccessibleName(t("wifi.label"))
        self.addr.lineEdit().returnPressed.connect(self.connect_)
        self.fill_history()
        row, h = box(QHBoxLayout, gap=8)
        add(h, self.addr, win.btn(t("connect"), name="acc", click=self.connect_), win.btn(t("disconnect"), click=self.disconnect_))
        h.setStretch(0, 1)
        more, m = box(QHBoxLayout, gap=8)
        add(m, win.btn(t("qr.btn"), "phone_link_setup", click=self.qr), win.btn(t("pair"), click=self.pair), None,
            win.btn(t("restart_adb"), "arrow_clockwise", click=self.restart))
        add(w, label(t("wifi.label"), "b"), row, more)
        add(v, f, None)
        self.lay.addWidget(scroll(inner), 1)
        self.device_changed(win.device())

    def device_changed(self, d):
        win = self.win
        while self.list_lay.count():
            self.list_lay.takeAt(0).widget().deleteLater()
        self.many.setVisible(sum(x[1] == "device" for x in win.devs) > 1)
        self.rows = {}
        for x in win.devs:
            s, st, _ = x
            f, h = box(QHBoxLayout, "card", (16, 10, 14, 10), 12)
            names, n = box()
            add(n, label(win.phone_name(x), "b"), label(f"{s} · {core.conn_type(s)}", "dim"))
            b = button(t("dev.current" if s == win.serial else "dev.use"), "checkmark" if s == win.serial else None, click=lambda s=s: win.choose(s))
            b.setEnabled(s != win.serial)
            add(h, icon("phone", "acc", 24), names, None, badge(win.state_text(st), "ok" if st == "device" else "warn"), b)
            self.rows[s] = b
            self.list_lay.addWidget(f)
            if st != "device":
                self.list_lay.addWidget(label(t("hint." + st) if st in ("unauthorized", "offline") else t("hint.other", st=st), "dim", wrap=True))
        if not win.devs:
            f, h = box(QHBoxLayout, "card", (20, 16, 20, 16), 12)
            add(h, icon("usb", "dim", 24), label(win.device_hint(), wrap=True))
            h.setStretch(1, 1)
            self.list_lay.addWidget(f)
        self.wireless.setToolTip("" if win.serial and core.conn_type(win.serial) == "USB" else t("wifi.need_usb"))

    # --- addresses used before ---
    def fill_history(self):
        text = self.addr.currentText()
        self.addr.clear()
        self.addr.addItems([x for x in self.win.cfg.get("history", []) if isinstance(x, str)])
        self.addr.setCurrentIndex(-1)
        self.addr.setEditText(text)

    def remember(self, addr, moved=False):
        self.win.wifi_off = False
        cfg = self.win.cfg
        if cfg["keep_history"]:
            old = addr.split(":")[0]  # the same phone with an old port goes
            cfg["history"] = ([addr] + [h for h in cfg.get("history", []) if h != addr and not (moved and str(h).split(":")[0] == old)])[:10]
            config.save(cfg)
            self.fill_history()

    def act(self, title, fn, done):
        """fn() -> (ok, text): logged, then done(ok, text) in any case and a look at the phones."""
        def work():
            ok, out = fn()
            self.win.result(title, ok, out)
            return ok, out

        def fin(r):
            done(*r)
            self.win.poll()
        self.win.task(work, fin, busy=title)

    def connect_(self):
        addr = self.addr.currentText().strip()
        if not addr:
            return self.win.info("Wi‑Fi", t("wifi.help"))

        used = [addr]

        def go():
            ok, out = core.connect(addr)
            new = None if ok else tools.moved(addr)  # "Wireless debugging" takes another port each time
            if new:
                core.log(t("wifi.moved", a=addr, b=new))
                ok, out = core.connect(new)
                used[0] = new
            return ok, out

        def done(ok, out):
            if ok:
                self.remember(used[0], moved=used[0] != addr)
            else:
                self.win.error("Wi‑Fi", t("wifi.fail", a=addr, e=core.short(out)))
        self.act(t("log.connect", a=addr), go, done)

    def disconnect_(self):
        addr = self.addr.currentText().strip()
        self.win.wifi_off = True  # do not bring it back against the user's will
        self.act(t("log.disconnect", a=addr or t("wifi.all")), lambda: core.disconnect(addr),
                 lambda ok, out: None if ok else self.win.error("Wi‑Fi", why(out)))

    def restart(self):
        self.act(t("log.restart_adb"), core.restart_server, lambda ok, out: None if ok else self.win.error(t("restart_adb"), why(out)))

    def go_wireless(self):
        """One click USB → Wi‑Fi: read the phone's IP, switch adbd to TCP/IP, connect, so the cable can come out."""
        s = self.win.need()
        if not s:
            return
        if core.conn_type(s) != "USB":  # already a Wi‑Fi device
            return self.win.info("Wi‑Fi", t("wifi.need_usb"))

        def done(ok, res):
            if ok:
                self.remember(res)
                self.win.info("Wi‑Fi", t("wifi.switched", a=res))
            else:
                self.win.error("Wi‑Fi", t("wifi.switch_fail", e=core.short(res)))
        self.act(t("log.wifi_switch"), lambda: core.go_wireless(s), done)

    # --- pairing ---
    def pair(self):
        p = self.win.panel(t("pair"))

        def go():
            a, c = addr.text().strip(), code.text().strip()
            p.dismiss()
            self.act(t("log.pair", a=a), lambda: core.pair(a, c), lambda ok, out: self.win.info(
                "Wi‑Fi", t("pair.ok") if ok else t("pair.fail", e=core.short(out))))
        addr, code = field("192.168.1.5:37099", name=t("pair.addr")), field("123456", go, t("pair.code"))
        add(p.body, label(t("pair.help"), wrap=True), 8, label(t("pair.addr"), "dim"), addr, label(t("pair.code"), "dim"), code, 8,
            self.win.btn(t("pair"), name="acc", click=go), None)
        addr.setFocus()

    def qr(self):
        win = self.win
        try:
            import segno
        except ImportError:  # running from source without it
            return win.error("Wi‑Fi", t("qr.lib"))
        name, password, text = tools.qr_new()
        stop = threading.Event()
        p = win.panel(t("qr.title"), closed=stop.set)
        note = label(t("qr.wait"), "dim", wrap=True)
        code = label("")
        code.setPixmap(qr_pixmap(segno.make(text, error="m", micro=False).matrix))
        add(p.body, label(t("qr.help"), wrap=True), 8, code, 8, note, None)

        def done(r):
            if stop.is_set():
                return
            ok, out = (False, str(r)) if isinstance(r, Exception) else r
            win.result(t("log.pair", a="QR"), ok, out)
            if ok:
                p.dismiss()
                win.wifi_off = False
                win.info("Wi‑Fi", t("pair.ok"))
                win.poll()
            else:
                note.setText(t("pair.fail", e=core.short(out)))
        win.run(lambda: tools.qr_pair(name, password, stop=stop.is_set), done)


def qr_pixmap(matrix, side=264):
    """Black on white in every theme, with the quiet zone of 4 modules that scanners need."""
    n = len(matrix) + 8
    cell = max(4, 2 * side // n)
    img = QImage(n * cell, n * cell, QImage.Format.Format_RGB32)
    img.fill(QColor("#ffffff"))
    p = QPainter(img)
    for y, row in enumerate(matrix):
        for x, bit in enumerate(row):
            if bit:
                p.fillRect(QRectF((x + 4) * cell, (y + 4) * cell, cell, cell), QColor("#000000"))
    p.end()
    pm = QPixmap.fromImage(img)
    pm.setDevicePixelRatio(n * cell / side)
    return pm
