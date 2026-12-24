"""The extra tools' windows: diagnostics, speed, monitor, storage, media copy, permissions, history, Wi‑Fi QR, guide."""
import os
import sys
import threading
import time
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import adbcore as core
import tools
from common import WHITE, human
from i18n import t

MONITOR_MS = 2000  # pause between two measurements of the live monitor
ADS_HOSTS = (("dns.off", ""), ("dns.adguard", tools.DNS["adguard"]), ("dns.mullvad", tools.DNS["mullvad"]))


class ExtrasPage:
    """Methods of App (see app.py)."""

    # --- small building blocks ---
    def table(self, parent, cols, select="browse", height=8):
        """Treeview with a scrollbar; cols: (id, i18n key or "", width, anchor)."""
        f = ttk.Frame(parent)
        tree = ttk.Treeview(f, columns=[c[0] for c in cols], show="headings", selectmode=select, height=height)
        for col, key, width, anchor in cols:
            tree.heading(col, text=t(key) if key else "", anchor=anchor)
            tree.column(col, width=width, minwidth=30, anchor=anchor, stretch=width >= 100)
        sb = ttk.Scrollbar(f, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        tree.pack(side="left", fill="both", expand=True)
        return f, tree

    def window(self, title, size="640x440"):
        w, f = self.modal(title)
        w.geometry(size)
        return w, f

    def text_window(self, title, text, name="report.txt"):
        """Read-only text with a "Save" button."""
        w, f = self.window(title)
        bar = ttk.Frame(f)
        bar.pack(side="bottom", fill="x", pady=(8, 0))

        def save():
            path = filedialog.asksaveasfilename(title=title, defaultextension=".txt", initialfile=name, parent=w)
            if path:
                self.write_file(path, text)
        self.btn(bar, t("close"), w.destroy).pack(side="right")
        self.btn(bar, t("save"), save, "Accent.TButton").pack(side="right", padx=4)
        box = tk.Text(f, wrap="word", relief="flat", bg=self.c["field"], fg=self.c["fg"], width=1, height=1)
        box.pack(fill="both", expand=True)
        box.insert("end", text)
        box.configure(state="disabled")
        return w

    def write_file(self, path, text):
        try:
            with open(path, "w", encoding="utf-8") as f:
                f.write(text)
        except OSError as e:
            return messagebox.showerror("ADB Manager", t("error.x", e=e))
        core.log(t("dump.done", path=path))

    def app_label(self, pkg):
        labels, _ = self.helper.get(self.serial()) or ({}, {})
        return labels.get(pkg) or core.app_name(pkg)

    # --- diagnostics page ---
    def build_diag(self, pg):
        nb = self.diag_nb = ttk.Notebook(pg)
        nb.pack(fill="both", expand=True)
        check, mon, speed = (ttk.Frame(nb, padding=(0, 8, 0, 0)) for _ in range(3))
        for f, key in ((check, "diag.check"), (mon, "diag.monitor"), (speed, "diag.speed")):
            nb.add(f, text=t(key))

        bar = ttk.Frame(check)
        bar.pack(fill="x")
        ws = [self.btn(bar, t("chk.run"), self.run_check, "Accent.TButton"), self.btn(bar, t("net.run"), self.run_network),
              self.btn(bar, t("sens.run"), self.run_sensors), self.btn(bar, t("screen.run"), self.run_screen_test),
              self.btn(bar, t("report.run"), self.run_report)]
        bar.bind("<Configure>", lambda e: self.flow(bar, ws, e.width, 4))
        self.para(check, t("diag.help"), "Dim.TLabel", pady=(6, 6))
        box, self.chk = self.table(check, (("k", "col.param", 180, "w"), ("v", "col.value", 260, "w")))
        box.pack(fill="both", expand=True)
        self.chk.tag_configure("warn", foreground=self.c["err"])
        self.chk.tag_configure("ok", foreground=self.c["ok"])

        self.mon_job, self.mon_prev, self.mon_on = None, None, False
        self.mon_btn = self.btn(mon, t("mon.start"), self.toggle_monitor, "Accent.TButton")
        self.mon_btn.pack(anchor="w")
        self.mon = {}
        for key in ("cpu", "mem", "bat", "temp"):
            ttk.Label(mon, text=t("mon." + key), style="Dim.TLabel").pack(anchor="w", pady=(10, 0))
            self.mon[key] = ttk.Label(mon, text="—", font=self.fonts["h2"])
            self.mon[key].pack(anchor="w")
            if key != "temp":
                self.mon[key + ".bar"] = ttk.Progressbar(mon, maximum=100)
                self.mon[key + ".bar"].pack(fill="x")

        self.para(speed, t("speed.help"), "Dim.TLabel", pady=(0, 8))
        ttk.Label(speed, text=t("speed.anim")).pack(anchor="w")
        row = ttk.Frame(speed)
        row.pack(anchor="w", pady=(2, 10))
        for key, val in (("speed.off", "0"), ("speed.fast", "0.5"), ("speed.normal", "1.0")):
            self.btn(row, t(key), lambda v=val: self.apply_animation(v)).pack(side="left", padx=(0, 4))
        ttk.Label(speed, text=t("speed.density")).pack(anchor="w")
        row = ttk.Frame(speed)
        row.pack(anchor="w", pady=2)
        self.density = tk.StringVar()
        ttk.Entry(row, textvariable=self.density, width=6).pack(side="left")
        self.btn(row, t("apply"), self.apply_density).pack(side="left", padx=4)
        self.btn(row, t("speed.reset"), lambda: self.apply_density(0)).pack(side="left")
        self.btn(speed, t("speed.read"), self.read_speed).pack(anchor="w", pady=(10, 0))
        self.speed_lbl = ttk.Label(speed, text="", style="Dim.TLabel")
        self.speed_lbl.pack(anchor="w", pady=4)

    def fill_check(self, rows):
        self.chk.delete(*self.chk.get_children())
        for row in rows:
            key, val, mark = row if len(row) == 3 else (*row, "")
            self.chk.insert("", "end", values=(t(key) if key else "", val), tags=(mark,) if mark else ())

    def diag_task(self, fn, title):
        s = self.need_serial()
        if s:
            self.task(lambda: fn(s), lambda rows: self.serial() == s and self.fill_check(rows), busy=title)

    def run_check(self):
        self.diag_task(tools.check_phone, t("chk.run"))

    def run_network(self):
        self.diag_task(tools.network, t("net.run"))

    def run_sensors(self):
        self.diag_task(lambda s: [("", name) for name in tools.sensors(s)] or [("sens.run", "?")], t("sens.run"))

    def run_screen_test(self):
        s = self.need_serial()
        if s:
            self.run_act(t("screen.run"), tools.screen_test, s,
                         done=lambda: messagebox.showinfo(t("screen.run"), t("screen.how")))

    def run_report(self):
        s = self.need_serial()
        if s:
            self.task(lambda: tools.report(s), lambda text: self.text_window(t("report.title"), text), busy=t("report.run"))

    def toggle_monitor(self):
        if self.mon_on:
            return self.stop_monitor()
        s = self.need_serial()
        if not s:
            return
        self.mon_on, self.mon_prev = True, None
        self.mon_btn.config(text=t("stop"))
        self.monitor_tick(s)

    def stop_monitor(self):
        self.mon_on = False
        if self.mon_job:
            self.root.after_cancel(self.mon_job)
            self.mon_job = None
        self.mon_btn.config(text=t("mon.start"))

    def monitor_tick(self, s):
        self.mon_job = None
        if not self.mon_on or s != self.serial():
            return self.stop_monitor()

        def work():
            try:
                r = tools.sample(s)
            except RuntimeError as e:
                core.log(str(e))
                r = None
            self.later(self.monitor_show, s, r)
        threading.Thread(target=work, daemon=True).start()

    def monitor_show(self, s, r):
        if not self.mon_on or s != self.serial() or r is None:
            return self.stop_monitor()
        cpu = tools.cpu_percent(self.mon_prev, r["cpu"])
        self.mon_prev = r["cpu"]
        mem = r["mem"]
        share = round(100 * mem[0] / mem[1]) if mem else None
        self.mon["cpu"].config(text="—" if cpu is None else f"{cpu} %")
        self.mon["mem"].config(text="—" if not mem else t("storage.of", used=human(mem[0]), total=human(mem[1])))
        self.mon["bat"].config(text="—" if r["level"] is None else f"{r['level']} %")
        self.mon["temp"].config(text="—" if r["temp"] is None else f"{r['temp']:.1f} °C")
        for key, val in (("cpu", cpu), ("mem", share), ("bat", r["level"])):
            self.mon[key + ".bar"].config(value=val or 0)
        self.mon_job = self.root.after(MONITOR_MS, self.monitor_tick, s)

    def read_speed(self):
        s = self.need_serial()
        if s:
            def done(r):
                self.speed_info = r
                self.density.set(str(r["density"] or ""))
                self.speed_lbl.config(text=t("speed.now", anim=r["anim"], d=r["density"], f=r["physical"]))
            self.task(lambda: tools.speed_get(s), done, busy=t("diag.speed"))

    def apply_animation(self, value):
        s = self.need_serial()
        if s:
            self.run_act(t("speed.anim"), tools.set_animation, s, value, done=self.read_speed)

    def apply_density(self, value=None):
        s = self.need_serial()
        if not s:
            return
        if value is None:
            text = self.density.get().strip()
            if not text.isdigit():
                return messagebox.showinfo(t("speed.density"), t("speed.range"))
            value = int(text)

        def work():
            ok, out = tools.set_density(s, value, tools.speed_get(s)["physical"])
            self.result(t("speed.density"), ok, out)
            return ok, out

        def done(r):
            if not r[0]:
                messagebox.showerror(t("speed.density"), core.short(r[1]))
            self.read_speed()
        self.task(work, done, busy=t("speed.density"))

    # --- DNS and text (Tools) ---
    def set_dns(self, host):
        s = self.need_serial()
        if s:
            self.run_act(t("dns.title"), tools.dns_set, s, host, done=lambda: messagebox.showinfo(
                t("dns.title"), t("dns.done", host=host) if host else t("dns.done_off")))

    def send_text(self):
        s, text = self.need_serial(), self.text_in.get()
        if s and text:
            self.run_act(t("text.send"), tools.send_text, s, text, done=lambda: self.text_in.delete(0, "end"))

    # --- storage analysis ---
    def storage_window(self):
        s = self.need_serial()
        if not s:
            return
        w, f = self.window(t("stor.title"))
        nb = ttk.Notebook(f)
        nb.pack(fill="both", expand=True)
        trees = {}
        for key, cols in (("apps", (("name", "col.name", 260, "w"), ("size", "col.size", 90, "e"))),
                          ("folders", (("name", "col.name", 260, "w"), ("size", "col.size", 90, "e"))),
                          ("files", (("name", "col.name", 360, "w"), ("size", "col.size", 90, "e")))):
            page = ttk.Frame(nb, padding=(0, 6, 0, 0))
            nb.add(page, text=t("stor." + key))
            box, trees[key] = self.table(page, cols, "extended")
            box.pack(fill="both", expand=True)
        bar = ttk.Frame(f)
        bar.pack(side="bottom", fill="x", pady=(8, 0), before=nb)

        def delete():
            paths = [p for p in trees["files"].selection()]
            if not paths:
                return messagebox.showinfo(t("stor.title"), t("files.pick"), parent=w)
            if not messagebox.askyesno(t("files.del.title"), t("files.del.ask", names="\n".join(paths[:10])),
                                       icon="warning", default="no", parent=w):
                return

            def work():
                gone = []
                for p in paths:
                    ok, out = core.rm(s, p)
                    self.result(f"{t('files.del.title')} {p}", ok, out)
                    gone += [p] if ok else []
                return gone

            def done(gone):
                if w.winfo_exists():
                    trees["files"].delete(*gone)
            self.task(work, done, busy=t("files.del.title"))
        self.btn(bar, t("close"), w.destroy).pack(side="right")
        self.btn(bar, t("stor.delete"), delete, "Danger.TButton").pack(side="left")

        def done(r):
            if not w.winfo_exists():
                return
            apps, folders, files = r
            for pkg, n in apps[:200]:
                trees["apps"].insert("", "end", values=(f"{self.app_label(pkg)} ({pkg})", human(n)))
            for path, n in folders:
                trees["folders"].insert("", "end", values=(path, human(n)))
            for path, n in files:
                trees["files"].insert("", "end", iid=path, values=(path, human(n)))
        self.task(lambda: (tools.app_sizes(s), tools.folder_sizes(s), tools.big_files(s)), done, busy=t("stor.title"))

    # --- photo and video copy ---
    def media_backup(self):
        s = self.need_serial()
        folder = s and filedialog.askdirectory(title=t("media.folder"))
        if not folder:
            return

        def work():
            files = tools.media_list(s)
            new = tools.media_new(files, folder)
            fails, done = [], 0
            for i, (path, _, dest) in enumerate(new, 1):
                if i % 5 == 1:
                    self.later(self.status.config, {"text": t("media.step", i=i, n=len(new))})
                ok, out = tools.media_copy(s, path, dest)
                done += ok
                if not ok:
                    fails.append((path, out))
                    if "not found" in out or "offline" in out:  # the phone is gone: the rest would fail too
                        break
            core.log(t("media.done", n=done, old=len(files) - len(new), f=len(fails)))
            return len(files), len(new), done, fails

        def done(r):
            total, new, ok, fails = r
            msg = t("media.done", n=ok, old=total - new, f=len(fails))
            if fails:
                msg += "\n\n" + "\n".join(f"{os.path.basename(p)}: {core.short(o, 100)}" for p, o in fails[:8])
            (messagebox.showwarning if fails else messagebox.showinfo)(t("media.title"), msg)
        self.task(work, done, busy=t("media.title"))

    # --- permissions and background ---
    def permissions_window(self, only=None):
        """Who may use the camera, microphone... ; only: the permissions of one app."""
        s = self.need_serial()
        if not s:
            return
        w, f = self.window(t("perm.title"), "700x460")
        top = ttk.Frame(f)
        top.pack(fill="x")
        group = tk.StringVar(value="all" if only else "camera")
        ws = [ttk.Radiobutton(top, text=t("perm." + g), value=g, variable=group, command=lambda: fill())
              for g in (["all"] if only else []) + list(tools.PERMS)]
        top.bind("<Configure>", lambda e: self.flow(top, ws, e.width, 8))
        bar = ttk.Frame(f)
        bar.pack(side="bottom", fill="x", pady=(8, 0))
        box, tree = self.table(f, (("app", "col.name", 260, "w"), ("perm", "perm.col", 220, "w"), ("on", "col.state", 90, "w")),
                               "extended")
        box.pack(fill="both", expand=True, pady=(8, 0))
        data = {}

        def fill():
            tree.delete(*tree.get_children())
            for pkg in sorted([only] if only else data, key=lambda p: self.app_label(p).lower()):
                for perm, on in sorted(data.get(pkg, {}).items()):
                    if group.get() in ("all", tools.GROUP_OF[perm]):
                        tree.insert("", "end", iid=f"{pkg} {perm}", values=(
                            self.app_label(pkg), perm.rsplit(".", 1)[-1], t("perm.on" if on else "perm.off")))

        def change(grant):
            rows = [i.split(" ", 1) for i in tree.selection()]
            if not rows:
                return messagebox.showinfo(t("perm.title"), t("files.pick"), parent=w)

            def work():
                fails = []
                for pkg, perm in rows:
                    ok, out = tools.set_permission(s, pkg, perm, grant)
                    self.result(f"{t('perm.title')} {pkg} {perm.rsplit('.', 1)[-1]}", ok, out)
                    if ok:
                        data[pkg][perm] = grant
                    else:
                        fails.append((pkg, out))
                return fails

            def done(fails):
                if w.winfo_exists():
                    fill()
                    self.report(t("perm.title"), fails, reload=False)
            self.task(work, done, busy=t("perm.title"))
        self.btn(bar, t("close"), w.destroy).pack(side="right")
        self.btn(bar, t("perm.revoke"), lambda: change(False), "Danger.TButton").pack(side="left")
        self.btn(bar, t("perm.grant"), lambda: change(True)).pack(side="left", padx=4)

        def done(r):
            if w.winfo_exists():
                data.update(r)
                fill()
        self.task(lambda: tools.permissions(s), done, busy=t("perm.title"))

    def app_permissions(self):
        sel = self.tree.selection()
        self.permissions_window(sel[0] if len(sel) == 1 else None)

    def restrict_background(self, on):
        s = self.need_serial()
        pkgs = s and self.selected()
        if not pkgs:
            return
        pkgs = [p for p in pkgs if not core.is_critical(p)]
        title = t("bg.on" if on else "bg.off")

        def work():
            fails = []
            for p in pkgs:
                ok, out = tools.bg_restrict(s, p, on)
                self.result(f"{title} {p}", ok, out)
                fails += [] if ok else [(p, out)]
            return fails

        def done(fails):
            self.report(title, fails, reload=False)
            if not fails:
                messagebox.showinfo(title, t("bg.done", n=len(pkgs)))
        self.task(work, done, busy=title)

    # --- history ---
    def history_window(self):
        w, f = self.window(t("hist.title"), "720x440")
        self.para(f, t("hist.help"), "Dim.TLabel", pady=(0, 6))
        bar = ttk.Frame(f)
        bar.pack(side="bottom", fill="x", pady=(8, 0))
        box, tree = self.table(f, (("time", "col.time", 130, "w"), ("act", "col.action", 140, "w"),
                                   ("app", "col.name", 260, "w"), ("serial", "col.serial", 110, "w")), "extended")
        box.pack(fill="both", expand=True)
        entries = tools.history()

        def fill():
            tree.delete(*tree.get_children())
            for i in range(len(entries) - 1, -1, -1):
                e = entries[i]
                tree.insert("", "end", iid=str(i), values=(e.get("time", ""), t("hist." + e["action"]),
                                                           f"{core.app_name(e['pkg'])} ({e['pkg']})", e["serial"]))

        def undo():
            s = self.need_serial()
            if not s:
                return
            picked = sorted((int(i) for i in tree.selection()), reverse=True)
            usable = [i for i in picked if entries[i]["serial"] == s and tools.can_undo(entries[i])]
            if not usable:
                return messagebox.showinfo(t("hist.title"), t("hist.cannot"), parent=w)
            if not messagebox.askyesno(t("hist.title"), t("hist.ask", n=len(usable)), parent=w):
                return

            def work():
                done, fails = [], []
                for i in usable:
                    e = entries[i]
                    ok, out = tools.undo(s, e)
                    self.result(f"{t('hist.undo')} {e['pkg']}", ok, out)
                    (done if ok else fails).append(i if ok else (e["pkg"], out))
                return done, fails

            def after(r):
                gone, fails = r
                for i in sorted(gone, reverse=True):
                    del entries[i]
                tools.history_save(entries)
                if w.winfo_exists():
                    fill()
                self.report(t("hist.title"), fails)
            self.task(work, after, busy=t("hist.undo"))
        self.btn(bar, t("close"), w.destroy).pack(side="right")
        self.btn(bar, t("hist.undo"), undo, "Accent.TButton").pack(side="left")
        fill()

    # --- installing bundles, folders and dropped files ---
    def install_paths(self, s, groups):
        """groups: lists of files that make one app (one bundle file, one APK, or split parts)."""
        def work():
            res = []
            for i, g in enumerate(groups, 1):
                name = ", ".join(os.path.basename(p) for p in g)
                if len(groups) > 1:
                    self.later(self.status.config, {"text": t("apk.progress", i=i, n=len(groups), name=name)})
                ok, out = tools.install_file(s, g[0]) if len(g) == 1 else core.install_apk(s, *g)
                self.result(f"{t('title.install')} {name}", ok, out)
                res.append((name, ok, out))
            return res

        def done(res):  # new or updated apps: ask versions and sizes again (after, so a load meanwhile can't keep old ones)
            self.vers.pop(s, None)
            self.sizes = {k: v for k, v in self.sizes.items() if k[0] != s}
            fails = [(name, out) for name, ok, out in res if not ok]
            self.report(t("title.apk"), fails, show=len(res) == 1)
            if len(res) > 1:  # separate apps: one line per file
                lines = [f"✓ {name}" if ok else f"✗ {name}: {core.short(out, 120)}" for name, ok, out in res]
                (messagebox.showerror if fails else messagebox.showinfo)(t("title.apk"), t(
                    "apk.report", ok=len(res) - len(fails), n=len(res)) + "\n\n" + "\n".join(lines[:20]))
        self.task(work, done, busy=t("title.apk"))

    def install_folder(self):
        s = self.need_serial()
        folder = s and filedialog.askdirectory(title=t("apk.folder"))
        if not folder:
            return
        try:
            paths = tools.folder_apps(folder)
        except OSError as e:
            return messagebox.showerror(t("title.apk"), t("error.x", e=e))
        if not paths:
            return messagebox.showinfo(t("title.apk"), t("apk.folder.none"))
        names = "\n".join(os.path.basename(p) for p in paths[:15]) + (t("more", n=len(paths) - 15) if len(paths) > 15 else "")
        if messagebox.askyesno(t("title.apk"), t("apk.folder.ask", n=len(paths)) + "\n\n" + names):
            self.install_paths(s, [[p] for p in paths])

    def dropped(self, paths):
        """Files dragged onto the window."""
        good = [p for p in paths if p.lower().endswith((".apk",) + tools.BUNDLE_EXT) and os.path.isfile(p)]
        if not good:
            return messagebox.showinfo(t("title.apk"), t("drop.bad"))
        s = self.need_serial()
        if s and messagebox.askyesno(t("title.apk"), t("apk.folder.ask", n=len(good)) + "\n\n" + "\n".join(
                os.path.basename(p) for p in good[:15])):
            self.install_paths(s, [[p] for p in good])

    def enable_drop(self):
        """Drag and drop needs the tkinterdnd2 library; without it the program just works as before."""
        try:
            from tkinterdnd2 import DND_FILES, TkinterDnD
            TkinterDnD._require(self.root)
            self.root.drop_target_register(DND_FILES)
            self.root.dnd_bind("<<Drop>>", lambda e: self.root.after(50, self.dropped, list(self.root.tk.splitlist(e.data))))
        except Exception as e:  # missing library or a Tk that cannot load it
            if getattr(sys, "frozen", False):
                core.log(t("error.x", e=e))

    # --- Wi‑Fi by QR code ---
    def qr_window(self):
        try:
            import segno
        except ImportError:  # running from source without it
            return messagebox.showerror("Wi‑Fi", t("qr.lib"))
        name, password, text = tools.qr_new()
        w, f = self.modal(t("qr.title"))
        ttk.Label(f, text=t("qr.help"), wraplength=360, justify="left").pack(anchor="w", pady=(0, 8))
        matrix = segno.make(text, error="m", micro=False).matrix
        cell = max(3, 240 // (len(matrix) + 8))
        side = cell * (len(matrix) + 8)  # quiet zone of 4 modules
        cv = tk.Canvas(f, width=side, height=side, bg=WHITE, highlightthickness=0)  # black on white in every theme
        cv.pack()
        for y, row in enumerate(matrix):
            for x, bit in enumerate(row):
                if bit:
                    cv.create_rectangle((x + 4) * cell, (y + 4) * cell, (x + 5) * cell, (y + 5) * cell, fill="#000000", width=0)
        note = ttk.Label(f, text=t("qr.wait"), style="Dim.TLabel", wraplength=360)
        note.pack(pady=8)
        gone = threading.Event()
        w.bind("<Destroy>", lambda e: e.widget is w and gone.set(), add="+")
        self.btn(f, t("cancel"), w.destroy).pack(anchor="e")

        def work():
            r = tools.qr_pair(name, password, stop=gone.is_set)
            if not gone.is_set():
                self.later(done, r)

        def done(r):
            ok, out = r
            self.result(t("log.pair", a="QR"), ok, out)
            if not w.winfo_exists():
                return
            if ok:
                w.destroy()
                messagebox.showinfo("Wi‑Fi", t("pair.ok"))
                self.refresh()
            else:
                note.config(text=t("pair.fail", e=core.short(out)))
        threading.Thread(target=work, daemon=True).start()

    # --- first steps ---
    def guide(self):
        w, f = self.modal(t("guide.title"))
        for i in range(1, 6):
            row = ttk.Frame(f)
            row.pack(fill="x", pady=4)
            cv = tk.Canvas(row, width=30, height=30, bg=self.c["card"], highlightthickness=0)
            cv.create_oval(2, 2, 28, 28, fill=self.c["acc"], outline=self.c["acc"])
            cv.create_text(15, 15, text=str(i), fill=WHITE, font=self.fonts["bold"])
            cv.pack(side="left", padx=(0, 8))
            ttk.Label(row, text=t(f"guide.{i}"), wraplength=400, justify="left").pack(side="left")
        self.btn(f, t("close"), w.destroy, "Accent.TButton").pack(anchor="e", pady=(8, 0))

    # --- diagnostic file ---
    def save_diagnostics(self):
        path = filedialog.asksaveasfilename(title=t("diag.file"), defaultextension=".txt",
                                            initialfile=time.strftime("adb-manager-diag-%Y%m%d-%H%M.txt"))
        if not path:
            return
        s = self.serial()
        self.task(lambda: tools.diagnostics(s), lambda text: (self.write_file(path, text), messagebox.showinfo(
            t("diag.file"), t("dump.done", path=path))), busy=t("diag.file"))
