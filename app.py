"""ADB Manager: GUI for managing Android apps over adb."""
import http.client
import json
import os
import shutil
import queue
import subprocess
import sys
import threading
import time
import tkinter as tk
import urllib.error
import webbrowser
from tkinter import filedialog, messagebox, ttk
from tkinter import font as tkfont

import adbcore as core
import updater

KINDS = {"Пользовательские": "user", "Системные": "system", "Отключённые": "disabled",
         "Удалённые": "removed", "Все": "all"}
THEMES = {  # one accent (amber) for both; dark is the default
    "dark": dict(bg="#1c1c1c", side="#141414", fg="#e7e5e4", field="#262626", btn="#333333",
                 sel="#f59e0b", selfg="#1c1c1c", crit="#f87171", dim="#8a8a8a", acc="#f59e0b", ok="#4ade80"),
    "light": dict(bg="#f5f5f4", side="#e7e5e4", fg="#1c1917", field="#ffffff", btn="#d6d3d1",
                  sel="#f59e0b", selfg="#1c1917", crit="#b91c1c", dim="#78716c", acc="#92400e", ok="#15803d"),
}
SECTIONS = ["▦ Приложения", "✦ Инструменты", "› Консоль", "⚙ Настройки", "ⓘ О программе"]
URL = f"https://github.com/{core.REPO}"
DEFAULTS = dict(auto_update=True, dark=True, font_size=9, alpha=100, quiet=False, adb="folder", kill_adb=False,
                keep_history=True)
LIMITS = dict(font_size=(8, 10), alpha=(50, 100))  # font above 10 clips buttons at the 700x480 minimum size
QUICK = ["getprop ro.product.model", "dumpsys battery", "pm list packages -3", "df -h", "wm density"]  # shell only: fastboot ones fail in Shell mode
NAV_KEYS = ("Left", "Right", "Up", "Down", "Prior", "Next", "Home", "End")
MAX_LINES = 5000  # console keeps the tail only: logcat never ends
SETTINGS = os.path.join(core.data_dir(), "settings.json")
ACTIONS = {  # key: (button text, log title, function)
    "uninstall": ("Удалить", "Удаление", core.uninstall),
    "restore": ("Восстановить", "Восстановление", core.restore),
    "disable": ("Отключить", "Отключение", core.disable),
    "enable": ("Включить", "Включение", core.enable),
}
STATES = {"device": "подключено", "unauthorized": "нет разрешения", "offline": "не в сети"}
HINTS = {None: "Устройство не найдено. Подключите телефон по USB и включите отладку.",
         "unauthorized": "Нет разрешения: подтвердите запрос на экране телефона и нажмите «Обновить».",
         "offline": "Устройство не в сети: переподключите кабель и нажмите «Обновить».",
         "device": "Подключено."}
CONFIRM = {  # first question, how to undo
    "uninstall": ("Удалить выбранные приложения ({n})?",
                  "Вернуть их можно так: «Показать» → «Удалённые», затем кнопка «Восстановить»."),
    "disable": ("Отключить выбранные приложения ({n})?", "Включить их обратно можно кнопкой «Включить»."),
}


