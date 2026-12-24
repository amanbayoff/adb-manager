"""Settings page."""
import webbrowser
import tkinter as tk
from tkinter import messagebox, ttk

import adbcore as core
import i18n
import ui
from common import ACCENTS, SUBS, URL, DEFAULTS, CHOICES, LIMITS, human, autostart
from i18n import t


class SettingsPage:
    """Methods of App (see app.py)."""

    def build_settings(self, pg):
        """Controls edit self.var; Save applies and stores them, Reset brings back DEFAULTS."""
        self.var = {k: (tk.BooleanVar if isinstance(v, bool) else tk.IntVar if isinstance(v, int) else tk.StringVar)(
            value=self.cfg.get(k, v)) for k, v in DEFAULTS.items()}
        v = self.var
        f = ttk.Frame(pg, padding=(0, 10, 0, 0))
        f.pack(side="bottom", fill="x")
        self.btn(f, t("save"), self.save_settings, "Accent.TButton").pack(side="left")
        self.btn(f, t("reset.btn"), self.reset_settings).pack(side="left", padx=8)
        nav = ttk.Frame(pg)
        nav.pack(side="left", fill="y", padx=(0, 12))
        bot = tk.Canvas(pg, width=150, height=150, bg=self.c["card"], highlightthickness=0, bd=0)
        ui.draw_robot(bot, 5, 5, 140, self.c["acc"], self.c["card"])

        def robot(e=None):  # only where the window is wide: it must not cover the settings
            if pg.winfo_width() > 820:
                bot.place(relx=1, rely=0.5, x=-20, anchor="e")
                tk.Misc.tkraise(bot)
            else:
                bot.place_forget()
        pg.bind("<Configure>", robot, add="+")
        self.subs, self.subnav = {}, {}
        for key in SUBS:
            self.subnav[key] = ttk.Button(nav, text=t("set." + key), style="Sub.TButton", command=lambda k=key: self.show_sub(k))
            self.subnav[key].pack(fill="x", pady=1)
            self.subs[key] = ttk.Frame(pg)

        def row(key, pad=3):
            f = ttk.Frame(self.subs[key])
            f.pack(fill="x", pady=pad)
            return f
        ttk.Label(row("general"), text=t("lang")).pack(side="left")
        f = row("general")
        for code, name in i18n.LANGS.items():
            ttk.Radiobutton(f, text=name, value=code, variable=v["lang"]).pack(side="left", padx=(0, 10))
        ttk.Label(row("general", 6), text=t("theme")).pack(side="left")
        f = row("general")
        for mode in CHOICES["theme"]:
            ttk.Radiobutton(f, text=t("theme." + mode), value=mode, variable=v["theme"]).pack(side="left", padx=(0, 10))
        ttk.Checkbutton(row("general", 10), text=t("auto_update"), variable=v["auto_update"]).pack(side="left")
        on = autostart()
        self.autov = tk.BooleanVar(value=bool(on))
        cb = ttk.Checkbutton(row("general"), text=t("autostart"), variable=self.autov)
        cb.pack(side="left")
        if on is None:
            cb.state(["disabled"])
            self.para(self.subs["general"], t("autostart.no"), "Dim.TLabel")

        f = row("look")
        ttk.Label(f, text=t("accent")).pack(side="left", padx=(0, 6))
        for color in ACCENTS:  # the design's colour circles
            cv = tk.Canvas(f, width=24, height=24, highlightthickness=0, bg=self.c["card"], cursor="hand2")
            cv.pack(side="left", padx=1)
            cv.bind("<Button-1>", lambda e, x=color: v["accent"].set(x))

            def draw(*a, cv=cv, color=color):
                cv.delete("all")
                if v["accent"].get() == color:
                    cv.create_oval(1, 1, 23, 23, outline=color, width=2)
                cv.create_oval(5, 5, 19, 19, fill=color, outline=color)
            draw()
            v["accent"].trace_add("write", draw)
        f = row("look")
        ttk.Label(f, text=t("font")).pack(side="left")
        ttk.Spinbox(f, from_=LIMITS["font_size"][0], to=LIMITS["font_size"][1], width=4, textvariable=v["font_size"],
                    state="readonly").pack(side="left", padx=4)
        try:
            self.root.attributes("-alpha")
            f = row("look")
            ttk.Label(f, text=t("alpha")).pack(side="left")
            ttk.Spinbox(f, from_=LIMITS["alpha"][0], to=LIMITS["alpha"][1], increment=10, width=4, textvariable=v["alpha"],
                        state="readonly").pack(side="left", padx=4)
        except tk.TclError:  # platform without window transparency
            pass

        ttk.Checkbutton(row("adb"), text=t("quiet"), variable=v["quiet"]).pack(side="left")
        ttk.Checkbutton(row("adb"), text=t("apkcopy.setting"), variable=v["backup_apk"]).pack(side="left")
        self.para(self.subs["adb"], t("quiet.help"), "Dim.TLabel")
        ttk.Label(row("adb", 6), text=t("adb.src")).pack(side="left")
        for val in ("folder", "path"):
            ttk.Radiobutton(row("adb", 1), text=t("adb." + val), value=val, variable=v["adb"]).pack(side="left")
        ttk.Checkbutton(row("adb"), text=t("kill_adb"), variable=v["kill_adb"]).pack(side="left")
        ttk.Checkbutton(row("adb"), text=t("keep_history"), variable=v["keep_history"]).pack(side="left")
        self.btn(row("adb"), t("clear_history"), self.clear_history).pack(side="left")

        cf = self.subs["cache"]
        self.para(cf, t("own.help"), "Dim.TLabel", pady=(0, 6))
        self.own_lbl = self.para(cf, "", pady=2)
        self.btn(cf, t("own.clear"), self.clear_own).pack(anchor="w", pady=(8, 0))

        ab = self.subs["about"]
        ttk.Label(ab, text=f"ADB Manager {core.VERSION}", font=self.fonts["h2"]).pack(anchor="w", pady=2)
        for key in ("about.desc", "about.license"):
            self.para(ab, t(key), pady=2)
        link = ttk.Label(ab, text=URL, style="Link.TLabel", cursor="hand2")
        link.pack(anchor="w", pady=2)
        link.bind("<Button-1>", lambda e: webbrowser.open(URL))
        self.btn(ab, t("check_now"), self.manual_update).pack(anchor="w", pady=(8, 0))
        self.btn(ab, t("diag.file"), self.save_diagnostics).pack(anchor="w", pady=(6, 0))
        self.show_sub(self.sub)

    def show_sub(self, key):
        for k, f in self.subs.items():
            f.pack_forget()
            self.subnav[k].configure(style="SubSel.TButton" if k == key else "Sub.TButton")
        self.sub = key
        self.subs[key].pack(side="left", fill="both", expand=True, anchor="n")
        if key == "cache":
            self.paint_own()

    def save_settings(self):
        look = [self.cfg.get(k) for k in ("lang", "theme", "accent")]
        for k, var in self.var.items():
            self.cfg[k] = var.get()
        if self.apply_settings():
            core.log(t("adb.log", p=core.ADB or t("adb.missing")))
            self.refresh()
        on, want = autostart(), self.autov.get()
        if on is not None and (on != want or not want):  # "off" also drops an entry of a moved exe
            ok = autostart(want) == want
            if on != want or not ok:  # a silent cleanup of a moved exe's entry is not news
                core.log(t(("autostart.on" if want else "autostart.off") if ok else "autostart.fail"))
        self.save_cfg()
        core.log(t("saved"))
        if look != [self.cfg[k] for k in ("lang", "theme", "accent")]:
            self.rebuild()

    def reset_settings(self):
        if messagebox.askyesno(t("reset.btn"), t("reset.ask")):
            for k, val in DEFAULTS.items():
                if k != "lang":  # the user reads this language: keep it
                    self.var[k].set(val)
            self.save_settings()

    # --- this program's cache (Settings) ---
    def paint_own(self):
        items = core.own_cache()
        self.own_lbl.config(text=t("own.dir", p=core.data_dir()) + "\n\n" + "\n".join(
            f"{t('own.' + k)}: {human(n)}" for k, _, n in items) + "\n" + t("own.total", n=human(sum(n for _, _, n in items))))

    def clear_own(self):
        if not messagebox.askyesno(t("own.title"), t("own.ask"), icon="warning", default="no"):
            return
        freed = core.clear_own_cache()
        self.helper_ok.clear()
        self.helper_fail.clear()
        self.helper.clear()
        self.pics.clear()
        self.imgs.clear()
        core.log(t("own.logged", n=human(freed)))
        self.paint_own()
        messagebox.showinfo(t("own.title"), t("own.done", n=human(freed)))

    def clear_history(self):
        self.cfg["history"] = []
        self.addr["values"] = []
        self.save_cfg()
        core.log(t("history.cleared"))
