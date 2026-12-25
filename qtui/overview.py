"""Overview page: the phone at a glance and the actions used most."""
import re

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QBoxLayout, QGridLayout, QHBoxLayout

import adbcore as core
import i18n
from i18n import t
from qtui.pages import Page
from qtui.widgets import Phone, add, badge, bar, box, button, icon, label, line, picture, scroll

ROWS = 5  # recent actions shown


def recent(log):
    """(time, action, done?) of an action result line ("<title>: OK" / "<title>: ERROR: ..."), None for other lines."""
    msg, i = log[21:], -1
    ok = re.search(r": OK(,|$)", msg)
    if not ok:
        i = min((j for j in (msg.find(": " + f.split("{")[0]) for f in i18n.T["fail"]) if j > 0), default=-1)
        if i < 0:
            return None
    return log[11:16], msg[:ok.start() if ok else i], bool(ok)


class OverviewPage(Page):
    def build(self):
        win = self.win
        self.set_sub(t("ov.sub2"))
        self.power = win.btn(t("pw.title"), "power", "acc", lambda: win.power_menu(self.power))
        self.again = button(t("refresh"), "arrow_sync", click=self.reload)
        add(self.head, self.again, self.power)
        inner, v = box(m=(0, 0, 8, 0), gap=12)
        cards, self.cards = box(QGridLayout, gap=12)
        self.card = {}
        for key, ic, color in (("device", "phone", "acc"), ("android", "shield_checkmark", "ok"), ("battery", "battery_7", "ok"),
                               ("storage", "storage", "warn")):
            f, cv = box(name="card", m=(16, 12, 12, 14), gap=3)
            top, h = box(QHBoxLayout, gap=8)
            add(h, icon(ic, color, 18), label(t("ov." + key), "dim"), None)
            if key == "battery":
                more = win.btn("", "info", "flat", self.battery)
                more.setToolTip(t("bat.more"))
                more.setAccessibleName(t("bat.title"))
                more.setFixedSize(24, 20)  # no taller than the other cards' first line
                h.addWidget(more)
            value, sub = label("—", "h2", wrap=True), label("", "dim", wrap=True)
            add(cv, top, value, sub)
            meter = bar() if key in ("battery", "storage") else None
            if meter:
                add(cv, 4, meter)
            cv.addStretch(1)
            self.card[key] = (f, value, sub, meter)
        v.addWidget(cards)

        mid, self.mid = box(QHBoxLayout, gap=12)
        info, h = box(QHBoxLayout, "card", (20, 16, 20, 16), 20)
        self.pic, self.pic_lay = box(gap=4)
        self.pic.setFixedWidth(118)
        table, g = box(QGridLayout, gap=9)
        g.addWidget(label(t("ov.info"), "b"), 0, 0, 1, 2)
        self.rows = {}
        for r, key in enumerate(("model", "maker", "serial", "android", "rom", "cpu", "abi", "conn"), 1):
            self.rows[key] = label("—", wrap=True)
            self.rows[key].setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            g.addWidget(label(t("prop." + key), "dim"), r, 0, Qt.AlignmentFlag.AlignTop)
            g.addWidget(self.rows[key], r, 1)
        g.setColumnStretch(1, 1)
        g.setRowStretch(9, 1)
        add(h, self.pic, table)
        h.setStretch(1, 1)
        quick, q = box(QGridLayout, "card", (16, 16, 16, 16), 8)
        q.addWidget(label(t("ov.quick"), "b"), 0, 0, 1, 2)
        for i, (key, ic, fn) in enumerate((
                ("apk.install", "arrow_download", win.install), ("screenshot", "screenshot", win.screenshot),
                ("appwin.title", "window_new", win.pick_app), ("nav.transfer", "phone_arrow_right", lambda: win.show_page("transfer")),
                ("cache.clear", "delete", win.clear_cache), ("tab.terminal", "window_console", self.terminal))):
            b = win.btn(t(key), ic, "tile", fn)
            q.addWidget(b, 1 + i // 2, i % 2)
        q.setRowStretch(4, 1)
        for c in (0, 1):
            q.setColumnStretch(c, 1)
        add(self.mid, info, quick)
        self.mid.setStretch(0, 1)
        self.mid.setStretch(1, 1)
        v.addWidget(mid)

        rec, rv = box(name="card", m=(20, 12, 20, 12), gap=6)
        top, h = box(QHBoxLayout)
        add(h, label(t("ov.recent"), "b"), None, button(t("ov.all"), name="flat", click=lambda: win.show_page("journal")))
        self.recent_box, self.recent_lay = box(gap=6)
        add(rv, top, self.recent_box)
        add(v, rec, None)
        self.lay.addWidget(scroll(inner), 1)
        self.wide = self.side = None
        self.info, self.quick = info, quick
        self.fit()
        self.paint_recent()
        self.device_changed(win.device())

    def fit(self):
        """Two columns in a narrow window."""
        wide = self.width() >= 820
        if wide != self.wide:
            self.wide = wide
            for i, (f, *_) in enumerate(self.card.values()):
                self.cards.addWidget(f, 0 if wide else i // 2, i if wide else i % 2)
            for c in range(4):
                self.cards.setColumnStretch(c, 1 if wide or c < 2 else 0)
        side = wide and self.info.minimumSizeHint().width() + self.quick.minimumSizeHint().width() + 24 <= self.width()
        if side != self.side:  # side by side only if both fit: long names of a phone need room
            self.side = side
            self.mid.setDirection(QBoxLayout.Direction.LeftToRight if side else QBoxLayout.Direction.TopToBottom)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.fit()

    def terminal(self):
        self.win.show_page("tools")
        self.win.pages["tools"].open("terminal")

    def reload(self):
        self.win.poll()
        s = self.win.ready()
        if s:
            self.win.load_info(s)
            if self.win.pics.get(s, ("",))[0] == "live":
                self.win.refresh_screen(s, self.win.paint_device)

    # --- what is shown ---
    def device_changed(self, d):
        win, s = self.win, self.win.ready()
        info, bat, store = win.info_of.get(s) or ([], None, None)
        v = dict(zip((k for k, _ in core.PROPS), (x for _, x in info)))
        used, total = store or (0, 0)

        def put(key, value, sub="", share=None):
            _, a, b, meter = self.card[key]
            a.setText(value)
            b.setText(sub)
            if meter:
                meter.setValue(round(share or 0))
        put("device", win.phone_name(d) if d else "—", win.state_text(d[1]) if d else win.state_text(None))
        put("android", v.get("android", "—"), f"SDK {v['sdk']}" if "sdk" in v else "")
        put("battery", "—" if bat is None else f"{bat} %", "", bat)
        put("storage", t("storage.of", used=t("gb", n=used / 1e9), total=t("gb", n=total / 1e9)) if total else "—",
            t("ov.free", n=t("gb", n=(total - used) / 1e9)) if total else "", 100 * used / total if total else 0)
        for key, w in self.rows.items():
            w.setText(v.get(key, "—").replace(".", ".\u200b"))  # a long ROM name may break after a dot
        self.rows["conn"].setText(core.conn_type(s) if s else "—")
        self.fit()
        self.paint_picture(s)
        if s and s not in win.info_of and s != getattr(self, "asked", None):
            self.asked = s  # paint_device() comes here again with the answer; a failed read is not repeated until «Refresh»
            win.load_info(s)
            win.load_picture(s, win.paint_device)
        elif not s:
            self.asked = None

    def paint_picture(self, s):
        while self.pic_lay.count():
            w = self.pic_lay.takeAt(0).widget()
            if w:
                w.deleteLater()
        what, path = self.win.pics.get(s, ("wait", None))
        img = picture(path, 170 if what == "ok" else 360) if path else None
        if what == "ok" and img:
            w = label("")
            w.setPixmap(img if img.deviceIndependentSize().width() <= 118 else picture(path, 118))
        elif what == "live" and img:
            k = min(110 / img.width(), 190 / img.height())
            w = Phone(int(img.width() * k) + 8, int(img.height() * k) + 8, img, lambda: self.win.refresh_screen(s, self.win.paint_device))
            w.setToolTip(t("img.live"))
        else:
            w = Phone()
        self.pic_lay.addWidget(w, 0, Qt.AlignmentFlag.AlignHCenter)
        self.pic_lay.addStretch(1)

    def log_line(self, log):
        if recent(log):
            self.paint_recent()

    def paint_recent(self):
        while self.recent_lay.count():
            self.recent_lay.takeAt(0).widget().deleteLater()
        rows = [r for r in map(recent, reversed(self.win.loglines)) if r][:ROWS]
        if not rows:
            self.recent_lay.addWidget(label(t("ov.recent.empty"), "dim"))
        for time, text, ok in rows:
            f, h = box(QHBoxLayout, gap=12)
            name = label(text, wrap=True)
            add(h, label(time, "dim"), name, badge(t("st.ok" if ok else "st.err"), "ok" if ok else "err"))
            h.setStretch(1, 1)
            add(self.recent_lay, line(), f)

    # --- battery ---
    def battery(self):
        """Every figure the phone gives about its battery."""
        win, s = self.win, self.win.need()

        def done(rows):
            p = win.panel(t("bat.title"))
            f, g = box(QGridLayout, gap=9)
            for r, (key, val) in enumerate(rows):
                if val in ("?", "yes", "no"):
                    val = t(f"{key}.{val}" if key == "bat.wfast" and val != "?" else "bat." + val)
                g.addWidget(label(t(key), "dim", wrap=True), r, 0)
                g.addWidget(label(val, wrap=True), r, 1)
            add(p.body, f, 8, label(t("bat.note"), "dim", wrap=True), None, win.btn(t("bat.raw"), "document_text", click=raw))

        def raw():
            path = win.save_file(t("bat.raw"), "battery.txt", "TXT (*.txt)")
            if path:
                win.task(lambda: core.battery_raw(s), lambda text: win.write_file(path, text), busy=t("bat.raw"))
        if s:
            win.task(lambda: core.battery_details(s), done, busy=t("bat.title"))