class App:
    def __init__(self, root):
        self.root, self.pkgs, self.devs, self.btns, self.busy = root, [], [], [], 0
        self.hint = ""
        root.title(f"ADB Manager {core.VERSION}")
        root.geometry("920x640")
        root.minsize(700, 480)
        try:
            with open(SETTINGS, encoding="utf-8") as f:
                self.cfg = json.load(f)
        except (OSError, ValueError):
            self.cfg = {}
        if not isinstance(self.cfg, dict):  # e.g. settings.json holding [] or "dark"
            self.cfg = {}
        try:  # 1.0.x wrote settings.json only on a theme change, but always logged: a non-empty log = used before
            used = bool(self.cfg) or os.path.getsize(os.path.join(core.data_dir(), "adb-manager.log")) > 0
        except OSError:
            used = False
        updated = used and self.cfg.get("seen_version") != core.VERSION  # fresh install: nothing shown
        self.cfg.setdefault("dark", self.cfg.get("theme", "dark") == "dark")  # "theme": 1.0.x settings
        for k, v in DEFAULTS.items():  # a hand-edited value of the wrong type falls back to the default
            if type(self.cfg.get(k, v)) is not type(v):
                self.cfg[k] = v
        for k, (lo, hi) in LIMITS.items():  # hand-edited alpha 0 would make the window invisible
            self.cfg[k] = min(max(self.cfg.get(k, DEFAULTS[k]), lo), hi)
        self.style = ttk.Style(root)
        self.style.theme_use("clam")

        # left: device + Wi-Fi + navigation; right: the chosen section, hint line and log
        side = self.side = ttk.Frame(root, padding=8, style="Side.TFrame")  # width: its widest child
        side.pack(side="left", fill="y")
        self.state_lbl = ttk.Label(side, text="", style="State.TLabel")
        self.state_lbl.pack(fill="x")
        self.dev = ttk.Combobox(side, state="readonly", width=1)  # width=1: the sidebar sets it
        self.dev.pack(fill="x", pady=(4, 4))
        self.dev.bind("<<ComboboxSelected>>", lambda e: self.on_device())
        self.btn(side, "Обновить", self.refresh).pack(fill="x")
        ttk.Label(side, text="Wi‑Fi: IP-адрес (порт 5555 по умолчанию)", style="Side.TLabel",
                  wraplength=170).pack(fill="x", pady=(10, 2))
        self.addr = ttk.Combobox(side, values=self.cfg.get("history", []), width=1)
        self.addr.pack(fill="x")
        self.addr.bind("<Return>", lambda e: self.connect())
        row = ttk.Frame(side, style="Side.TFrame")
        row.pack(fill="x", pady=(4, 0))
        for i, (text, cmd) in enumerate((("Подключить", self.connect), ("Разорвать", self.disconnect))):
            self.btn(row, text, cmd).configure(width=0, padding=(1, 4))  # no 11-char minimum, but never clip the text
            self.btns[-1].pack(side="left", fill="x", expand=True, padx=(2 * i, 0))
        ttk.Separator(side).pack(fill="x", pady=10)
        self.nav = {}
        for name in SECTIONS:
            b = ttk.Button(side, text=name, style="Nav.TButton", command=lambda n=name: self.show(n))
            b.pack(fill="x", pady=1)
            self.nav[name] = b

        right = ttk.Frame(root)
        right.pack(side="left", fill="both", expand=True)
        lf = ttk.Frame(right, padding=(8, 0, 8, 8))
        lf.pack(side="bottom", fill="x")
        self.logbox = tk.Text(lf, height=4, state="disabled", wrap="word", relief="flat", borderwidth=1)
        lsb = ttk.Scrollbar(lf, orient="vertical", command=self.logbox.yview)
        self.logbox.configure(yscrollcommand=lsb.set)
        lsb.pack(side="right", fill="y")  # first, so a narrow window squeezes the text, not the scrollbar
        self.logbox.configure(width=1)
        self.logbox.pack(side="left", fill="x", expand=True)
        # own full-width row: long hints wrap instead of being cut off
        self.status = ttk.Label(right, text="", padding=(8, 4), justify="left")
        self.status.pack(side="bottom", fill="x")
        self.bar = ttk.Progressbar(right, maximum=1)  # shown only while an update downloads
        self.status.bind("<Configure>", lambda e: self.status.configure(wraplength=max(e.width - 16, 100)))
        self.pages = {n: ttk.Frame(right, padding=(8, 8, 8, 0)) for n in SECTIONS}
        self.build_apps(self.pages[SECTIONS[0]])
        self.build_settings(self.pages[SECTIONS[3]])
        self.build_about(self.pages[SECTIONS[4]])
        self.build_tools(self.pages[SECTIONS[1]])
        self.build_console(self.pages[SECTIONS[2]])
        self.page, self.info_for, self.rec = None, None, None
        self.show(SECTIONS[0])

        core.on_log = lambda line: self.later(self.add_log, line)
        core.log(f"Запуск ADB Manager {core.VERSION}")
        self.apply_settings()  # also picks adb
        root.after(100, self.refresh)
        root.protocol("WM_DELETE_WINDOW", self.close)
        if self.cfg.get("auto_update", True):
            threading.Thread(target=self.auto_update, daemon=True).start()
        if self.cfg.get("seen_version") != core.VERSION:
            self.cfg["seen_version"] = core.VERSION
            self.save_cfg()
            if updated and core.VERSION in updater.WHATS_NEW:
                root.after(800, lambda: messagebox.showinfo(f"Что нового в версии {core.VERSION}",
                                                            updater.WHATS_NEW[core.VERSION]))

    def close(self):
        self.stop_logcat()
        if self.rec:  # the adb client only; the phone stops screenrecord itself within 3 minutes
            self.rec[1].kill()
        self.root.destroy()  # window first: a hanging kill-server must not freeze it
        if self.cfg.get("kill_adb") and core.ADB:
            core.run(["kill-server"], timeout=10)  # shortcut: process lingers (no window) up to 10 s if adb hangs

    def show(self, name):
        if self.page == SECTIONS[3] and name != self.page:  # leaving settings: unsaved edits are dropped
            for k, var in self.var.items():
                var.set(self.cfg.get(k, DEFAULTS[k]))
        if self.page:
            self.pages[self.page].pack_forget()
            self.nav[self.page].configure(style="Nav.TButton")
        self.page = name
        self.pages[name].pack(fill="both", expand=True)
        if name == SECTIONS[1] and self.serial() and self.info_for != self.serial():
            self.load_info()
        self.nav[name].configure(style="NavSel.TButton")

    # --- sections ---
    def build_apps(self, pg):
        bar = ttk.Frame(pg)
        bar.pack(fill="x")
        ttk.Label(bar, text="Показать:").pack(side="left")
        self.kind = ttk.Combobox(bar, state="readonly", values=list(KINDS), width=17)
        self.kind.set("Пользовательские")
        self.kind.pack(side="left", padx=4)
        self.kind.bind("<<ComboboxSelected>>", lambda e: self.load())
        ttk.Label(bar, text="Поиск:").pack(side="left", padx=(8, 0))
        self.q = tk.StringVar()
        self.q.trace_add("write", lambda *a: self.fill())
        ttk.Entry(bar, textvariable=self.q).pack(side="left", fill="x", expand=True, padx=4)
        self.count = ttk.Label(pg, text="", style="Dim.TLabel")
        self.count.pack(anchor="e")

        acts = ttk.Frame(pg, padding=(0, 6, 0, 0))  # two rows: one row does not fit in 700 px
        acts.pack(side="bottom", fill="x")
        for key, (text, _, _) in ACTIONS.items():
            self.btn(acts, text, lambda k=key: self.do(k)).pack(side="left", padx=(0, 4))
        apk = ttk.Frame(pg, padding=(0, 4, 0, 4))
        apk.pack(side="bottom", fill="x", before=acts)
        self.btn(apk, "Установить APK", self.install).pack(side="left", padx=(0, 4))
        self.btn(apk, "Сохранить APK", self.backup).pack(side="left")
        apk.pack_forget()
        apk.pack(side="bottom", fill="x")

        mid = ttk.Frame(pg)
        mid.pack(fill="both", expand=True)
        self.tree = ttk.Treeview(mid, columns=("pkg", "type", "state"), show="headings", selectmode="extended")
        for col, text, w in (("pkg", "Приложение (пакет)", 220), ("type", "Тип", 150), ("state", "Состояние", 90)):
            self.tree.heading(col, text=text)
            self.tree.column(col, width=w, minwidth=60, stretch=col == "pkg")
        sb = ttk.Scrollbar(mid, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")

    def build_tools(self, pg):
        def box(text):  # label + button row: no frame titles, fits 700x480
            r = len(pg.grid_slaves(column=0))
            ttk.Label(pg, text=text).grid(row=r, column=0, sticky="w", pady=3, padx=(0, 8))
            f = ttk.Frame(pg)
            f.grid(row=r, column=1, sticky="w", pady=3)
            return f
        f = box("Устройство:")
        f.grid_configure(rowspan=2)
        self.btn(pg, "Обновить", self.load_info).grid(row=1, column=0, sticky="nw")  # under the label: saves width
        self.info = ttk.Label(f, text="Нет данных.", justify="left", wraplength=400)
        self.info.pack(side="left")
        f = box("Экран:")
        self.btn(f, "Скриншот", self.screenshot).pack(side="left", padx=(0, 4))
        self.rec_btn = self.btn(f, "Начать запись", self.record)
        self.rec_btn.pack(side="left", padx=(0, 4))
        self.scr_btn = self.btn(f, "Управление с ПК", self.scrcpy)
        self.scr_btn.pack(side="left")
        self.scr_note = ttk.Label(pg, text="", style="Dim.TLabel", wraplength=470, justify="left")
        if not core.find_tool("scrcpy"):  # task() re-enables btns, so keep it out of that list
            self.btns.remove(self.scr_btn)
            self.scr_btn.state(["disabled"])
            self.scr_note.config(text="«Управление с ПК» недоступно: не найдена программа scrcpy. Положите scrcpy "
                                      "в папку программы или добавьте в PATH, затем перезапустите программу.")
            self.scr_note.grid(row=len(pg.grid_slaves(column=0)), column=0, columnspan=2, sticky="w")
        f = box("Перезагрузка:")
        for text, mode in (("Обычная", ""), ("Recovery", "recovery"), ("Bootloader", "bootloader")):
            self.btn(f, text, lambda m=mode, t=text: self.reboot(m, t)).pack(side="left", padx=(0, 4))
        f = box("Кнопки:")
        for text, code in core.KEYS.items():
            self.btn(f, text, lambda c=code, t=text: self.key(c, t)).pack(side="left", padx=(0, 4))
        f = box("Размер экрана:")
        self.size = ttk.Entry(f, width=10)
        self.size.pack(side="left", padx=(0, 4))
        self.btn(f, "Применить", lambda: self.set_size(self.size.get().strip())).pack(side="left", padx=(0, 4))
        self.btn(f, "Сбросить", lambda: self.set_size("reset")).pack(side="left")

    def build_console(self, pg):
        top = ttk.Frame(pg)
        top.pack(fill="x")
        self.mode = tk.StringVar(value="shell")
        for text, val in (("Shell", "shell"), ("LogCat", "logcat"), ("Fastboot", "fastboot")):
            rb = ttk.Radiobutton(top, text=text, value=val, variable=self.mode, command=self.set_mode)
            rb.pack(side="left", padx=(0, 6))
            if val == "fastboot" and not core.find_tool("fastboot"):
                rb.state(["disabled"])
                self.fb_note = "— Fastboot недоступен: положите fastboot в папку программы или добавьте в PATH."
        self.find_q = ttk.Entry(top, width=12)
        self.find_q.bind("<Return>", lambda e: self.find())
        self.btn(top, "Найти", self.find).pack(side="right")
        self.find_q.pack(side="right", padx=4, fill="x", expand=True)
        bottom = ttk.Frame(pg, padding=(0, 4, 0, 0))
        bottom.pack(side="bottom", fill="x")
        self.cmd = ttk.Entry(bottom)
        self.cmd.bind("<Return>", lambda e: self.run_cmd())
        self.run_btn = self.btn(bottom, "Выполнить", self.run_cmd)
        for b in (self.btn(bottom, "Копировать", self.copy_out), self.btn(bottom, "Очистить", self.clear_out),
                  self.run_btn):
            b.pack(side="right", padx=(4, 0))
        self.cmd.pack(side="left", fill="x", expand=True)
        mid = ttk.Frame(pg, padding=(0, 4, 0, 0))
        mid.pack(fill="both", expand=True)
        q = ttk.Frame(mid)
        q.pack(side="right", fill="y", padx=(6, 0))
        ttk.Label(q, text="Быстрые команды:").pack(anchor="w")
        qb = ttk.Frame(q)
        qb.pack(side="bottom", fill="x")
        self.btn(qb, "+", self.add_quick).pack(side="left", fill="x", expand=True)
        self.btn(qb, "−", self.del_quick).pack(side="left", fill="x", expand=True, padx=(4, 0))
        self.quick = tk.Listbox(q, width=18, height=4, activestyle="none", relief="flat", exportselection=False)
        self.quick.pack(fill="both", expand=True)
        quick = self.cfg.get("quick")
        for c in quick if isinstance(quick, list) and all(isinstance(c, str) for c in quick) else QUICK:
            self.quick.insert("end", c)
        self.quick.bind("<Double-Button-1>", lambda e: self.pick_quick())
        self.quick.bind("<Return>", lambda e: self.pick_quick())
        osb = ttk.Scrollbar(mid, orient="vertical")
        osb.pack(side="right", fill="y")
        self.out = tk.Text(mid, width=1, height=1, wrap="word", relief="flat", borderwidth=1, yscrollcommand=osb.set)
        osb.configure(command=self.out.yview)
        self.out.pack(side="left", fill="both", expand=True)
        self.out.bind("<Key>", self.out_key)
        self.logproc = None
        if hasattr(self, "fb_note"):
            self.write_out(self.fb_note)

    def build_settings(self, pg):
        """Controls edit self.var; «Сохранить» applies and stores them, «Сброс» brings back DEFAULTS."""
        self.var = {k: (tk.BooleanVar if isinstance(v, bool) else tk.IntVar if isinstance(v, int) else tk.StringVar)(
            value=self.cfg.get(k, v)) for k, v in DEFAULTS.items()}
        v = self.var

        def row(pad=3):
            f = ttk.Frame(pg)
            f.pack(fill="x", pady=pad)
            return f
        f = row()
        ttk.Checkbutton(f, text="Проверять обновления при запуске", variable=v["auto_update"]).pack(side="left")
        self.btn(f, "Проверить сейчас", self.manual_update).pack(side="left", padx=8)
        ttk.Checkbutton(row(), text="Тёмная тема", variable=v["dark"]).pack(side="left")
        f = row()
        ttk.Label(f, text="Размер шрифта:").pack(side="left")
        ttk.Spinbox(f, from_=LIMITS["font_size"][0], to=LIMITS["font_size"][1], width=4, textvariable=v["font_size"], state="readonly").pack(side="left", padx=4)
        try:
            self.root.attributes("-alpha")
            ttk.Label(f, text="Прозрачность окна, %:").pack(side="left", padx=(12, 0))
            ttk.Spinbox(f, from_=LIMITS["alpha"][0], to=LIMITS["alpha"][1], increment=10, width=4, textvariable=v["alpha"],
                        state="readonly").pack(side="left", padx=4)
        except tk.TclError:  # platform without window transparency
            pass
        ttk.Checkbutton(row(), text="Тихий режим (меньше подтверждений)", variable=v["quiet"]).pack(side="left")
        ttk.Label(pg, text="Обычные приложения удаляются и отключаются без вопроса. Важные системные приложения, "
                           "перезагрузка и размер экрана всегда требуют подтверждения.",
                  style="Dim.TLabel", wraplength=470, justify="left").pack(anchor="w")
        f = row()
        ttk.Label(f, text="adb:").pack(side="left")
        for text, val in (("из папки программы", "folder"), ("системный (PATH)", "path")):
            ttk.Radiobutton(f, text=text, value=val, variable=v["adb"]).pack(side="left", padx=(6, 0))
        ttk.Checkbutton(row(), text="Останавливать adb при выходе", variable=v["kill_adb"]).pack(side="left")
        f = row()
        ttk.Checkbutton(f, text="Сохранять историю Wi‑Fi", variable=v["keep_history"]).pack(side="left")
        self.btn(f, "Очистить историю", self.clear_history).pack(side="left", padx=8)
        f = row(10)
        self.btn(f, "Сохранить", self.save_settings).pack(side="left")
        self.btn(f, "Сброс", self.reset_settings).pack(side="left", padx=8)

    def save_settings(self):
        for k, var in self.var.items():
            self.cfg[k] = var.get()
        if self.apply_settings():
            core.log(f"adb: {core.ADB or 'не найден'}")
            self.refresh()
        self.save_cfg()
        core.log("Настройки сохранены.")

    def reset_settings(self):
        if messagebox.askyesno("Сброс", "Вернуть все настройки к исходным?\n\n"
                               "История Wi‑Fi и быстрые команды останутся."):
            for k, val in DEFAULTS.items():
                self.var[k].set(val)
            self.save_settings()

    def apply_settings(self):
        """Theme, font size, transparency and adb choice from self.cfg."""
        self.apply_theme()
        size = self.cfg.get("font_size", DEFAULTS["font_size"])
        for name in ("TkDefaultFont", "TkTextFont", "TkFixedFont", "TkHeadingFont", "TkMenuFont"):
            tkfont.nametofont(name).configure(size=size)
        self.style.configure("State.TLabel", font=("TkDefaultFont", size + 1, "bold"))
        self.style.configure("StateOk.TLabel", font=("TkDefaultFont", size + 1, "bold"))
        self.style.configure("Treeview", rowheight=size * 2 + 4)
        try:
            self.root.attributes("-alpha", self.cfg.get("alpha", 100) / 100)
        except tk.TclError:
            pass
        adb = shutil.which("adb") if self.cfg.get("adb") == "path" else core.find_adb()
        if not adb and self.cfg.get("adb") == "path":
            core.log("adb в PATH не найден, используется adb из папки программы.")
            adb = core.find_adb()
        changed, core.ADB = adb != core.ADB, adb
        return changed

    def build_about(self, pg):
        for text in (f"ADB Manager {core.VERSION}", "Управление приложениями Android через adb. Без root.",
                     "Лицензия: MIT. Все функции бесплатны и открыты."):
            ttk.Label(pg, text=text, wraplength=420, justify="left").pack(anchor="w", pady=2)
        link = ttk.Label(pg, text=URL, style="Link.TLabel", cursor="hand2")
        link.pack(anchor="w", pady=2)
        link.bind("<Button-1>", lambda e: webbrowser.open(URL))

    # --- helpers ---
    def btn(self, parent, text, cmd):
        b = ttk.Button(parent, text=text, command=cmd)
        self.btns.append(b)
        return b

    def later(self, fn, *a):
        try:
            self.root.after(0, fn, *a)
        except (RuntimeError, tk.TclError):  # window already closed
            pass

    def task(self, work, done=None, busy=None):
        """Run work() in a thread, then done(result) in the UI thread. busy: text shown meanwhile."""
        self.busy += 1
        for b in self.btns:
            b.state(["disabled"])
        self.root.config(cursor="watch")
        if busy:
            self.status.config(text=f"Выполняется: {busy}…")
            core.log(f"Выполняется: {busy}…")

        def worker():
            try:
                res, ok = work(), True
            except Exception as e:
                res, ok = (str(e) if str(e).startswith("Ошибка") else f"Ошибка: {e}"), False
                core.log(res)

            def finish():
                self.busy -= 1
                if not self.busy:  # another task may still be running
                    for b in self.btns:
                        b.state(["!disabled"])
                    self.root.config(cursor="")
                    self.status.config(text=self.hint)
                if not ok:
                    self.hint = res
                    self.status.config(text=res)
                elif done:
                    done(res)
            self.later(finish)
        threading.Thread(target=worker, daemon=True).start()

    def add_log(self, line):
        self.logbox.configure(state="normal")
        self.logbox.insert("end", line + "\n")
        self.logbox.see("end")
        self.logbox.configure(state="disabled")

    def serial(self):
        i = self.dev.current()
        return self.devs[i][0] if 0 <= i < len(self.devs) and self.devs[i][1] == "device" else None

    def dev_state(self):
        i = self.dev.current()
        return self.devs[i][1] if 0 <= i < len(self.devs) else None

    def need_serial(self):
        s = self.serial()
        if not s:
            messagebox.showinfo("ADB Manager", HINTS.get(self.dev_state(), HINTS[None]))
        return s

    def report(self, title, fails, reload=True):
        """After an action: reload the list (or the devices, if the phone is gone), show failures."""
        if any("not found" in out or "offline" in out for _, out in fails):
            self.refresh()
        elif reload:
            self.load()
        if fails:
            lines = [f"{name}: {core.short(out)}" for name, out in fails[:10]]
            messagebox.showerror(title, f"Не удалось: {len(fails)}.\n\n" + "\n".join(lines))

    def selected(self):
        sel = list(self.tree.selection())
        if not sel:
            messagebox.showinfo("ADB Manager", "Выберите одно или несколько приложений в списке.")
        return sel

    # --- devices and packages ---
    def refresh(self):
        if not core.ADB:
            core.ADB = core.find_adb()
        if not core.ADB:
            self.hint = "adb не найден."
            self.status.config(text=self.hint)
            messagebox.showerror("adb не найден", "Не найден adb.exe (Android SDK Platform-Tools).\n\n"
                                 "Положите adb.exe, AdbWinApi.dll и AdbWinUsbApi.dll в папку программы:\n"
                                 f"{core.base_dir()}\nили добавьте папку platform-tools в PATH.")
            return
        def work():
            try:
                return core.devices()
            except RuntimeError as e:  # adb server itself is broken
                core.log(str(e))
                return e

        def done(r):
            self.show_devices([] if isinstance(r, Exception) else r)
            if isinstance(r, Exception):  # list cleared above; say what to do
                self.hint = f"{r} Перезапустите программу или закройте другие программы, использующие adb."
                self.status.config(text=self.hint)
        self.task(work, done)

    def show_devices(self, devs):
        old = self.serial()
        self.devs = devs
        self.dev["values"] = [f"{m or s} ({s})" if m else s for s, st, m in devs]  # state: label above
        idx = next((i for i, d in enumerate(devs) if d[0] == old), 0)
        if devs:
            self.dev.current(idx)
        else:
            self.dev.set("")
        self.on_device()

    def on_device(self):
        if self.logproc and self.serial() != self.log_for:  # logcat of another (or gone) phone
            self.stop_logcat()
        st = self.dev_state()
        self.state_lbl.config(text="● " + (STATES.get(st, st) if st else "нет устройства").capitalize(),
                              style="StateOk.TLabel" if st == "device" else "State.TLabel")
        self.hint = HINTS.get(st, f"Состояние устройства: {st}.")
        self.status.config(text=self.hint)
        if st == "device":
            self.load()
            if self.page == SECTIONS[1] and self.info_for != self.serial():  # info of the old phone
                self.load_info()
        else:
            self.pkgs = []
            self.fill()
            self.info_for = None
            self.info.config(text="Нет данных.")

    def load(self):
        s = self.serial()
        if s:
            kind = KINDS[self.kind.get()]
            # drop the result if the user switched filter/device meanwhile
            self.task(lambda: core.packages(s, kind), lambda r: self.set_pkgs(r) if (
                self.serial(), KINDS[self.kind.get()]) == (s, kind) else None)

    def set_pkgs(self, pkgs):
        self.pkgs = pkgs
        self.fill()

    def fill(self):
        q = self.q.get().strip().lower()
        sel, top = self.tree.selection(), self.tree.yview()[0]  # keep them across reloads
        self.tree.delete(*self.tree.get_children())
        n = 0
        for p in self.pkgs:
            label = f"{core.app_name(p['name'])} ({p['name']})"
            if q and q not in label.lower():
                continue
            state = "Удалено" if p["removed"] else "Отключено" if p["disabled"] else "Включено"
            kind = "Системное" if p["system"] else "Пользовательское"
            if core.is_critical(p["name"]):
                kind += " (важное)"
            self.tree.insert("", "end", iid=p["name"], values=(label, kind, state),
                             tags=("crit",) if core.is_critical(p["name"]) else ())
            n += 1
        self.count.config(text=f"Приложений: {n}")
        self.tree.selection_set([i for i in sel if self.tree.exists(i)])
        self.tree.yview_moveto(top)

    # --- actions ---
    def do(self, key):
        s = self.need_serial()
        pkgs = s and self.selected()
        if not pkgs:
            return
        _, title, fn = ACTIONS[key]
        crit_any = any(core.is_critical(p) for p in pkgs)
        if key in CONFIRM and (crit_any or not self.cfg.get("quiet")):  # quiet mode still warns on critical
            ask, undo = CONFIRM[key]
            nm = {p: f"{core.app_name(p)} ({p})" for p in pkgs}
            lst = "\n".join(nm[p] for p in pkgs[:15]) + (f"\n… и ещё {len(pkgs) - 15}." if len(pkgs) > 15 else "")
            crit = [p for p in pkgs if core.is_critical(p)]
            if crit:  # straight to the strong warning, default "No"; all names, critical first and marked
                names = [f"{nm[p]}  ← ВАЖНОЕ" for p in crit] + [nm[p] for p in pkgs if p not in crit]
                lst = "\n".join(names[:15]) + (f"\n… и ещё {len(names) - 15}." if len(names) > 15 else "")
                ok = messagebox.askyesno(
                    "ВНИМАНИЕ: важные системные приложения",
                    ask.format(n=len(pkgs)) + f"\n\n{lst}\n\nПриложения с пометкой «ВАЖНОЕ» нужны системе. "
                    "Без них телефон может перестать загружаться (бесконечная "
                    "перезагрузка), и понадобится сброс до заводских настроек.\n\n"
                    "Продолжить на свой риск?", icon="warning", default="no")
            else:
                ok = messagebox.askyesno(title, f"{ask.format(n=len(pkgs))}\n\n{lst}\n\n{undo}")
            if not ok:
                return

        def work():
            fails = []
            for p in pkgs:
                ok, out = fn(s, p)
                core.log(f"{title} {p}: " + ("OK" if ok else f"ОШИБКА: {core.short(out)}"))
                fails += [] if ok else [(p, out)]
            core.log(f"{title}: успешно {len(pkgs) - len(fails)} из {len(pkgs)}.")
            return fails
        self.task(work, lambda fails: self.report(title, fails), busy=title)

    def install(self):
        s = self.need_serial()
        paths = s and filedialog.askopenfilenames(title="Выберите один или несколько APK",
                                                  filetypes=[("APK", "*.apk")])
        if not paths:
            return
        # several files: parts of one split app (install-multiple) or separate apps?
        groups = [paths] if len(paths) > 1 and messagebox.askyesno(
            "Установка APK", f"Выбрано файлов: {len(paths)}.\n\nЭто части одного приложения (split APK)?\n\n"
            "«Да» — установить их вместе как одно приложение.\n«Нет» — установить каждый файл отдельно."
        ) else [[p] for p in paths]

        def work():
            fails = []
            for g in groups:
                name = ", ".join(os.path.basename(p) for p in g)
                ok, out = core.install_apk(s, *g)
                core.log(f"Установка {name}: " + ("OK" if ok else f"ОШИБКА: {core.short(out)}"))
                fails += [] if ok else [(name, out)]
            return fails
        self.task(work, lambda fails: self.report("Установка APK", fails), busy="Установка APK")

    def backup(self):
        s = self.need_serial()
        pkgs = s and self.selected()
        folder = pkgs and filedialog.askdirectory(title="Папка для сохранения APK")
        if not folder:
            return

        def work():
            fails, saved, split = [], 0, []
            for p in pkgs:
                ok, out, files = core.backup(s, p, folder)
                saved += len(files)
                split += [p] if len(files) > 1 else []
                core.log(f"Сохранение {p}: " + (f"OK, файлов: {len(files)}" if ok else f"ОШИБКА: {core.short(out)}"))
                fails += [] if ok else [(p, out)]
            return fails, saved, split

        def done(r):
            fails, saved, split = r
            if saved:
                messagebox.showinfo("Сохранение APK", f"Сохранено файлов: {saved}.\nПапка: {folder}" + (
                    "\n\nЭти приложения состоят из нескольких APK (split):\n" + "\n".join(split) +
                    "\nДля установки нужны все их файлы: выберите их вместе в «Установить APK»." if split else ""))
            self.report("Сохранение APK", fails, reload=False)
        self.task(work, done, busy="Сохранение APK")

    # --- tools ---
    def load_info(self):
        s = self.need_serial()
        if not s:
            return

        def work():
            return core.device_info(s), core.wm_size(s)

        def done(r):
            info, (phys, over) = r
            self.info_for = s
            self.info.config(text="\n".join("   ".join(f"{k}: {v}" for k, v in info[i:i + 2])
                                            for i in range(0, len(info), 2)))
            self.size.delete(0, "end")
            self.size.insert(0, over or phys)
        self.task(work, done, busy="Сведения об устройстве")

    def run_act(self, title, fn, *a, done=None):
        """One adb action: log it, show the error, optional done()."""
        def work():
            ok, out = fn(*a)
            core.log(f"{title}: " + ("OK" if ok else f"ОШИБКА: {core.short(out)}"))
            return ok, out

        def fin(r):
            if not r[0] and ("not found" in r[1] or "offline" in r[1]):
                messagebox.showerror(title, "Телефон не отвечает: он отключён или не в сети. Список устройств обновлён.")
                self.refresh()
            elif not r[0]:
                messagebox.showerror(title, f"Не удалось.\n\n{core.short(r[1])}")
            elif done:
                done()
        self.task(work, fin, busy=title)

    def screenshot(self):
        s = self.need_serial()
        dest = s and filedialog.asksaveasfilename(title="Сохранить скриншот", defaultextension=".png",
                                                  initialfile=time.strftime("screen_%Y%m%d_%H%M%S.png"),
                                                  filetypes=[("PNG", "*.png")])
        if dest:
            self.run_act("Скриншот", core.screenshot, s, dest, done=lambda: core.log(f"Скриншот сохранён: {dest}"))

    def record(self):
        if self.rec:  # stop: ask where to save, then pull
            s, proc = self.rec
            self.rec = None
            self.rec_btn.config(text="Начать запись")
            dest = filedialog.asksaveasfilename(title="Сохранить видео", defaultextension=".mp4",
                                                initialfile=time.strftime("video_%Y%m%d_%H%M%S.mp4"),
                                                filetypes=[("MP4", "*.mp4")])
            # as a task even without dest: its rm must finish before a new recording can start
            self.run_act("Запись экрана", core.record_stop, s, proc, dest or None)
            return
        s = self.need_serial()
        if s:
            self.rec = (s, core.record_start(s))
            self.rec_btn.config(text="Остановить запись")
            core.log("Запись экрана начата (не более 3 минут).")

    def scrcpy(self):
        s = self.need_serial()
        err = s and core.scrcpy(s)
        if err:
            messagebox.showerror("scrcpy", err)
        elif s:
            core.log("Запущен scrcpy.")

    def reboot(self, mode, text):
        s = self.need_serial()
        if s and messagebox.askyesno("Перезагрузка", f"Перезагрузить телефон ({text})?\n\n"
                                     "Несохранённые данные на телефоне могут пропасть. Связь прервётся.",
                                     icon="warning", default="no"):
            self.run_act(f"Перезагрузка {text}", core.reboot, s, mode, done=self.refresh)

    def key(self, code, text):
        s = self.need_serial()
        if s:
            self.run_act(f"Кнопка {text}", core.key, s, code)

    def set_size(self, size):
        s = self.need_serial()
        if not s:
            return
        size = size.lower().replace("х", "x")  # Cyrillic х from the Russian keyboard layout
        if size != "reset" and not core.SIZE_RE.match(size):
            messagebox.showinfo("Размер экрана", "Введите размер в виде ШИРИНАxВЫСОТА, например 1080x1920.")
            return
        what = "вернуть исходный размер экрана" if size == "reset" else f"установить размер экрана {size}"
        if messagebox.askyesno("Размер экрана", f"Вы хотите {what}?\n\nПри неверном размере изображение "
                               "может стать неудобным. Вернуть: кнопка «Сбросить».", icon="warning", default="no"):
            self.run_act("Размер экрана " + ("(сброс)" if size == "reset" else size), core.wm_size, s, size, done=self.load_info)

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
        self.run_btn.config(text="Старт" if self.mode.get() == "logcat" else "Выполнить")
        hint = {"shell": "Команда выполняется в оболочке телефона (adb shell).",
                "logcat": "Журнал телефона. В поле можно указать фильтр, например *:E. «Старт» / «Стоп».",
                "fastboot": "Команды fastboot, телефон должен быть в режиме Bootloader. Пример: devices"}
        self.write_out(f"— {hint[self.mode.get()]}")

    def run_cmd(self):
        mode, cmd = self.mode.get(), self.cmd.get().strip()
        if mode == "logcat":
            return self.stop_logcat() if self.logproc else self.start_logcat(cmd)
        if not cmd:
            return
        if mode == "fastboot":
            # any word: "-s SERIAL flash ..." or "--slot all erase ..." must also ask
            if any(w.lower() in core.DANGER_FB for w in cmd.split()) and not messagebox.askyesno(
                    "Fastboot", f"Команда «{cmd}» меняет разделы или загрузчик телефона.\n\nОшибка может "
                    "сделать телефон незагружаемым. Выполнить?", icon="warning", default="no"):
                return
            work = lambda: core.fastboot(cmd)
        else:
            s = self.need_serial()
            if not s:
                return
            work = lambda: core.shell(s, cmd)
        self.write_out(f"$ {cmd}")
        core.log(f"Консоль ({mode}): {cmd}")

        def done(r):
            ok, out = r
            if "timed out" in out:
                out = ("Команда не завершилась за отведённое время и была прервана. Непрерывные команды "
                       "(top, logcat, ping без -c) здесь не поддерживаются; для журнала используйте режим LogCat.")
            self.write_out(out or ("(пусто)" if ok else "Ошибка"))
            if not ok:
                self.write_out("[команда завершилась с ошибкой]")
        self.task(work, done, busy=f"{cmd} (до {60 if mode == 'shell' else 120} с)")

    def start_logcat(self, args):
        s = self.need_serial()
        if not s:
            return
        try:
            self.logproc = proc = core.logcat(s, args)
        except (OSError, ValueError) as e:
            self.write_out(f"Не удалось запустить logcat: {e}")
            return
        self.log_for = s
        self.run_btn.config(text="Стоп")
        core.log("LogCat запущен." + (f" Фильтр: {args}" if args else ""))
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
                self.run_btn.config(text="Старт" if self.mode.get() == "logcat" else "Выполнить")
                self.write_out("— LogCat остановлен.")
        if not end:
            self.root.after(100, self.poll_logcat, proc, q)

    def stop_logcat(self):
        proc, self.logproc = self.logproc, None
        if proc:
            proc.kill()
            self.run_btn.config(text="Старт")
            self.write_out("— LogCat остановлен.")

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
            self.status.config(text=f"«{q}» не найдено.")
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
            messagebox.showinfo("Быстрые команды", "Введите команду в поле внизу, затем нажмите «+».")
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

    # --- Wi-Fi ---
    def connect(self):
        addr = self.addr.get().strip()
        if not addr:
            messagebox.showinfo("Wi‑Fi", "Введите IP-адрес телефона, например 192.168.1.5 (порт 5555 по умолчанию).\n\n"
                                "На телефоне: «Для разработчиков» → «Отладка по Wi‑Fi» или сначала по USB: adb tcpip 5555.")
            return

        def work():
            ok, out = core.connect(addr)
            core.log(f"Подключение {addr}: " + ("OK" if ok else f"ОШИБКА: {core.short(out)}"))
            return ok, out

        def done(r):
            ok, out = r
            if ok and self.cfg.get("keep_history", True):
                hist = [addr] + [h for h in self.cfg.get("history", []) if h != addr]
                self.cfg["history"] = hist[:10]
                self.addr["values"] = self.cfg["history"]
                self.save_cfg()
            if not ok:
                messagebox.showerror("Wi‑Fi", f"Не удалось подключиться к {addr}.\n\n{core.short(out)}")
            self.refresh()
        self.task(work, done, busy=f"Подключение {addr}")

    def disconnect(self):
        addr = self.addr.get().strip()

        def work():
            ok, out = core.disconnect(addr)
            core.log(f"Отключение {addr or 'всех Wi‑Fi'}: " + ("OK" if ok else f"ОШИБКА: {core.short(out)}"))
            return ok
        self.task(work, lambda ok: self.refresh(), busy="Отключение")

    def clear_history(self):
        self.cfg["history"] = []
        self.addr["values"] = []
        self.save_cfg()
        core.log("История подключений очищена.")

    # --- theme and updates ---
    def apply_theme(self):
        dark = self.cfg["dark"]
        c = THEMES["dark" if dark else "light"]
        st = self.style
        st.configure(".", background=c["bg"], foreground=c["fg"], fieldbackground=c["field"],
                     bordercolor=c["btn"], lightcolor=c["bg"], darkcolor=c["bg"], troughcolor=c["bg"],
                     selectbackground=c["sel"], selectforeground=c["selfg"], insertcolor=c["fg"],
                     arrowcolor=c["fg"])
        st.configure("TButton", background=c["btn"], padding=(6, 4), width=-6)  # clam default: 11-char minimum
        st.map("TButton", background=[("disabled", c["bg"]), ("active", c["sel"])],
               foreground=[("disabled", c["dim"]), ("active", c["selfg"])])
        st.configure("Side.TFrame", background=c["side"])
        st.configure("Side.TLabel", background=c["side"], foreground=c["dim"])
        st.configure("State.TLabel", background=c["side"], foreground=c["crit"], font=("TkDefaultFont", 10, "bold"))
        st.configure("StateOk.TLabel", background=c["side"], foreground=c["ok"], font=("TkDefaultFont", 10, "bold"))
        st.configure("Nav.TButton", background=c["side"], anchor="w", padding=(10, 5), relief="flat")
        st.map("Nav.TButton", background=[("active", c["btn"])], foreground=[("active", c["fg"])])
        st.configure("NavSel.TButton", background=c["sel"], foreground=c["selfg"], anchor="w", padding=(10, 5))
        st.map("NavSel.TButton", background=[("active", c["sel"])], foreground=[("active", c["selfg"])])
        st.configure("Dim.TLabel", foreground=c["dim"])
        st.configure("Link.TLabel", foreground=c["acc"])  # amber text is unreadable on light bg
        st.map("TRadiobutton", background=[("active", c["bg"])], indicatorbackground=[("selected", c["sel"])])
        st.map("TCheckbutton", background=[("active", c["bg"])], indicatorbackground=[("selected", c["sel"])])
        st.map("TCombobox", fieldbackground=[("readonly", c["field"])], foreground=[("readonly", c["fg"])],
               selectbackground=[("readonly", c["field"])], selectforeground=[("readonly", c["fg"])],
               background=[("readonly", c["btn"])])
        st.configure("Treeview", background=c["field"], fieldbackground=c["field"], foreground=c["fg"], rowheight=22)
        st.configure("Treeview.Heading", background=c["btn"], foreground=c["fg"])
        st.map("Treeview", background=[("selected", c["sel"])], foreground=[("selected", c["selfg"])])
        st.map("Treeview.Heading", background=[("active", c["sel"])])
        st.configure("Vertical.TScrollbar", background=c["btn"], troughcolor=c["bg"], bordercolor=c["bg"],
                     lightcolor=c["btn"], darkcolor=c["btn"], arrowcolor=c["fg"])
        st.map("Vertical.TScrollbar", background=[("disabled", c["bg"]), ("active", c["sel"])],
               arrowcolor=[("disabled", c["btn"])])
        self.root.configure(bg=c["bg"])
        for cb in (self.dev, self.kind, self.addr):  # option_add would miss already-created dropdowns
            lb = cb.tk.eval(f"ttk::combobox::PopdownWindow {cb}") + ".f.l"
            cb.tk.call(lb, "configure", "-background", c["field"], "-foreground", c["fg"])
        for w in (self.out, self.quick):
            w.configure(bg=c["field"], fg=c["fg"], highlightbackground=c["btn"], selectbackground=c["sel"],
                        selectforeground=c["selfg"])
        self.out.configure(insertbackground=c["fg"])
        self.out.tag_configure("found", background=c["sel"], foreground=c["selfg"])
        self.logbox.configure(bg=c["field"], fg=c["fg"], insertbackground=c["fg"], highlightbackground=c["btn"])
        self.tree.tag_configure("crit", foreground=c["crit"])

    def save_cfg(self):
        try:
            with open(SETTINGS, "w", encoding="utf-8") as f:
                json.dump(self.cfg, f)
        except OSError as e:
            core.log(f"Не удалось сохранить настройки: {e}")

    def auto_update(self):
        r = core.check_update()
        if isinstance(r, tuple):  # silent unless there is something new
            self.later(self.offer_update, r)

    def manual_update(self):
        msgs = {"latest": f"У вас последняя версия ({core.VERSION}).",
                "offline": "Нет соединения с интернетом. Проверьте подключение и попробуйте снова.",
                "error": "Не удалось получить список версий с GitHub (ошибка сервера или релизов пока нет). "
                         "Попробуйте позже."}
        self.task(core.check_update, lambda r: self.offer_update(r) if isinstance(r, tuple) else (
            messagebox.showinfo if r == "latest" else messagebox.showwarning)("Обновления", msgs[r]),
            busy="Проверка обновлений")

    def offer_update(self, r):
        ver, url = r
        if messagebox.askyesno("Обновление", f"Доступна новая версия {ver} (у вас {core.VERSION}).\n\nОбновить сейчас?"):
            core.log(f"Обновление до {ver}")
            if getattr(sys, "frozen", False) and core.WIN and url.endswith(".exe"):
                self.bar.pack(side="bottom", fill="x", padx=8, before=self.status)
                self.task(lambda: self.delta_update(url), self.restart, busy="Загрузка обновления")
            else:  # from source: the release page in the browser
                self.task(lambda: core.download_update(url), lambda quit_: quit_ and self.root.destroy(),
                          busy="Загрузка обновления")

    def delta_update(self, url):
        """Worker thread: only the changed parts; whole exe the old way if the release has no manifest."""
        try:
            got, size = updater.update(url, sys.executable, os.path.join(core.data_dir(), "update-cache"),
                                       lambda d, t: self.later(self.bar.configure, {"value": d / max(t, 1)}))
        except urllib.error.HTTPError as e:
            if e.code != 404:
                raise
            core.log("Манифест обновления не найден, загружается весь файл.")
            return core.download_update(url) and "exit"
        except (OSError, http.client.HTTPException) as e:  # network gone mid-way; parts already saved stay
            raise RuntimeError("Ошибка: нет соединения с GitHub или загрузка прервалась. Попробуйте ещё раз: "
                               f"загрузка продолжится с места остановки. ({e})") from e
        finally:
            self.later(self.bar.pack_forget)
        core.log(f"Загружено {got / 1e6:.1f} МБ из {size / 1e6:.1f} МБ (сэкономлено {(size - got) / 1e6:.1f} МБ).")
        return "restart"

    def restart(self, how):
        if how == "restart":
            subprocess.Popen([sys.executable], close_fds=True,
                             env=dict(os.environ, PYINSTALLER_RESET_ENVIRONMENT="1"))  # unpack the new exe fresh
        if how:
            self.root.destroy()


if __name__ == "__main__":
    if "--selftest" in sys.argv:  # the updater runs the new exe this way before keeping it
        tk.Tk().destroy()
        sys.exit(0)
    if getattr(sys, "frozen", False):  # previous version kept for rollback: no longer needed
        threading.Thread(target=lambda: [time.sleep(3), updater.cleanup(sys.executable)], daemon=True).start()
    root = tk.Tk()
    App(root)
    root.mainloop()
