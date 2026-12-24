"""Files page: the phone storage."""
import os
import posixpath
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import adbcore as core
from common import ROOT, human
from i18n import t


class FilesPage:
    """Methods of App (see app.py)."""

    def build_files(self, pg):
        bar = ttk.Frame(pg)
        bar.pack(fill="x")
        self.btn(bar, self.icon("up"), self.files_up, "Icon.TButton").pack(side="left")
        self.path = tk.StringVar(value=self.files_at)
        e = ttk.Entry(bar, textvariable=self.path, width=8)
        e.pack(side="left", fill="x", expand=True, padx=4)
        e.bind("<Return>", lambda ev: self.load_files())
        self.btn(bar, self.icon("refresh"), self.load_files, "Icon.TButton").pack(side="left")

        acts = ttk.Frame(pg, padding=(0, 6, 0, 0))
        acts.pack(side="bottom", fill="x")
        self.btn(acts, t("files.upload"), self.upload, "Accent.TButton").pack(side="left", padx=(0, 4))
        self.btn(acts, t("files.download"), self.download).pack(side="left", padx=(0, 4))
        self.btn(acts, t("files.delete"), self.delete_files, "Danger.TButton").pack(side="left")
        more = ttk.Frame(pg, padding=(0, 6, 0, 0))
        more.pack(side="bottom", fill="x", before=acts)
        acts.pack_configure(before=more)
        self.btn(more, t("stor.title"), self.storage_window).pack(side="left", padx=(0, 4))
        self.btn(more, t("media.btn"), self.media_backup).pack(side="left")

        pane = ttk.PanedWindow(pg, orient="horizontal")
        pane.pack(fill="both", expand=True, pady=(8, 0))
        self.ftree = ttk.Treeview(pane, show="tree", selectmode="browse")
        self.ftree.column("#0", width=190, minwidth=100)
        self.ftree.insert("", "end", iid=ROOT, text=t("files.root"), open=False)
        self.ftree.insert(ROOT, "end")  # dummy child: the folder can be opened, read on open
        self.ftree.bind("<<TreeviewOpen>>", lambda e: self.open_dir(self.ftree.focus()))
        self.ftree.bind("<<TreeviewSelect>>", lambda e: self.ftree.selection() and self.load_files(self.ftree.selection()[0]))
        right = ttk.Frame(pane)
        cols = (("name", "col.name", 90), ("size", "col.size", 64), ("date", "col.date", 124))
        self.ftable = ttk.Treeview(right, columns=[c for c, _, _ in cols], show="headings", selectmode="extended")
        for col, key, w in cols:
            self.ftable.heading(col, text=t(key))
            self.ftable.column(col, width=w, minwidth=40, stretch=col == "name")
        sb = ttk.Scrollbar(right, orient="vertical", command=self.ftable.yview)
        self.ftable.configure(yscrollcommand=sb.set)
        self.ftable.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self.ftable.tag_configure("dir", foreground=self.c["acc"])
        self.ftable.bind("<Double-1>", lambda e: self.enter_dir())
        self.ftable.bind("<Return>", lambda e: self.enter_dir())
        pane.add(self.ftree, weight=0)
        pane.add(right, weight=1)

    def reset_files(self):
        self.files, self.files_for = [], None
        self.ftree.delete(*self.ftree.get_children(ROOT))
        self.ftree.insert(ROOT, "end")
        self.ftree.item(ROOT, open=False)
        self.fill_files()

    def files_up(self):
        p = self.path.get().rstrip("/")
        self.load_files(p.rsplit("/", 1)[0] or "/")

    def enter_dir(self):
        sel = self.ftable.selection()
        if len(sel) == 1 and "dir" in self.ftable.item(sel[0], "tags"):
            self.load_files(self.join(self.files_at, sel[0]))

    @staticmethod
    def join(folder, name):
        return folder.rstrip("/") + "/" + name

    def load_files(self, path=None, note=None):
        s = self.serial()
        path = posixpath.normpath(posixpath.join(self.files_at, path or self.path.get().strip() or ROOT))  # typed "DCIM/"
        self.path.set(path)
        if not s:
            return

        def work():
            try:
                return core.ls(s, path)
            except RuntimeError as e:  # table and upload stay in the old folder: show its path again
                core.log(str(e))
                self.later(lambda: self.path.get() == path and self.path.set(self.files_at))
                return e

        def done(items):
            if isinstance(items, Exception):  # plain words in the status line; raw adb text is in the log
                self.status.config(text=t("files.bad", path=path))
            elif (self.serial(), self.path.get()) == (s, path):  # the user went elsewhere meanwhile
                self.files, self.files_at, self.files_for = items, path, s
                self.fill_files()
                if note:
                    self.status.config(text=note)
                self.ftree.selection_remove(*[i for i in self.ftree.selection() if i != path])  # can be clicked again
                kids = self.ftree.exists(path) and self.ftree.get_children(path)
                if kids and len(kids) == 1 and not self.ftree.item(kids[0], "text"):  # not read yet: free now
                    self.set_tree(path, items)
        self.task(work, done)

    def fill_files(self):
        q = self.q.get().strip().lower()
        self.ftable.delete(*self.ftable.get_children())
        for f in self.files:
            if q and q not in f["name"].lower():
                continue
            self.ftable.insert("", "end", iid=f["name"], tags=("dir",) if f["dir"] else (), values=(
                ("▸ " if f["dir"] else "") + f["name"], "" if f["dir"] else human(f["size"]), f["date"]))

    def open_dir(self, path):
        """Folder opened in the tree: list its subfolders (once)."""
        kids = self.ftree.get_children(path)
        s = self.serial()
        if not s or len(kids) != 1 or self.ftree.item(kids[0], "text"):  # already read
            return

        self.task(lambda: core.ls(s, path), lambda items: self.serial() == s and self.set_tree(path, items))

    def set_tree(self, path, items):
        """Subfolders of a tree folder, from its listing."""
        if not self.ftree.exists(path):
            return
        self.ftree.delete(*self.ftree.get_children(path))
        for f in items:
            if f["dir"]:
                iid = self.join(path, f["name"])
                self.ftree.insert(path, "end", iid=iid, text=f["name"])
                self.ftree.insert(iid, "end")
        self.ftree.item(path, open=True)

    def upload(self):
        s = self.need_serial()
        paths = s and filedialog.askopenfilenames(title=t("files.pick_up"))
        if not paths:
            return
        folder, have = self.files_at, {f["name"] for f in self.files}
        same = [os.path.basename(p) for p in paths if os.path.basename(p) in have]
        if same and not messagebox.askyesno(t("title.push"), t("files.replace", names=", ".join(same[:5]))):
            return
        self.copy_files(t("title.push"), [(p, lambda p=p: core.push(s, p, folder)) for p in paths])

    def download(self):
        s = self.need_serial()
        names = s and list(self.ftable.selection())
        if s and not names:
            messagebox.showinfo("ADB Manager", t("files.pick"))
        dest = names and filedialog.askdirectory(title=t("files.dest"))
        if not dest:
            return
        same = [n for n in names if os.path.exists(os.path.join(dest, n))]
        if same and not messagebox.askyesno(t("title.pull"), t("files.replace", names=", ".join(same[:5]))):
            return
        folder = self.files_at
        self.copy_files(t("title.pull"), [(n, lambda n=n: core.pull(s, self.join(folder, n), dest)) for n in names])

    def delete_files(self):
        """Delete the selected phone files and folders, only after a confirmation (the delete is not undoable)."""
        s = self.need_serial()
        names = s and list(self.ftable.selection())
        if s and not names:
            return messagebox.showinfo("ADB Manager", t("files.pick"))
        if not names:
            return
        folder = self.files_at
        shown = "\n".join(("▸ " if self.file_is_dir(n) else "") + n for n in names[:10]) + (
            f"\n… +{len(names) - 10}" if len(names) > 10 else "")
        if not messagebox.askyesno(t("files.del.title"), t("files.del.ask", names=shown), icon="warning", default="no"):
            return
        self.copy_files(t("files.del.title"), [(n, lambda n=n: core.rm(s, self.join(folder, n))) for n in names])

    def file_is_dir(self, name):
        return any(f["name"] == name and f["dir"] for f in self.files)

    def copy_files(self, title, jobs):
        def work():
            fails = []
            for name, fn in jobs:
                ok, out = fn()
                self.result(f"{title} {os.path.basename(name)}", ok, out)
                fails += [] if ok else [(os.path.basename(name), out)]
            return fails
        def done(fails):
            self.report(title, fails, reload=False)
            self.load_files(self.files_at, None if fails else t("files.done", title=title, n=len(jobs)))
        self.task(work, done, busy=title)
