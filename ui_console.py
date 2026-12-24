"""Terminal tab: shell, adb, fastboot and live logcat."""
import queue
import threading
import tkinter as tk
from tkinter import messagebox, ttk

import adbcore as core
from common import WHITE, QUICK, NAV_KEYS, MAX_LINES
from i18n import t


class ConsolePage:
    """Methods of App (see app.py)."""

    def build_console(self, pg):
        top = ttk.Frame(pg)
        top.pack(fill="x")
        self.mode = tk.StringVar(value="shell")
        for text, val in (("Shell", "shell"), ("LogCat", "logcat"), ("Fastboot", "fastboot")):
            rb = ttk.Radiobutton(top, text=text, value=val, variable=self.mode, command=self.set_mode)
            rb.pack(side="left", padx=(0, 6))
            if val == "fastboot" and not core.find_tool("fastboot"):
                rb.state(["disabled"])
        self.find_q = ttk.Entry(top, width=12)
        self.find_q.bind("<Return>", lambda e: self.find())
        self.btn(top, t("find"), self.find).pack(side="right")
        self.find_q.pack(side="right", padx=4, fill="x", expand=True)
        bottom = ttk.Frame(pg, padding=(0, 4, 0, 0))
        bottom.pack(side="bottom", fill="x")
        self.cmd = ttk.Entry(bottom)
        self.cmd.bind("<Return>", lambda e: self.run_cmd())
        self.run_btn = self.btn(bottom, t("run"), self.run_cmd, "Accent.TButton")
        for b in (self.btn(bottom, t("copy"), self.copy_out), self.btn(bottom, t("clear"), self.clear_out),
                  self.run_btn):
            b.pack(side="right", padx=(4, 0))
        self.cmd.pack(side="left", fill="x", expand=True)
        mid = ttk.Frame(pg, padding=(0, 4, 0, 0))
        mid.pack(fill="both", expand=True)
        q = ttk.Frame(mid)
        q.pack(side="right", fill="y", padx=(6, 0))
        ttk.Label(q, text=t("quick")).pack(anchor="w")
        qb = ttk.Frame(q)
        qb.pack(side="bottom", fill="x")
        self.btn(qb, "+", self.add_quick).pack(side="left", fill="x", expand=True)
        self.btn(qb, "−", self.del_quick).pack(side="left", fill="x", expand=True, padx=(4, 0))
        c = self.c
        self.quick = tk.Listbox(q, width=18, height=4, activestyle="none", relief="flat", exportselection=False,
                                bg=c["field"], fg=c["fg"], highlightbackground=c["border"], selectbackground=c["acc"],
                                selectforeground=WHITE)
        self.quick.pack(fill="both", expand=True)
        quick = self.cfg.get("quick")
        for cmd in quick if isinstance(quick, list) and all(isinstance(x, str) for x in quick) else QUICK:
            self.quick.insert("end", cmd)
        self.quick.bind("<Double-Button-1>", lambda e: self.pick_quick())
        self.quick.bind("<Return>", lambda e: self.pick_quick())
        osb = ttk.Scrollbar(mid, orient="vertical")
        osb.pack(side="right", fill="y")
        self.out = tk.Text(mid, width=1, height=1, wrap="word", relief="flat", borderwidth=1, yscrollcommand=osb.set,
                           bg=c["field"], fg=c["fg"], insertbackground=c["fg"], highlightbackground=c["border"],
                           selectbackground=c["acc"], selectforeground=WHITE)
        osb.configure(command=self.out.yview)
        self.out.pack(side="left", fill="both", expand=True)
        self.out.tag_configure("found", background=c["acc"], foreground=WHITE)
        self.out.bind("<Key>", self.out_key)
        if not core.find_tool("fastboot"):
            self.write_out(t("fb.none"))

    # --- console ---
    def write_out(self, text):
        follow = self.out.yview()[1] >= 0.999  # user scrolled up to read: do not jump to the end
        self.out.insert("end", text if text.endswith("\n") else text + "\n")
        extra = int(self.out.index("end-1c").split(".")[0]) - MAX_LINES
        if extra > 0:
            self.out.delete("1.0", f"{extra + 1}.0")
        if follow:
            self.out.see("end")

    def out_key(self, e):
        """Output is read-only: only copy, select all and moving around (Ctrl+V/X/H/D would edit it)."""
        ctrl = e.state & 4
        # Cyrillic_es/ef: the same C/A keys with the Russian layout on
        if ctrl and e.keysym.lower() in ("c", "a", "cyrillic_es", "cyrillic_ef") or not ctrl and e.keysym in NAV_KEYS:
            return None
        return "break"

    def set_mode(self):
        self.stop_logcat()
        self.run_btn.config(text=t("start" if self.mode.get() == "logcat" else "run"))
        self.write_out("— " + t("mode." + self.mode.get()))

    def run_cmd(self):
        mode, cmd = self.mode.get(), self.cmd.get().strip()
        if mode == "logcat":
            return self.stop_logcat() if self.logproc else self.start_logcat(cmd)
        if self.logproc and mode != "logcat":  # a streaming "adb logcat" typed here: the button stops it
            return self.stop_logcat()
        if not cmd:
            return
        word, _, rest = cmd.partition(" ")
        if mode == "shell" and word.lower() in ("adb", "adb.exe"):
            return self.run_adb(rest.strip())
        if mode == "fastboot":
            # any word: "-s SERIAL flash ..." or "--slot all erase ..." must also ask
            if core.fb_dangerous(cmd) and not messagebox.askyesno(
                    "Fastboot", t("fb.ask", cmd=cmd), icon="warning", default="no"):
                return
            work = lambda: core.fastboot(cmd)
        else:
            s = self.need_serial()
            if not s or core.shell_dangerous(cmd) and not messagebox.askyesno(
                    "adb", t("adb.ask", cmd="shell " + cmd), icon="warning", default="no"):
                return
            work = lambda: core.shell(s, cmd)
        self.write_out(f"$ {cmd}")
        core.log(t("console.log", mode=mode, cmd=cmd))

        def done(r):
            ok, out = r
            if "timed out" in out:
                out = t("timeout")
            self.write_out(out or (t("empty") if ok else t("error")))
            if not ok:
                self.write_out(t("cmd.failed"))
        self.task(work, done, busy=t("busy.cmd", cmd=cmd, s=60 if mode == "shell" else 120))

    def run_adb(self, rest):
        """Terminal: "adb <rest>" as typed (devices, shell <cmd>, logcat, pull...); output shows here."""
        serial = self.serial()
        try:
            args = core.adb_args(serial, rest)
        except ValueError as e:
            return self.write_out(f"$ adb {rest}\n{e}")
        except LookupError:
            return self.need_serial()
        sub = core.adb_sub(args)
        # shortcut: the stream always runs on the selected phone (a typed `-s OTHER` is ignored), fix if users ask
        if sub == "logcat" and "-d" not in args:  # streams until stopped: same path as the LogCat mode
            return self.start_logcat(" ".join(args[args.index("logcat") + 1:]))
        if core.adb_dangerous(args) and not messagebox.askyesno("adb", t("adb.ask", cmd=rest), icon="warning", default="no"):
            return
        self.write_out(f"$ adb {rest}")
        core.log(t("console.log", mode="adb", cmd="pair ***" if sub == "pair" else rest))  # the pairing code is a secret

        def done(r):
            ok, out = r
            self.write_out(t("timeout") if "timed out" in out else out or (t("empty") if ok else t("error")))
            if not ok:
                self.write_out(t("cmd.failed"))
        self.task(lambda: core.run(args, timeout=120), done, busy=t("busy.cmd", cmd="adb " + rest, s=120))

    def start_logcat(self, args):
        s = self.need_serial()
        if not s:
            return
        try:
            self.logproc = proc = core.logcat(s, args)
        except (OSError, ValueError) as e:
            self.write_out(t("logcat.fail", e=e))
            return
        self.log_for = s
        self.run_btn.config(text=t("stop"))
        core.log(t("logcat.started") + (t("logcat.filter", f=args) if args else ""))
        q = queue.SimpleQueue()

        def reader():
            for line in proc.stdout:
                q.put(line)
            q.put(None)  # end of stream
        threading.Thread(target=reader, daemon=True).start()
        self.root.after(100, self.poll_logcat, proc, q)

    def poll_logcat(self, proc, q):
        """UI thread, every 100 ms: one insert for all new lines, so a fast logcat cannot freeze the window."""
        lines = []
        while not q.empty():
            lines.append(q.get())
        end = lines[-1:] == [None]
        if proc is self.logproc:  # lines of a stopped logcat are dropped
            text = "".join(lines[:-1] if end else lines)
            if text:
                self.write_out(text)
            if end:  # ended by itself (phone gone)
                self.logproc = None
                self.run_btn.config(text=t("start" if self.mode.get() == "logcat" else "run"))
                self.write_out(t("logcat.stopped"))
        if not end:
            self.root.after(100, self.poll_logcat, proc, q)

    def stop_logcat(self):
        proc, self.logproc = self.logproc, None
        if proc:
            proc.kill()
            self.run_btn.config(text=t("start"))
            self.write_out(t("logcat.stopped"))

    def clear_out(self):
        self.out.delete("1.0", "end")

    def copy_out(self):
        try:
            text = self.out.get("sel.first", "sel.last")
        except tk.TclError:  # nothing selected: copy everything
            text = self.out.get("1.0", "end-1c")
        self.root.clipboard_clear()
        self.root.clipboard_append(text)

    def find(self):
        q = self.find_q.get()
        start = "insert+1c" if self.out.tag_ranges("found") else "1.0"  # next match on repeated «Найти»
        self.out.tag_remove("found", "1.0", "end")
        if not q:
            return
        pos = self.out.search(q, start, nocase=True, stopindex="end") or self.out.search(q, "1.0", nocase=True)
        if not pos:
            self.status.config(text=t("notfound", q=q))
            return
        end = f"{pos}+{len(q)}c"
        self.out.tag_add("found", pos, end)
        self.out.mark_set("insert", pos)
        self.out.see(pos)

    def pick_quick(self):
        sel = self.quick.curselection()
        if sel:
            self.cmd.delete(0, "end")
            self.cmd.insert(0, self.quick.get(sel[0]))
            self.cmd.focus_set()

    def add_quick(self):
        cmd = self.cmd.get().strip()
        if not cmd:
            messagebox.showinfo(t("quick.title"), t("quick.help"))
        elif cmd not in self.quick.get(0, "end"):
            self.quick.insert("end", cmd)
            self.save_quick()

    def del_quick(self):
        sel = self.quick.curselection()
        if sel:
            self.quick.delete(sel[0])
            self.save_quick()

    def save_quick(self):
        self.cfg["quick"] = list(self.quick.get(0, "end"))
        self.save_cfg()
