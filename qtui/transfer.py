"""«Phone transfer» page: contacts, SMS and calls to the PC; everything that adb can move to another phone."""
import os
import re
import shutil
import threading
import time

from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QHBoxLayout, QStackedWidget

import adbcore as core
import phonedata
import transfer
from common import human
from i18n import t
from qtui.pages import Page
from qtui.widgets import Combo, Switch, Tabs, add, box, button, flow_row, icon, label, scroll, setting

SAVE = (("contacts", "people"), ("sms", "chat"), ("calls", "call"))
MOVE = (("apps", "apps"), ("photos", "image"), ("docs", "document_text"), ("music", "speaker_2"), ("contacts", "people"), ("sms", "chat"))


class TransferPage(Page):
    def build(self):
        win = self.win
        self.stop = threading.Event()
        self.tabs = Tabs([("move", t("tr.move")), ("save", t("pd.title"))], self.pick)
        self.stack = QStackedWidget()
        self.stack.setObjectName("clear")
        self.saves, self.moves = {}, {}

        f, v = box(m=(0, 0, 8, 0), gap=4)
        c, cv = box(name="card", m=(20, 16, 20, 16), gap=10)
        row, h = box(QHBoxLayout, gap=12)
        self.src, self.dst = Combo(), Combo()
        for w, key in ((self.src, "tr.from"), (self.dst, "tr.to")):
            w.setAccessibleName(t(key))
            side, sv = box(gap=4)
            add(sv, label(t(key), "dim"), w)
            h.addWidget(side, 1)
            if w is self.src:
                h.addWidget(icon("arrow_right", "acc", 24))
        self.hint = label("", "dim", wrap=True)
        self.go = win.btn(t("tr.go"), "phone_arrow_right", "acc", self.start)
        self.halt = button(t("tr.stop"), "stop", click=self.stop_now)
        self.halt.hide()
        add(cv, label(t("tr.about"), wrap=True), row, self.hint, flow_row(self.go, self.halt))
        add(v, c, 6, label(t("tr.what"), "b"), 2)
        for key, ic in MOVE:
            v.addWidget(self.switch(self.moves, key, ic, "tr." + key))
        add(v, 6, label(t("tr.not"), "dim", wrap=True), None)
        self.stack.addWidget(scroll(f))

        f, v = box(m=(0, 0, 8, 0), gap=4)
        add(v, label(t("pd.about"), "dim", wrap=True), 4)
        for key, ic in SAVE:
            v.addWidget(self.switch(self.saves, key, ic, "pd." + key))
        add(v, 6, flow_row(win.btn(t("pd.save"), "save", "acc", self.save), win.btn(t("pd.restore"), "people", click=self.restore_contacts)), 4,
            label(t("pd.files"), "dim", wrap=True), None)
        self.stack.addWidget(scroll(f))
        self.lay.addWidget(self.tabs)
        self.lay.addWidget(self.stack, 1)
        self.device_changed(win.device())

    @staticmethod
    def switch(where, key, ic, name):
        w = where[key] = Switch(True, lambda on: None, t(name))
        return setting(ic, t(name), t(name + ".d"), w)

    def keep(self):
        return self.tabs.current, {k: w.isChecked() for k, w in self.saves.items()}, {k: w.isChecked() for k, w in self.moves.items()}

    def restore(self, state):
        if state:
            self.tabs.pick(state[0])
            for d, old in zip((self.saves, self.moves), state[1:]):
                for k, w in d.items():
                    w.setChecked(old[k])

    def closing(self):
        self.stop.set()

    def pick(self, key):
        self.stack.setCurrentIndex(key == "save")

    def device_changed(self, d):
        on, was = [x for x in self.win.devs if x[1] == "device"], (self.src.currentData(), self.dst.currentData())
        for w, old in zip((self.src, self.dst), was):
            w.clear()
            for x in on:
                w.addItem(self.win.phone_name(x), x[0])
            w.setCurrentIndex(w.findData(old))
        if self.src.currentIndex() < 0:
            self.src.setCurrentIndex(max(0, self.src.findData(self.win.serial)))
        if self.dst.currentIndex() < 0 or self.dst.currentIndex() == self.src.currentIndex():
            self.dst.setCurrentIndex(next((i for i in range(len(on)) if i != self.src.currentIndex()), -1))
        self.hint.setText(t("tr.ready" if len(on) > 1 else "tr.need_two"))
        self.win.enable(self.go, len(on) > 1)

    # --- to the PC ---
    def folder(self, base, s):
        """New folder for one backup: phone and time in the name."""
        name = re.sub(r"[^\w .-]", "_", self.win.phone_name(next(d for d in self.win.devs if d[0] == s)))
        return os.path.join(base, f"{name} {time.strftime('%Y-%m-%d %H-%M-%S')}")

    def save(self):
        win, s, kinds = self.win, self.win.need(), [k for k, w in self.saves.items() if w.isChecked()]
        base = s and kinds and win.pick_folder(t("pd.folder"))
        if not base:
            return
        folder, title = self.folder(base, s), t("pd.title")

        def done(r):
            got, fails = r
            text = self.saved_text(got, fails)
            core.log(f"{title}: " + text.replace("\n", "; "))
            if got:
                win.ask(title, f"{text}\n\n{folder}\n\n{t('pd.private')}", t("pd.open"),
                        lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(folder)))
            else:
                win.error(title, text)
        win.task(lambda: phonedata.save(s, folder, kinds, lambda i, n, k: win.later(win.step, i, n, t("pd." + k))), done, busy=title)

    @staticmethod
    def saved_text(got, fails):
        return "\n".join([f"{t('pd.' + k)}: {n}" for k, n in got.items()] + [f"{t('pd.' + k)}: {t('pd.fail')} {e}" for k, e in fails])

    def restore_contacts(self):
        win, s = self.win, self.win.need()
        path = s and win.open_file(t("pd.restore"), "vCard (*.vcf)")
        if path:
            win.task(lambda: phonedata.import_contacts(s, path), self.imported, busy=t("pd.restore"))

    def imported(self, r):
        ok, out = r
        self.win.result(t("pd.restore"), ok, out)
        self.win.info(t("pd.restore"), t("pd.confirm") if ok else out)

    # --- to another phone ---
    def stop_now(self):
        self.stop.set()
        self.win.say(t("tr.stopping"))

    def start(self):
        """Look at both phones first, then show what will be done."""
        win, src, dst, title = self.win, self.src.currentData(), self.dst.currentData(), t("nav.transfer")
        kinds = [k for k, w in self.moves.items() if w.isChecked()]
        if not src or not dst or not kinds:
            return
        if src == dst:
            return win.info(title, t("tr.same"))

        def done(p):
            if isinstance(p, str):
                return win.error(title, p)
            rows = [f"{t('tr.' + k)}: {len(p[k])}" + (" " + t("tr.have", n=p["skip"][k]) if p["skip"][k] else "") for k in p["skip"]]
            rows += [t("tr." + k) for k in ("contacts", "sms") if k in kinds]
            if p["free"] is not None and p["size"] * 1.05 + 500e6 > p["free"]:
                return win.error(title, "\n".join(rows) + "\n\n" + t("tr.no_space", need=human(p["size"]), free=human(p["free"])))
            name = lambda s: win.phone_name(next((d for d in win.devs if d[0] == s), (s, "", "")))  # noqa: E731
            win.ask(title, f"{name(src)}  →  {name(dst)}\n\n" + "\n".join(rows) + "\n\n" + t("tr.size", n=human(p["size"])) + "\n\n" + t("tr.keep"),
                    t("tr.go"), lambda: self.move(src, dst, kinds, p))

        def work():
            try:
                return transfer.plan(src, dst, kinds)
            except transfer.Stop as e:
                return e.args[0]
        win.task(work, done, busy=t("tr.look"))

    def move(self, src, dst, kinds, p):
        win, title, base = self.win, t("nav.transfer"), ""
        if "sms" in kinds:  # Android lets only the SMS app write messages: they are kept on the PC
            base = win.pick_folder(t("tr.sms_folder"))
            if not base:
                kinds = [k for k in kinds if k != "sms"]
        folder = self.folder(base, src) if base else ""
        self.stop.clear()
        self.halt.show()
        total = sum(len(p.get(k, ())) for k in ("apps", *transfer.FOLDERS)) or 1
        state = {"n": 0}

        def step(name, n=1):
            win.later(win.step, state["n"], total, name)
            state["n"] += n

        def work():
            lines, fails, end = [], [], ""
            try:
                if "contacts" in kinds or folder:
                    part = [k for k in ("contacts", "sms", "calls") if k in kinds or k == "calls" and folder]
                    tmp = folder or os.path.join(core.cache_dir("contacts"), time.strftime("%Y%m%d-%H%M%S"))
                    got, bad = phonedata.save(src, tmp, part)
                    lines.append(self.saved_text(got, bad))
                    if got.get("contacts") and "contacts" in kinds:
                        ok, out = phonedata.import_contacts(dst, os.path.join(tmp, "contacts.vcf"))
                        lines.append(t("pd.confirm") if ok else out)
                    if not folder:  # other people's numbers must not stay behind
                        shutil.rmtree(tmp, ignore_errors=True)
                for k in transfer.FOLDERS:
                    if p.get(k):
                        bad = transfer.move_files(src, dst, p[k], step, self.stop.is_set)
                        fails += bad
                        lines.append(f"{t('tr.' + k)}: {len(p[k]) - len(bad)} / {len(p[k])}")
                if p.get("apps"):
                    bad = transfer.move_apps(src, dst, p["apps"], lambda x: step(win.app_label(x)), self.stop.is_set)
                    fails += bad
                    lines.append(f"{t('tr.apps')}: {len(p['apps']) - len(bad)} / {len(p['apps'])}")
            except transfer.Stop as e:
                end = e.args[0] + "\n" + t("tr.again")
            except Exception as e:  # e.g. the disk is full: show what was done so far
                end = str(e) + "\n" + t("tr.again")
            return lines, fails, end

        def done(r):
            self.win.pages["transfer"].halt.hide()
            lines, fails, end = r
            for x, e in fails:
                core.log(f"{title} {x}: {core.short(str(e))}")
            text = "\n".join(lines)
            core.log(f"{title}: " + text.replace("\n", "; ") + (" — " + end.replace("\n", " ") if end else ""))
            if fails:
                text += f"\n\n{t('tr.failed', n=len(fails))}\n" + "\n".join(f"{x.rsplit('/', 1)[-1]}: {core.short(str(e), 90)}" for x, e in fails[:8])
            (win.error if end else win.info)(title, (end + "\n\n" if end else t("tr.done") + "\n\n") + text)
        win.task(work, done, busy=title)
