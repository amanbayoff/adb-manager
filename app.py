"""ADB Manager: GUI for managing Android apps over adb."""
import json
import os
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import adbcore as core

KINDS = {"Пользовательские": "user", "Системные": "system", "Отключённые": "disabled",
         "Удалённые": "removed", "Все": "all"}
THEMES = {
    "light": dict(bg="#f3f3f3", fg="#1e1e1e", field="#ffffff", btn="#e2e2e2", sel="#3874d8", crit="#c62828"),
    "dark": dict(bg="#1f2023", fg="#e8eaed", field="#2a2b2f", btn="#3a3b40", sel="#3d6bc4", crit="#ff6b6b"),
}
SETTINGS = os.path.join(core.base_dir(), "settings.json")
ACTIONS = {  # key: (button text, log title, function)
    "uninstall": ("Удалить", "Удаление", core.uninstall),
    "restore": ("Восстановить", "Восстановление", core.restore),
    "disable": ("Отключить", "Отключение", core.disable),
    "enable": ("Включить", "Включение", core.enable),
}


class App:
    def __init__(self, root):
        self.root, self.pkgs, self.devs, self.btns, self.busy = root, [], [], [], 0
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
        self.style = ttk.Style(root)
        self.style.theme_use("clam")

        self.menu = tk.Menu(root)
        self.opts = tk.Menu(self.menu, tearoff=0)
        self.opts.add_command(label="", command=self.toggle_theme)
        self.opts.add_command(label="Проверить обновления", command=self.manual_update)
        self.menu.add_cascade(label="Настройки", menu=self.opts)
        root.config(menu=self.menu)

        top = ttk.Frame(root, padding=(8, 8, 8, 4))
        top.pack(fill="x")
        ttk.Label(top, text="Устройство:").pack(side="left")
        self.dev = ttk.Combobox(top, state="readonly", width=42)
        self.dev.pack(side="left", padx=4)
        self.dev.bind("<<ComboboxSelected>>", lambda e: self.on_device())
        self.btn(top, "Обновить", self.refresh).pack(side="left")
        self.status = ttk.Label(top, text="")
        self.status.pack(side="left", padx=10)

        bar = ttk.Frame(root, padding=(8, 0, 8, 4))
        bar.pack(fill="x")
        ttk.Label(bar, text="Показать:").pack(side="left")
        self.kind = ttk.Combobox(bar, state="readonly", values=list(KINDS), width=18)
        self.kind.set("Пользовательские")
        self.kind.pack(side="left", padx=4)
        self.kind.bind("<<ComboboxSelected>>", lambda e: self.load())
        ttk.Label(bar, text="Поиск:").pack(side="left", padx=(12, 0))
        self.q = tk.StringVar()
        self.q.trace_add("write", lambda *a: self.fill())
        ttk.Entry(bar, textvariable=self.q).pack(side="left", fill="x", expand=True, padx=4)

        mid = ttk.Frame(root, padding=(8, 0))
        mid.pack(fill="both", expand=True)
        self.tree = ttk.Treeview(mid, columns=("pkg", "type", "state"), show="headings", selectmode="extended")
        for col, text, w in (("pkg", "Пакет", 480), ("type", "Тип", 150), ("state", "Состояние", 120)):
            self.tree.heading(col, text=text)
            self.tree.column(col, width=w, stretch=col == "pkg")
        sb = ttk.Scrollbar(mid, command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")

        acts = ttk.Frame(root, padding=8)
        acts.pack(fill="x")
        for key, (text, _, _) in ACTIONS.items():
            self.btn(acts, text, lambda k=key: self.do(k)).pack(side="left", padx=(0, 4))
        self.btn(acts, "Установить APK", self.install).pack(side="left", padx=(12, 4))
        self.btn(acts, "Сохранить APK", self.backup).pack(side="left")
        self.count = ttk.Label(acts, text="")
        self.count.pack(side="right")

        lf = ttk.Frame(root, padding=(8, 0, 8, 8))
        lf.pack(fill="x")
        self.logbox = tk.Text(lf, height=8, state="disabled", wrap="word", relief="flat", borderwidth=1)
        lsb = ttk.Scrollbar(lf, command=self.logbox.yview)
        self.logbox.configure(yscrollcommand=lsb.set)
        self.logbox.pack(side="left", fill="x", expand=True)
        lsb.pack(side="right", fill="y")

        self.apply_theme()
        core.on_log = lambda line: self.later(self.add_log, line)
        core.log(f"Запуск ADB Manager {core.VERSION}")
        core.ADB = core.find_adb()
        root.after(100, self.refresh)
        threading.Thread(target=self.auto_update, daemon=True).start()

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

    def task(self, work, done=None):
        """Run work() in a thread, then done(result) in the UI thread."""
        self.busy += 1
        for b in self.btns:
            b.state(["disabled"])
        self.root.config(cursor="watch")

        def worker():
            try:
                res, ok = work(), True
            except Exception as e:
                res, ok = None, False
                core.log(f"Ошибка: {e}")

            def finish():
                self.busy -= 1
                if not self.busy:  # another task may still be running
                    for b in self.btns:
                        b.state(["!disabled"])
                    self.root.config(cursor="")
                if ok and done:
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

    def need_serial(self):
        s = self.serial()
        if not s:
            messagebox.showinfo("ADB Manager", "Нет подключённого устройства. " + self.status.cget("text"))
        return s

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
            self.status.config(text="adb не найден")
            messagebox.showerror("adb не найден", "Не найден adb.exe (Android SDK Platform-Tools).\n\n"
                                 "Положите adb.exe, AdbWinApi.dll и AdbWinUsbApi.dll в папку программы:\n"
                                 f"{core.base_dir()}\nили добавьте папку platform-tools в PATH.")
            return
        self.task(core.devices, self.show_devices)

    def show_devices(self, devs):
        old = self.serial()
        self.devs = devs
        self.dev["values"] = [f"{m or s} ({s}) — {st}" for s, st, m in devs]
        idx = next((i for i, d in enumerate(devs) if d[0] == old), 0)
        if devs:
            self.dev.current(idx)
        else:
            self.dev.set("")
        self.on_device()

    def on_device(self):
        i = self.dev.current()
        st = self.devs[i][1] if 0 <= i < len(self.devs) else None
        hint = {None: "Устройство не найдено. Подключите телефон по USB и включите отладку.",
                "unauthorized": "Разрешите отладку на телефоне (подтвердите запрос на экране) и нажмите «Обновить».",
                "offline": "Устройство offline — переподключите кабель и нажмите «Обновить».",
                "device": "Подключено"}.get(st, f"Состояние: {st}")
        self.status.config(text=hint)
        if st == "device":
            self.load()
        else:
            self.pkgs = []
            self.fill()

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
        self.tree.delete(*self.tree.get_children())
        n = 0
        for p in self.pkgs:
            if q and q not in p["name"].lower():
                continue
            state = "Удалено" if p["removed"] else "Отключено" if p["disabled"] else "Включено"
            kind = "Системное" if p["system"] else "Пользовательское"
            if core.is_critical(p["name"]):
                kind += " (важное)"
            self.tree.insert("", "end", iid=p["name"], values=(p["name"], kind, state),
                             tags=("crit",) if core.is_critical(p["name"]) else ())
            n += 1
        self.count.config(text=f"Приложений: {n}")

    # --- actions ---
    def do(self, key):
        s = self.need_serial()
        pkgs = s and self.selected()
        if not pkgs:
            return
        text, title, fn = ACTIONS[key]
        if key in ("uninstall", "disable"):
            lst = "\n".join(pkgs[:15]) + (f"\n… и ещё {len(pkgs) - 15}" if len(pkgs) > 15 else "")
            if not messagebox.askyesno(title, f"{text} для пользователя ({len(pkgs)} шт.)?\n\n{lst}\n\n"
                                       "Вернуть можно кнопкой «Восстановить» / «Включить»."):
                return
            crit = [p for p in pkgs if core.is_critical(p)]
            if crit and not messagebox.askyesno(
                    "ВНИМАНИЕ: важные системные приложения",
                    "Среди выбранных есть критически важные приложения:\n\n" + "\n".join(crit) +
                    "\n\nЕсли их удалить или отключить, телефон может перестать загружаться "
                    "(бесконечная перезагрузка) и потребуется сброс до заводских настроек.\n\n"
                    "Вы точно уверены, что хотите продолжить?", icon="warning", default="no"):
                return

        def work():
            good = 0
            for p in pkgs:
                ok, out = fn(s, p)
                good += ok
                core.log(f"{title} {p}: {'OK' if ok else 'ОШИБКА'} {out}")
            core.log(f"{title}: успешно {good} из {len(pkgs)}")
        self.task(work, lambda r: self.load())

    def install(self):
        s = self.need_serial()
        paths = s and filedialog.askopenfilenames(title="Выберите APK", filetypes=[("APK", "*.apk")])
        if not paths:
            return

        def work():
            for p in paths:
                ok, out = core.install_apk(s, p)
                core.log(f"Установка {os.path.basename(p)}: {'OK' if ok else 'ОШИБКА'} {out}")
        self.task(work, lambda r: self.load())

    def backup(self):
        s = self.need_serial()
        pkgs = s and self.selected()
        folder = pkgs and filedialog.askdirectory(title="Папка для сохранения APK")
        if not folder:
            return

        def work():
            for p in pkgs:
                ok, out = core.backup(s, p, folder)
                core.log(f"Сохранение {p}: {'OK' if ok else 'ОШИБКА'} {out}")
        self.task(work)

    # --- theme and updates ---
    def apply_theme(self):
        dark = self.cfg.get("theme") == "dark"
        c = THEMES["dark" if dark else "light"]
        st = self.style
        st.configure(".", background=c["bg"], foreground=c["fg"], fieldbackground=c["field"],
                     bordercolor=c["btn"], lightcolor=c["bg"], darkcolor=c["bg"], troughcolor=c["bg"],
                     selectbackground=c["sel"], selectforeground="#ffffff", insertcolor=c["fg"],
                     arrowcolor=c["fg"])
        st.configure("TButton", background=c["btn"], padding=(10, 4))
        st.map("TButton", background=[("disabled", c["bg"]), ("active", c["sel"])],
               foreground=[("disabled", "#888888"), ("active", "#ffffff")])
        st.map("TCombobox", fieldbackground=[("readonly", c["field"])], foreground=[("readonly", c["fg"])],
               selectbackground=[("readonly", c["field"])], selectforeground=[("readonly", c["fg"])],
               background=[("readonly", c["btn"])])
        st.configure("Treeview", background=c["field"], fieldbackground=c["field"], foreground=c["fg"], rowheight=22)
        st.configure("Treeview.Heading", background=c["btn"], foreground=c["fg"])
        st.map("Treeview", background=[("selected", c["sel"])], foreground=[("selected", "#ffffff")])
        st.map("Treeview.Heading", background=[("active", c["sel"])])
        self.root.configure(bg=c["bg"])
        for cb in (self.dev, self.kind):  # option_add would miss already-created dropdowns
            lb = cb.tk.eval(f"ttk::combobox::PopdownWindow {cb}") + ".f.l"
            cb.tk.call(lb, "configure", "-background", c["field"], "-foreground", c["fg"])
        self.logbox.configure(bg=c["field"], fg=c["fg"], insertbackground=c["fg"], highlightbackground=c["btn"])
        self.tree.tag_configure("crit", foreground=c["crit"])
        self.opts.entryconfig(0, label="Светлая тема" if dark else "Тёмная тема")

    def toggle_theme(self):
        self.cfg["theme"] = "light" if self.cfg.get("theme") == "dark" else "dark"
        self.apply_theme()
        try:
            with open(SETTINGS, "w", encoding="utf-8") as f:
                json.dump(self.cfg, f)
        except OSError:
            pass

    def auto_update(self):
        r = core.check_update()
        if r:
            self.later(self.offer_update, r)

    def manual_update(self):
        self.task(core.check_update, lambda r: self.offer_update(r) if r else messagebox.showinfo(
            "Обновления", f"Новых версий нет (у вас {core.VERSION}) или нет соединения с интернетом."))

    def offer_update(self, r):
        ver, url = r
        if messagebox.askyesno("Обновление", f"Доступна новая версия {ver} (у вас {core.VERSION}).\n\nОбновить сейчас?"):
            core.log(f"Обновление до {ver}")
            self.task(lambda: core.download_update(url), lambda quit_: quit_ and self.root.destroy())


if __name__ == "__main__":
    root = tk.Tk()
    App(root)
    root.mainloop()
