"""Running processes (inside the Apps page)."""
import tkinter as tk
from tkinter import messagebox, ttk

import adbcore as core
from common import ICON, WHITE, human
from i18n import t


class ProcsPage:
    """Methods of App (see app.py)."""

    # --- processes ---
    def build_procs(self, pg):
        self.legend(pg, ("err", "leg.pcrit"), ("warn", "leg.sys"), ("fg", "leg.user"), ("dim", "leg.pnative"))
        bar = ttk.Frame(pg, padding=(0, 6, 0, 0))
        bar.pack(side="bottom", fill="x")
        self.pmenu = tk.Menu(self.root, tearoff=0, bg=self.c["card"], fg=self.c["fg"], activebackground=self.c["acc"],
                             activeforeground=WHITE, relief="flat", borderwidth=1)
        self.pact_i = {}  # by index, not label (labels change with language)
        self.pmenu.add_command(label=t("proc.stop"), command=self.stop_procs)
        self.pact_i["stop"] = self.pmenu.index("end")
        self.pmenu.add_command(label=t("act.uninstall"), command=self.uninstall_procs)
        self.pact_i["del"] = self.pmenu.index("end")
        self.pact_btn = self.btn(bar, t("apps.actions") + " ▾", self.show_pact_menu, "Accent.TButton")
        self.pact_btn.pack(side="left")
        self.btn(bar, t("reload"), self.load_procs).pack(side="left", padx=4)
        self.proc_note = self.para(pg, t("proc.help"), "Dim.TLabel", side="bottom", pady=(4, 0))
        mid = ttk.Frame(pg)
        mid.pack(fill="both", expand=True)
        self.ptree = ttk.Treeview(mid, columns=("pkg", "pid", "mem", "user"), show="tree headings", selectmode="extended",
                                  style="Apps.Treeview")
        self.ptree.heading("#0", text=t("col.proc"), anchor="w")
        self.ptree.column("#0", width=220, minwidth=80, stretch=True)
        for col, w in (("pkg", 200), ("pid", 60), ("mem", 80), ("user", 80)):
            self.ptree.heading(col, text=t("col." + col), anchor="w")
            self.ptree.column(col, width=w, minwidth=40, stretch=False)
        sb = ttk.Scrollbar(mid, orient="vertical", command=self.ptree.yview)
        self.ptree.configure(yscrollcommand=sb.set)
        self.ptree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self.ptree.tag_configure("crit", foreground=self.c["err"])
        self.ptree.tag_configure("native", foreground=self.c["dim"])
        self.ptree.tag_configure("sys", foreground=self.c["warn"])
        self.ptree.tag_configure("group", font=self.fonts["bold"])
        self.ptree.bind("<<TreeviewSelect>>", lambda e: self.on_proc_select())
        self.ptree.bind("<Button-3>", self.proc_menu)

    def show_pact_menu(self):
        self.update_pact_menu()
        b = self.pact_btn
        self.pmenu.tk_popup(b.winfo_rootx(), b.winfo_rooty() + b.winfo_height())

    def proc_menu(self, e):
        """Right‑click: select the row under the cursor (unless already in the selection) and show the action menu."""
        row = self.ptree.identify_row(e.y)
        if row and row not in self.ptree.selection():
            self.ptree.selection_set(row)
        if self.sel_procs():
            self.update_pact_menu()
            self.pmenu.tk_popup(e.x_root, e.y_root)

    def update_pact_menu(self):
        """Grey the actions when nothing stoppable (native/crit only) is selected."""
        if not hasattr(self, "pact_i"):
            return
        ok = any(self.proc_kind(p) in ("sys", "user") for p in self.sel_procs())
        st = "normal" if ok else "disabled"
        self.pmenu.entryconfigure(self.pact_i["stop"], state=st)
        self.pmenu.entryconfigure(self.pact_i["del"], state=st)

    def load_procs(self):
        s = self.serial()
        if not s:
            return

        def done(r):
            if self.serial() == s:
                self.procs, self.proc_extra = r
                self.procs_for = s
                self.fill_procs()
        self.task(lambda: (core.processes(s), core.home_and_ime(s)), done, busy=t("tab.procs"))

    def proc_kind(self, p):
        """native (no package: needs root) | crit (never stopped) | sys | user."""
        if not p["pkg"]:
            return "native"
        if core.protected(p["pkg"], self.proc_extra):
            return "crit"
        return "user" if p["own"] else "sys"

    def fill_procs(self):
        q = self.q.get().strip().lower()
        open_ = {g: self.ptree.item(g, "open") for g in ("#user", "#sys") if self.ptree.exists(g)}
        self.ptree.delete(*self.ptree.get_children())
        groups = {g: self.ptree.insert("", "end", iid="#" + g, open=open_.get("#" + g, True), tags=("group",))
                  for g in ("user", "sys")}
        n = {"user": 0, "sys": 0}
        labels, icons = self.helper.get(self.serial()) or ({}, {})  # same names and icons as the Apps list
        for p in sorted(self.procs, key=lambda p: -p["rss"]):
            pkg = p["pkg"]
            name = (labels.get(pkg) or core.app_name(pkg)) + p["name"][len(pkg):] if pkg else p["name"]  # keep ":service"
            if q and q not in f"{name} {p['name']}".lower():
                continue
            g = "user" if p["own"] else "sys"
            kind = self.proc_kind(p)
            img = pkg and icons.get(pkg) and self.image(icons[pkg], ICON)
            self.ptree.insert(groups[g], "end", iid=str(p["pid"]), text=name, tags=(kind,), image=img or "",
                              values=(pkg or "", p["pid"], human(p["rss"] * 1024), p["user"]))
            n[g] += 1
        for g in n:
            self.ptree.item("#" + g, text=f"{t('proc.g' + g)} ({n[g]})")
        self.on_proc_select()

    def sel_procs(self):
        by = {str(p["pid"]): p for p in self.procs}
        return [by[i] for i in self.ptree.selection() if i in by]

    def on_proc_select(self):
        kinds = {self.proc_kind(p) for p in self.sel_procs()}
        self.proc_note.config(text=t("proc.native") if kinds == {"native"} else t("proc.crit") if kinds == {"crit"}
                              else t("proc.help"))
        self.sel_buttons()

    def uninstall_procs(self):
        """Delete the apps behind the selected processes (same asks as in the app list: normal apps go for good)."""
        s = self.need_serial()
        sel = s and [p for p in self.sel_procs() if self.proc_kind(p) in ("sys", "user")]
        if not sel:
            return s and messagebox.showinfo("ADB Manager", t("proc.pick"))
        pkgs = list(dict.fromkeys(p["pkg"] for p in sel))
        self.task(lambda: core._pm(s, "-s", "-u"), lambda system: self.do("uninstall", pkgs, system), busy=t("tab.procs"))

    def stop_procs(self):
        s = self.need_serial()
        sel = s and self.sel_procs()
        if not sel:
            return s and messagebox.showinfo("ADB Manager", t("proc.pick"))
        title = t("proc.title")
        skip = [f"{p['name']} — " + t("proc.native" if self.proc_kind(p) == "native" else "proc.crit")
                for p in sel if self.proc_kind(p) in ("native", "crit")]
        pkgs = list(dict.fromkeys(p["pkg"] for p in sel if self.proc_kind(p) in ("sys", "user")))
        if skip:
            messagebox.showinfo(title, t("proc.skipped") + "\n\n" + "\n".join(skip[:10]))
        if not pkgs:
            return
        lst = "\n".join(f"{core.app_name(p)} ({p})" for p in pkgs[:15])
        system = [p for p in sel if self.proc_kind(p) == "sys"]
        if system:  # a system app may be needed now: strong warning, default "No"
            if not messagebox.askyesno(t("proc.sys_title"), t("proc.ask", n=len(pkgs)) + f"\n\n{lst}\n\n" + t("proc.sys_text"),
                                       icon="warning", default="no"):
                return
        elif not self.cfg.get("quiet") and not messagebox.askyesno(title, t("proc.ask", n=len(pkgs)) + f"\n\n{lst}"):
            return

        def work():
            fails = []
            for p in pkgs:
                ok, out = core.force_stop(s, p)
                self.result(f"{title} {p}", ok, out)
                fails += [] if ok else [(p, out)]
            return fails

        def done(fails):
            self.report(title, fails, reload=False)
            self.load_procs()
        self.task(work, done, busy=title)
