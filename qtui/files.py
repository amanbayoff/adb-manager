"""Files page: the phone storage."""
import os
import posixpath

from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QHBoxLayout, QStackedWidget, QTreeWidget, QTreeWidgetItem

import adbcore as core
import tools
from common import ROOT, human
from i18n import t
from qtui.devices import field
from qtui.pages import Page
from qtui.phone import gone
from qtui.theme import pix
from qtui.widgets import Table, Tabs, add, box, button, label

PATH = Qt.ItemDataRole.UserRole


class FileTable(Table):
    def __init__(self, *a, enter, **k):
        super().__init__(*a, **k)
        self.enter = enter
        self.itemDoubleClicked.connect(lambda it, _: enter(self.id(it)))

    def keyPressEvent(self, e):
        if e.key() == Qt.Key.Key_Return and self.currentItem():
            return self.enter(self.id(self.currentItem()))
        super().keyPressEvent(e)


class FilesPage(Page):
    def build(self):
        win = self.win
        self.files, self.at, self.loaded = [], ROOT, None  # self.at: the folder in the table
        add(self.head, win.btn(t("stor.title"), "storage", click=self.storage), win.btn(t("media.btn"), "image", click=self.media))
        row, h = box(QHBoxLayout, gap=8)
        self.up = button("", "arrow_up", click=lambda: self.load(posixpath.dirname(self.at) or "/"))
        self.up.setToolTip(t("files.up"))
        self.up.setAccessibleName(t("files.up"))
        again = button("", "arrow_sync", click=lambda: self.load(self.at))
        again.setToolTip(t("refresh"))
        again.setAccessibleName(t("refresh"))
        self.path = field(ROOT, lambda: self.load(self.path.text().strip()), t("files.path"))
        self.path.setText(ROOT)
        self.q = field(t("files.find"))
        self.q.setMaximumWidth(200)
        self.q.setClearButtonEnabled(True)
        self.q.textChanged.connect(lambda: self.fill())
        add(h, self.up, self.path, again, self.q)
        h.setStretch(1, 1)
        body, b = box(QHBoxLayout, gap=12)
        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.tree.setFixedWidth(230)
        self.tree.setAccessibleName(t("stor.folders"))
        self.tree.itemExpanded.connect(self.open_dir)
        self.tree.itemClicked.connect(lambda it, _: self.load(it.data(0, PATH)))
        self.table = FileTable([(t("col.name"), 0), (t("col.size"), 90), (t("col.date"), 140)], change=self.paint, enter=self.enter)
        b.addWidget(self.tree)
        b.addWidget(self.table, 1)
        foot, f = box(QHBoxLayout, gap=8)
        self.get = win.btn(t("files.download"), "arrow_download", click=self.download)
        self.rm = win.btn(t("files.delete"), "delete", "danger", self.delete)
        self.sum = label("", "dim")
        add(f, win.btn(t("files.upload"), "arrow_up", "acc", self.upload), self.get, self.rm, None, self.sum)
        self.lay.addWidget(row)
        self.lay.addWidget(body, 1)
        self.lay.addWidget(foot)
        self.reset_tree()
        self.paint()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.tree.setVisible(self.width() >= 760)

    def keep(self):
        return self.at, self.files, self.loaded, self.q.text()

    def restore(self, state):
        if state:
            self.at, self.files, self.loaded, q = state
            self.path.setText(self.at)
            self.q.setText(q)
            self.fill()

    def shown(self):
        s = self.win.ready()
        if self.loaded != s:
            self.files, self.loaded = [], None
            self.reset_tree()
            self.fill()
            if s:
                self.load(ROOT)
        elif not s:
            self.win.say(self.win.device_hint())

    def device_changed(self, d):
        if self.win.page == "files":
            self.shown()

    # --- folders ---
    @staticmethod
    def join(folder, name):
        return folder.rstrip("/") + "/" + name

    def load(self, path, note=""):
        win, s = self.win, self.win.need()
        if not s:
            return
        path = posixpath.normpath(posixpath.join(self.at, path or ROOT))  # typed "DCIM/"
        self.path.setText(path)
        self.want = path
        self.loaded = self.loaded or s  # a failed first read is not repeated by itself

        def work():
            try:
                return core.ls(s, path)
            except RuntimeError as e:  # raw adb text goes to the log
                core.log(str(e))
                return e.args

        def done(items):
            if win.ready() != s or self.want != path:  # the user went elsewhere meanwhile
                return
            if isinstance(items, tuple):  # table and upload stay in the old folder: show its path again
                self.path.setText(self.at)
                return win.say(t("files.bad", path=path))
            self.files, self.at, self.loaded = items, path, s
            self.table.clearSelection()
            self.fill()
            self.table.scrollToTop()
            if note:
                win.say(note)
        win.task(work, done)

    def enter(self, name):
        if self.is_dir(name):
            self.load(self.join(self.at, name))

    def is_dir(self, name):
        return any(f["name"] == name and f["dir"] for f in self.files)

    def fill(self):
        q = self.q.text().strip().lower()
        rows = [f for f in self.files if q in f["name"].lower()]
        self.table.put([(f["name"], [f["name"], "" if f["dir"] else human(f["size"]), f["date"]], None,
                         pix("folder", "acc") if f["dir"] else pix("document_text", "dim")) for f in rows])
        self.paint()

    def paint(self):
        n = len(self.table.ids())
        for b in (self.get, self.rm):
            self.win.enable(b, n > 0)
        self.sum.setText(t("apps.picked", n=n) if n else "")

    # --- folder tree ---
    def reset_tree(self):
        self.tree.clear()
        self.tree.addTopLevelItem(self.node(ROOT, t("files.root")))

    @staticmethod
    def node(path, name):
        it = QTreeWidgetItem([name])
        it.setData(0, PATH, path)
        it.setIcon(0, QIcon(pix("folder", "acc")))
        it.setChildIndicatorPolicy(it.ChildIndicatorPolicy.ShowIndicator)  # read when opened
        return it

    def open_dir(self, it):
        """Folder opened in the tree: list its subfolders (once)."""
        s, path = self.win.ready(), it.data(0, PATH)
        if not s or it.childCount():
            return

        def done(items):
            if self.win.ready() != s or isinstance(items, Exception):
                return
            here = [x for x in self.nodes() if x.data(0, PATH) == path and not x.childCount()]
            for x in here:  # the item may have been replaced meanwhile
                x.addChildren([self.node(self.join(path, f["name"]), f["name"]) for f in items if f["dir"]])
                if not x.childCount():
                    x.setChildIndicatorPolicy(x.ChildIndicatorPolicy.DontShowIndicator)
        self.run(lambda: core.ls(s, path), done)

    def nodes(self):
        todo = [self.tree.topLevelItem(0)]
        while todo:
            it = todo.pop()
            yield it
            todo += [it.child(i) for i in range(it.childCount())]

    # --- copy and delete ---
    def upload(self):
        win, s = self.win, self.win.need()
        paths = s and win.open_files(t("files.pick_up"))
        if not paths:
            return
        folder, have = self.at, {f["name"] for f in self.files}
        same = [os.path.basename(p) for p in paths if os.path.basename(p) in have]
        self.replace(t("title.push"), same, [(p, lambda p=p: core.push(s, p, folder)) for p in paths])

    def download(self):
        win, s, names = self.win, self.win.need(), self.table.ids()
        dest = s and names and win.pick_folder(t("files.dest"))
        if not dest:
            return
        folder, same = self.at, [n for n in names if os.path.exists(os.path.join(dest, n))]
        self.replace(t("title.pull"), same, [(n, lambda n=n: core.pull(s, self.join(folder, n), dest)) for n in names])

    def replace(self, title, same, jobs):
        """Start the copy; ask first if it overwrites something."""
        if same:
            self.win.ask(title, t("files.replace", names=", ".join(same[:5]) + (" …" if len(same) > 5 else "")), t("files.over"),
                         lambda: self.copy(title, jobs), danger=True)
        else:
            self.copy(title, jobs)

    def delete(self):
        """Not undoable: always asked."""
        win, s, names, folder = self.win, self.win.need(), self.table.ids(), self.at
        if not s or not names:
            return
        shown = "\n".join(("▸ " if self.is_dir(n) else "") + n for n in names[:10]) + (f"\n… +{len(names) - 10}" if len(names) > 10 else "")
        win.ask(t("files.del.title"), t("files.del.ask", names=shown), t("files.delete"),
                lambda: self.copy(t("files.del.title"), [(n, lambda n=n: core.rm(s, self.join(folder, n))) for n in names]), danger=True)

    def copy(self, title, jobs):
        win = self.win

        def work():
            fails = []
            for i, (name, fn) in enumerate(jobs):
                win.later(win.step, i, len(jobs), f"{title}: {os.path.basename(name)}")
                ok, out = fn()
                win.result(f"{title} {os.path.basename(name)}", ok, out)
                fails += [] if ok else [(os.path.basename(name), out)]
            return fails

        def done(fails):
            win.report(title, fails)
            if win.ready():
                self.load(self.at, "" if fails else t("files.done", title=title, n=len(jobs)))
        win.task(work, done, busy=title)

    # --- what takes the space ---
    def storage(self):
        win, s, title = self.win, self.win.need(), t("stor.title")
        if not s:
            return
        p = win.panel(title, 640)
        stack, lists = QStackedWidget(), {}
        stack.setObjectName("clear")
        note = label(t("stor.wait"), "dim", wrap=True)
        rm = win.btn(t("stor.delete"), "delete", "danger", lambda: delete(lists["files"].ids()))
        for key in ("apps", "folders", "files"):
            lists[key] = Table([(t("col.name"), 0), (t("col.size"), 110)], checks=key == "files", change=lambda: win.enable(rm, bool(lists["files"].ids())))
            stack.addWidget(lists[key])

        def show(key):
            stack.setCurrentWidget(lists[key])
            rm.setVisible(key == "files")
        add(p.body, Tabs([(k, t("stor." + k)) for k in lists], show), note)
        p.body.addWidget(stack, 1)
        p.body.addWidget(rm)
        win.enable(rm, False)
        show("apps")
        p.lists, p.rm, files = lists, rm, []

        def delete(paths):
            def work():
                left = []
                for x in paths:
                    ok, out = core.rm(s, x)
                    win.result(f"{t('files.del.title')} {x}", ok, out)
                    left += [] if ok else [(x, out)]
                return left

            def done(left):
                win.report(t("files.del.title"), left)
                files[:] = [f for f in files if f[0] not in paths or f[0] in [x for x, _ in left]]
                if not p.gone:
                    fill()
            win.ask(t("files.del.title"), t("files.del.ask", names="\n".join(paths[:10]) + (f"\n… +{len(paths) - 10}" if len(paths) > 10 else "")),
                    t("files.delete"), lambda: win.task(work, done, busy=t("files.del.title")), danger=True)

        def fill():
            lists["files"].put([(x, [x, human(n)]) for x, n in files])
            win.enable(rm, bool(lists["files"].ids()))

        def done(r):
            if p.gone:
                return
            apps, folders, files[:] = r
            note.hide()
            lists["apps"].put([(x, [f"{win.app_label(x)} ({x})", human(n)]) for x, n in apps[:200]])
            lists["folders"].put([(x, [x, human(n)]) for x, n in folders])
            fill()
        win.task(lambda: (tools.app_sizes(s), tools.folder_sizes(s), tools.big_files(s)), done, busy=title)

    def media(self):
        """New photos and videos of the phone to a folder of the PC."""
        win, s, title = self.win, self.win.need(), t("media.title")
        folder = s and win.pick_folder(t("media.folder"))
        if not folder:
            return

        def work():
            files = tools.media_list(s)
            new = tools.media_new(files, folder)
            fails, ok_n = [], 0
            for i, (path, _, dest) in enumerate(new, 1):
                if i % 5 == 1:
                    win.later(win.step, i, len(new), t("media.step", i=i, n=len(new)))
                ok, out = tools.media_copy(s, path, dest)
                ok_n += ok
                if not ok:
                    fails.append((path, out))
                    if gone(out):  # the rest would fail too
                        break
            text = t("media.done", n=ok_n, old=len(files) - len(new), f=len(fails))
            core.log(text)
            return text, fails

        def done(r):
            text, fails = r
            win.info(title, text + ("\n\n" + "\n".join(f"{os.path.basename(p)}: {core.short(o, 100)}" for p, o in fails[:8]) if fails else ""))
        win.task(work, done, busy=title)
