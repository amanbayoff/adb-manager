"""ADB Manager: GUI for managing Android apps over adb."""
import http.client
import json
import os
import shutil
import re
import subprocess
import sys
import threading
import time
import tkinter as tk
import urllib.error
import webbrowser  # noqa: F401 (tests)
from tkinter import filedialog, messagebox, ttk
from tkinter import font as tkfont

import adbcore as core
import ui
import i18n
import tools
import updater
from i18n import t
from common import (ACCENTS, THEMES, WHITE, ICONS, SECTIONS, SUBS, KINDS, ROOT, URL, DEFAULTS, CHOICES, LIMITS, QUICK, NAV_KEYS, ICON_RETRY, PIC, ICON, OPT_COLS, MAX_LINES, ACTIONS, CONFIRM, RESET_WORD, RUN_KEY, human, autostart, res)  # noqa: F401  ACCENTS/SUBS/QUICK/RUN_KEY/autostart app orqali testlarda ishlatiladi
from ui_console import ConsolePage
from ui_extras import ADS_HOSTS, ExtrasPage
from ui_files import FilesPage
from ui_procs import ProcsPage
from ui_settings import SettingsPage

POLL = 2000  # ms between background "adb devices" checks (auto-detect); 0 = off
ICON_WAIT = 60  # s the "collecting icons" overlay stays at most
SETTINGS = os.path.join(core.data_dir(), "settings.json")


def colorref(hexcolor):
    """"#rrggbb" -> Windows COLORREF (0x00BBGGRR)."""
    r, g, b = (int(hexcolor[i:i + 2], 16) for i in (1, 3, 5))
    return r | g << 8 | b << 16


def dwm_titlebar(win, c, dark):
    """Windows 11 look for the native title bar: bar and text in the app's colors, dark mode, round corners.
    Windows 10 only takes the dark mode; elsewhere and on any error this does nothing."""
    # shortcut: native frame kept (snap layouts, shake, Alt+Tab keep working); a fully custom bar needs overrideredirect hacks
    if not core.WIN:
        return
    try:
        import ctypes
        win.update_idletasks()
        user32 = ctypes.windll.user32
        user32.GetParent.restype, user32.GetParent.argtypes = ctypes.c_void_p, [ctypes.c_void_p]
        hwnd = user32.GetParent(win.winfo_id())
        dwm = ctypes.windll.dwmapi
        dwm.DwmSetWindowAttribute.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_void_p, ctypes.c_uint]
        for attr, val in ((20, int(dark)), (33, 2), (34, colorref(c["border"])), (35, colorref(c["side"])), (36, colorref(c["fg"]))):
            v = ctypes.c_int(val)  # 20 dark mode, 33 round corners, 34 border, 35 caption, 36 caption text
            dwm.DwmSetWindowAttribute(hwnd, attr, ctypes.byref(v), ctypes.sizeof(v))
    except Exception:  # purely cosmetic: a failure here must never stop the program
        pass


blend = ui.blend


class Panel:
    """Stands in for a Toplevel so the existing dialog code opens inside the side panel instead of a new window.
    Only the Toplevel methods that dialog code uses are provided; everything else is delegated to the wrapper frame."""

    def __init__(self, app, wrap, head, body):
        self._app, self._wrap, self._head, self._body, self._on_destroy = app, wrap, head, body, []

    def title(self, text=None):
        if text is None:
            return self._head.cget("text")
        self._head.config(text=text)

    def transient(self, *a):
        pass

    def minsize(self, *a):
        pass

    def geometry(self, size=None):
        if size and "x" in str(size):
            try:
                self._app._panel_width(int(str(size).lower().split("x")[0]))
            except ValueError:
                pass

    def after_idle(self, fn, *a):
        if getattr(fn, "__name__", "") != "dwm_titlebar":  # a panel is not a window: no title bar to paint
            self._app.root.after_idle(fn, *a)

    def bind(self, seq, fn=None, add=None):
        if seq == "<Destroy>":
            self._on_destroy.append(fn)
        elif seq == "<Escape>":
            return self._app.root.bind(seq, fn, add)
        return self._body.bind(seq, fn, add)

    def destroy(self):
        self._app._close_panel(self)

    def winfo_exists(self):
        try:
            return self._wrap.winfo_exists()
        except tk.TclError:
            return 0

    def __str__(self):
        return str(self._body)

    def __getattr__(self, name):  # winfo_* and the like: fall back to the wrapper frame
        return getattr(object.__getattribute__(self, "_wrap"), name)


def system_dark():
    """Windows "app mode" setting; anything else (or no such setting) counts as light."""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as k:
            return winreg.QueryValueEx(k, "AppsUseLightTheme")[0] == 0
    except (ImportError, OSError):
        return False


class App(FilesPage, ConsolePage, ProcsPage, SettingsPage, ExtrasPage):
    def __init__(self, root):
        self.root, self.pkgs, self.devs, self.busy, self.loglines = root, [], [], 0, []
        self.files, self.files_at, self.files_for = [], ROOT, None
        self.procs, self.procs_for, self.proc_extra = [], None, set()
        self.vers, self.sizes = {}, {}  # per phone: {serial: {pkg: version}}, {(serial, pkg): bytes}
        self.polling, self.wait_for, self.wait_job = False, None, None
        self.pics, self.helper = {}, {}  # per phone this session: picture result, helper (labels, icon paths)
        self.helper_fail, self.helper_busy, self.helper_ok = {}, set(), set()  # per phone: last helper start; run in progress; fresh result
        self.imgs, self.helper_warned = {}, False  # PhotoImages by file (Tk drops unreferenced ones)
        self.hint, self.page, self.sub, self.info_for, self.rec, self.logproc = "", "overview", "general", None, None, None
        root.title(f"ADB Manager {core.VERSION}")
        try:
            self.logo = tk.PhotoImage(file=res("icon.png"))  # 64 px: window, taskbar and the sidebar
            root.iconphoto(True, self.logo)
            self.small_logo = self.logo.subsample(2)
        except tk.TclError:  # file missing: Tk's default icon
            self.logo = self.small_logo = None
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
        if isinstance(self.cfg.get("dark"), bool):  # 1.1.0 setting; beats the stale 1.0.x "theme" kept next to it
            self.cfg["theme"] = "dark" if self.cfg.pop("dark") else "light"
        for k, v in DEFAULTS.items():  # a hand-edited value of the wrong type falls back to the default
            if type(self.cfg.get(k)) is not type(v) or k in CHOICES and self.cfg[k] not in CHOICES[k]:
                self.cfg[k] = v
        for k, (lo, hi) in LIMITS.items():  # hand-edited alpha 0 would make the window invisible
            self.cfg[k] = min(max(self.cfg.get(k, DEFAULTS[k]), lo), hi)
        self.style = ttk.Style(root)
        self.style.theme_use("clam")
        self.fonts = {n: tkfont.Font(root=root, name=f"{n}{id(self)}", exists=False) for n in ("h1", "h2", "bold", "icon", "tree")}
        self.mdl2 = "Segoe MDL2 Assets" in tkfont.families(root)
        self.apply_settings()  # theme first: build() reads the colors; also picks adb
        self.build()

        core.on_log = lambda line: self.later(self.add_log, line)
        core.log(t("log.start", v=core.VERSION))
        self.root.after(100, self.refresh)
        if POLL:
            self.root.after(POLL, self.poll)
        root.protocol("WM_DELETE_WINDOW", self.close)
        self.enable_drop()
        if not used and core.WIN and getattr(sys, "frozen", False):  # first start: how to connect a phone
            root.after(1200, self.guide)
        for seq in ("<Control-k>", "<Control-K>", "<Control-Cyrillic_el>", "<Control-Cyrillic_EL>"):  # К on the Russian layout
            root.bind(seq, lambda e: self.search.focus_set())
        if self.cfg.get("auto_update", True):
            threading.Thread(target=self.auto_update, daemon=True).start()
        if getattr(sys, "frozen", False) and core.WIN and core.missing_parts() and self.cfg.get("parts_asked") != core.VERSION:
            root.after(1500, self.offer_setup)  # updated from 1.2.0: only the exe was replaced
        if self.cfg.get("seen_version") != core.VERSION:
            self.cfg["seen_version"] = core.VERSION
            self.save_cfg()
            if updated and core.VERSION in updater.WHATS_NEW:
                root.after(800, lambda: messagebox.showinfo(t("whatsnew.title", v=core.VERSION),
                                                            updater.WHATS_NEW[core.VERSION][i18n.LANG]))

    def icon(self, name):
        return ICONS[name][0 if self.mdl2 else 1]

    def build(self):
        """The whole window from scratch: language, theme and accent changes rebuild it (see rebuild)."""
        c, root = self.c, self.root
        self.btns = []
        self.panel = None  # the one open side panel (Panel), or None
        side = self.side = tk.Frame(root, bg=c["side"])
        side.pack(side="left", fill="y")
        tk.Frame(root, bg=c["border"], width=1).pack(side="left", fill="y")
        tk.Label(side, text=" ADB Manager", font=self.fonts["h2"], bg=c["side"], fg=c["fg"], anchor="w",
                 image=self.small_logo or "", compound="left").pack(fill="x", padx=12, pady=(12, 10))
        self.nav, self.pills = {}, {}
        for key in SECTIONS:
            f = tk.Frame(side, cursor="hand2")
            f.pack(fill="x", padx=8, pady=1)
            ic = tk.Label(f, text=self.icon(key), font=self.fonts["icon"], width=2)
            tx = tk.Label(f, text=t("nav." + key), anchor="w")
            ic.pack(side="left", padx=(6, 4), pady=6)
            tx.pack(side="left", fill="x", expand=True, padx=(0, 12))
            for w in (f, ic, tx):
                w.bind("<Button-1>", lambda e, k=key: self.show(k))
            cvs = ui.corners(f)
            for w in cvs:
                w.configure(cursor="hand2")
                w.bind("<Button-1>", lambda e, k=key: self.show(k))
            self.nav[key] = (f, ic, tx)
            self.pills[key] = cvs
        box = tk.Frame(side, bg=c["card"], highlightthickness=1, highlightbackground=c["border"])
        box.pack(side="bottom", fill="x", padx=8, pady=10)
        tk.Label(box, text=t("adb.status"), bg=c["card"], fg=c["fg"], anchor="w").pack(fill="x", padx=8, pady=(6, 0))
        self.adb_lbl = tk.Label(box, text="", bg=c["card"], anchor="w")
        self.adb_lbl.pack(fill="x", padx=8, pady=(0, 6))  # painted by paint_state() at the end

        right = ttk.Frame(root, style="Bg.TFrame")
        right.pack(side="left", fill="both", expand=True)
        top = ttk.Frame(right, padding=(10, 8), style="Card.TFrame")
        top.pack(fill="x")
        self.dev = ttk.Combobox(top, state="readonly", width=15)
        self.dev.pack(side="left")
        self.dev.bind("<<ComboboxSelected>>", lambda e: self.on_device())
        self.state_lbl = ttk.Label(top, text="", style="Err.TLabel")  # state · USB / Wi‑Fi
        self.state_lbl.pack(side="left", padx=8)
        find = self.btn(top, "↻", self.refresh)  # re-reads adb devices, no restart
        find.configure(width=0)
        find.pack(side="left")
        self.tip(find, t("find.phone"))
        top.bind("<Configure>", lambda e: find.config(text="↻ " + t("find.phone") if e.width > 640 else "↻"))  # small window: icon
        ttk.Button(top, text=self.icon("theme"), style="Icon.TButton", command=self.toggle_theme).pack(side="right")
        self.q = tk.StringVar()
        sf = ttk.Frame(top)  # icon + field shrink together, the theme button keeps its place
        sf.pack(side="right", padx=8, fill="x", expand=True)
        ttk.Label(sf, text=self.icon("search"), font=self.fonts["icon"], style="Dim.TLabel").pack(side="left", padx=(0, 4))
        self.search = ttk.Entry(sf, textvariable=self.q, width=6)
        self.search.pack(side="left", fill="x", expand=True)
        ph = ttk.Label(top, text=t("search"), style="Ph.TLabel", cursor="xterm")  # placeholder over the empty entry
        ph.bind("<Button-1>", lambda e: self.search.focus_set())

        def placeholder(*a):
            if self.q.get() or self.root.focus_get() is self.search:
                ph.place_forget()
            else:
                ph.place(in_=self.search, x=4, rely=0.5, anchor="w", relwidth=1, width=-8)  # clipped, never over ☀
        for ev in ("<FocusIn>", "<FocusOut>"):
            self.search.bind(ev, placeholder, add="+")
        self.q.trace_add("write", placeholder)
        self.q.trace_add("write", lambda *a: self.on_search())
        self.root.after_idle(placeholder)

        self.status = ttk.Label(right, text=self.hint, padding=(12, 2, 12, 6), justify="left", style="BgDim.TLabel")
        self.status.pack(side="bottom", fill="x")
        self.bar = ttk.Progressbar(right, maximum=1)  # shown only while an update downloads
        self.status.bind("<Configure>", lambda e: self.status.configure(wraplength=max(e.width - 24, 100)))
        self.pages = {n: ttk.Frame(right, padding=(12, 12, 12, 0), style="Bg.TFrame") for n in SECTIONS}
        for n in SECTIONS:
            getattr(self, "build_" + n)(self.pages[n] if n == "overview" else self.card(self.pages[n]))
        self.paint_state()
        self.show(self.page)

    def tip(self, w, text):
        """Hint shown while the mouse is over w."""
        box = []

        def show(e):
            box.append(tk.Toplevel(w))
            box[-1].wm_overrideredirect(True)
            box[-1].geometry(f"+{e.x_root + 10}+{e.y_root + 18}")
            tk.Label(box[-1], text=text, bg=self.c["card"], fg=self.c["fg"], relief="solid", borderwidth=1,
                     padx=6, pady=2).pack()

        def hide(e):
            while box:
                box.pop().destroy()
        w.bind("<Enter>", show, add="+")
        w.bind("<Leave>", hide, add="+")

    @staticmethod
    def para(parent, text, style="TLabel", **pack):
        """Label that wraps to the width it gets: fixed wraplength clips long (Uzbek) text in small windows."""
        lbl = ttk.Label(parent, text=text, style=style, justify="left", wraplength=200)
        lbl.pack(fill="x", **pack)
        lbl.bind("<Configure>", lambda e: lbl.configure(wraplength=max(e.width - 20, 100)))
        return lbl

    def card(self, parent, **pack):
        f = ui.Card(parent, padding=12)
        f.pack(**pack or dict(fill="both", expand=True))
        return f

    def rebuild(self):
        """Language, theme or accent changed: new widgets, same state."""
        self.stop_logcat()
        self.stop_monitor()
        i = self.dev.current()
        keep = (self.q.get(), self.kindv.get(), self.out.get("1.0", "end-1c"), self.addr.get(), self.page,
                self.devs[i][0] if 0 <= i < len(self.devs) else None, self.mode.get(), self.tools_nb.index("current"))
        self.hint = self.device_hint() if core.ADB else t("adb.missing")  # old text is in the old language
        self.info_for = self.files_for = None  # the new info label and file table are empty: load them again
        for w in self.root.winfo_children():
            if not isinstance(w, tk.Toplevel):
                w.destroy()
        self.build()
        q, kind, out, addr, page, cur, mode, tab = keep
        self.tools_nb.select(tab)  # theme toggle on the Terminal or Info tab stays there
        self.mode.set(mode)
        self.run_btn.config(text=t("start" if mode == "logcat" else "run"))
        self.kindv.set(kind)
        self.out.insert("end", out)
        self.addr.set(addr)
        self.show_devices(self.devs, load=False, old=cur)
        self.q.set(q)
        self.show(page)
        self.fill_procs()
        if self.busy:
            for b in self.btns:
                b.state(["disabled"])

    def close(self):
        self.mon_on = False
        self.stop_logcat()
        if self.rec:  # the adb client only; the phone stops screenrecord itself within 3 minutes
            self.rec[1].kill()
        self.root.destroy()  # window first: a hanging kill-server must not freeze it
        if self.cfg.get("kill_adb") and core.ADB:
            core.run(["kill-server"], timeout=10)  # shortcut: process lingers (no window) up to 10 s if adb hangs

    def show(self, name):
        if self.page == "settings" and name != self.page:  # leaving settings: unsaved edits are dropped
            for k, var in self.var.items():
                var.set(self.cfg.get(k, DEFAULTS[k]))
        for p in self.pages.values():
            p.pack_forget()
        self.page = name
        self.pages[name].pack(fill="both", expand=True)
        c = self.c
        for k, (f, ic, tx) in self.nav.items():
            fill = c["acc"] if k == name else c["side"]
            ui.paint(self.pills[k], c["side"], fill, fill)
            for w in (f, ic, tx):
                w.configure(bg=fill)
            for w in (ic, tx):
                w.configure(fg=WHITE if k == name else c["fg"])
        if name in ("tools", "overview") and self.serial() and self.info_for != self.serial():
            self.load_info()
        if name == "files" and self.serial() and self.files_for != self.serial():
            self.load_files()

    def on_search(self):
        """Top search box filters the files of the Files page, else the apps list."""
        if self.page == "files":
            return self.fill_files()
        if self.page == "apps" and self.apps_mode == "procs":
            return self.fill_procs()
        if self.page != "apps" and self.q.get():
            self.show("apps")
        if self.apps_mode == "procs":
            return self.fill_procs()
        self.fill()

    # --- sections ---
    def scrolled(self, parent):
        """Frame in a vertically scrolling canvas: the overview is taller than a 480 px window."""
        cv = tk.Canvas(parent, bg=self.c["bg"], highlightthickness=0, width=1, height=1)
        sb = ttk.Scrollbar(parent, orient="vertical", command=cv.yview)
        inner = ttk.Frame(cv, style="Bg.TFrame")
        win = cv.create_window(0, 0, window=inner, anchor="nw")
        cv.configure(yscrollcommand=sb.set)
        cv.pack(fill="both", expand=True)

        def fit(e=None):
            self.layout_overview(cv.winfo_width() < max(620, 4 * (self.cache_btn.winfo_reqwidth() + 26) + 24))  # 4 cards across only if the cache button fits one
            inner.update_idletasks()  # reqheight of the new layout, not of the old one
            need = inner.winfo_reqheight() > cv.winfo_height()
            h = max(inner.winfo_reqheight(), cv.winfo_height())  # fits: fill the view, the last table grows
            # scrollbar laid over the canvas edge, only when needed: packing it would resize the canvas (loop)
            sb.place(in_=cv, relx=1, relheight=1, anchor="ne") if need else sb.place_forget()
            w = cv.winfo_width() - (sb.winfo_reqwidth() + 2 if need else 0)
            cv.itemconfigure(win, width=w, height=h)
            cv.configure(scrollregion=(0, 0, w, h))
        cv.bind("<Configure>", fit)

        def wheel(e):
            cv.yview_scroll(-1 if e.num == 4 or e.delta > 0 else 1, "units")
        for w in (cv, inner):  # wheel over the page; the recent table scrolls itself
            w.bind("<Enter>", lambda e: [cv.bind_all(s, wheel) for s in ("<MouseWheel>", "<Button-4>", "<Button-5>")])
            w.bind("<Leave>", lambda e: [cv.unbind_all(s) for s in ("<MouseWheel>", "<Button-4>", "<Button-5>")])
        return inner

    def layout_overview(self, narrow):
        """Wide: 4 cards in a row, info and quick actions side by side. Narrow: 2x2 cards, quick actions below."""
        if getattr(self, "ov_narrow", None) == narrow:
            return
        self.ov_narrow = narrow
        for i, c in enumerate(self.ov_cards):
            c.grid(row=i // 2 if narrow else 0, column=i % 2 if narrow else i, sticky="nsew",
                   padx=(0, 8) if (i % 2 == 0 if narrow else i < 3) else 0, pady=(0, 8) if narrow and i < 2 else 0)
        for i in range(4):
            self.ov_row.columnconfigure(i, weight=1 if i < 2 or not narrow else 0, uniform="ov" if i < 2 or not narrow else "")
        info, quick = self.ov_mid.grid_slaves(column=0)[-1], self.ov_quick
        info.grid_configure(padx=0 if narrow else (0, 8))
        quick.grid(row=1 if narrow else 0, column=0 if narrow else 1, sticky="nsew", pady=(8, 0) if narrow else 0)
        self.ov_mid.columnconfigure(1, weight=0 if narrow else 1, uniform="" if narrow else "mid")

    def build_overview(self, pg):
        self.ov_narrow = None
        pg = self.scrolled(pg)
        ttk.Label(pg, text=t("ov.title"), font=self.fonts["h1"], style="Bg.TLabel").pack(anchor="w")
        ttk.Label(pg, text=t("ov.sub"), style="BgDim.TLabel").pack(anchor="w")
        self.ov = {}
        row = self.ov_row = ttk.Frame(pg, style="Bg.TFrame")
        row.pack(fill="x", pady=(10, 0))
        self.ov_cards = []
        for key in ("device", "android", "battery", "storage"):  # the 4 stat cards
            c = ui.Card(row, padding=(10, 8))
            self.ov_cards.append(c)
            ttk.Label(c, text=t("ov." + key), style="Dim.TLabel").pack(anchor="w")
            self.ov[key] = ttk.Label(c, text="—", font=self.fonts["h2"])
            self.ov[key].pack(anchor="w")
            self.ov[key + ".sub"] = ttk.Label(c, text="", style="Dim.TLabel")
            self.ov[key + ".sub"].pack(anchor="w")
            if key in ("battery", "storage"):
                self.ov[key + ".bar"] = ttk.Progressbar(c, maximum=1, length=40)
                self.ov[key + ".bar"].pack(fill="x", pady=(2, 0))
            if key == "battery":
                self.btn(c, t("bat.more"), self.battery_info).pack(fill="x", pady=(6, 0))
            if key == "storage":
                self.cache_btn = self.btn(c, t("allcache.btn"), self.clear_cache)
                self.cache_btn.pack(fill="x", pady=(6, 0))
        mid = self.ov_mid = ttk.Frame(pg, style="Bg.TFrame")
        mid.pack(fill="x", pady=(8, 0))
        mid.columnconfigure(0, weight=1, uniform="mid")
        info = ui.Card(mid, padding=(12, 8))
        info.grid(row=0, column=0, sticky="nsew")
        ttk.Label(info, text=t("ov.info"), font=self.fonts["bold"]).grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 4))
        for r, key in enumerate(("model", "serial", "android", "rom", "conn"), 1):
            ttk.Label(info, text=t("prop." + key) + ":", style="Dim.TLabel").grid(row=r, column=0, sticky="w", padx=(0, 10))
            self.ov["i." + key] = ttk.Label(info, text="—", wraplength=200)  # long ROM names wrap
            self.ov["i." + key].grid(row=r, column=1, sticky="w")
        info.columnconfigure(1, weight=1)
        self.ov["pic"] = ttk.Label(info, style="Dim.TLabel", wraplength=90, justify="center", anchor="center")
        self.ov["pic"].grid(row=0, column=2, rowspan=6, sticky="ne", padx=(8, 0))
        self.ov["pic"].bind("<Button-1>", self.refresh_screen)
        quick = self.ov_quick = ui.Card(mid, padding=(12, 8))
        ttk.Label(quick, text=t("ov.quick"), font=self.fonts["bold"]).grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 4))
        for i, (key, cmd, glyph) in enumerate((("reboot.title", self.reboot_menu, "↻"),
                                               ("apk.install", self.install, "⤓"), ("screenshot", self.screenshot, "◉"),
                                               ("tab.terminal", self.open_terminal, "›_"))):
            b = self.btn(quick, f"{glyph}  {t(key)}", cmd, "Accent.TButton" if i == 0 else "TButton")
            b.grid(row=1 + i // 2, column=i % 2, sticky="ew", padx=(0, 4) if i % 2 == 0 else 0, pady=2)
            if i == 0:
                self.reboot_btn = b  # the mode menu opens right under it
            quick.columnconfigure(i % 2, weight=1, uniform="q")
        rec = ui.Card(pg, padding=(12, 8))
        rec.pack(fill="both", expand=True, pady=(8, 0))
        head = ttk.Frame(rec)
        head.pack(fill="x")
        ttk.Label(head, text=t("ov.recent"), font=self.fonts["bold"]).pack(side="left")
        more = ttk.Label(head, text=t("ov.all"), style="Link.TLabel", cursor="hand2")
        more.pack(side="right")
        more.bind("<Button-1>", lambda e: self.show("journal"))
        self.recent = ttk.Treeview(rec, columns=("time", "action", "status"), show="headings", height=3, selectmode="none")
        for col, w in (("time", 80), ("action", 300), ("status", 90)):
            self.recent.heading(col, text=t("col." + col), anchor="w")
            self.recent.column(col, width=w, minwidth=60, stretch=col == "action")
        self.recent.tag_configure("ok", foreground=self.c["ok"])
        self.recent.tag_configure("err", foreground=self.c["err"])
        self.recent.pack(fill="both", expand=True, pady=(4, 0))
        self.recent_empty = ttk.Label(self.recent, text=t("ov.recent.empty"), style="Dim.TLabel")  # empty state, over the rows
        self.recent_empty.place(relx=0.5, rely=0.55, anchor="center")
        for line in self.loglines:
            self.add_recent(line)

    def add_recent(self, line):
        """Action result lines of the log ("<title>: OK" / "<title>: ERROR: ...") go to the overview table."""
        msg, i = line[21:], -1
        ok = re.search(r": OK(,|$)", msg)
        if not ok:
            i = min((j for j in (msg.find(": " + f.split("{")[0]) for f in i18n.T["fail"]) if j > 0), default=-1)
            if i < 0:
                return
        self.recent_empty.place_forget()
        self.recent.insert("", 0, values=(line[11:19], msg[:ok.start() if ok else i], t("st.ok" if ok else "st.err")),
                           tags=("ok" if ok else "err",))
        extra = self.recent.get_children()[50:]
        if extra:
            self.recent.delete(*extra)

    def show_overview(self, r):
        """r: (info, battery, storage) of the current phone, or None."""
        info, bat, store = r or ([], None, None)
        v = dict(zip((k for k, _ in core.PROPS), (x for _, x in info)))
        self.ov["device.sub"].config(text=v.get("model", ""))
        self.ov["android"].config(text=v.get("android", "—"))
        self.ov["android.sub"].config(text=f"SDK {v['sdk']}" if "sdk" in v else "")
        self.ov["battery"].config(text="—" if bat is None else f"{bat}%")
        self.ov["battery.bar"].config(value=(bat or 0) / 100)
        used, total = store or (0, 0)
        self.ov["storage"].config(text=t("gb", n=total / 1e9) if total else "—")
        self.ov["storage.sub"].config(text=t("storage.of", used=t("gb", n=used / 1e9), total=t("gb", n=total / 1e9))
                                      if total else "")
        self.ov["storage.bar"].config(value=used / total if total else 0)
        s = self.serial()
        for key in ("model", "serial", "android", "rom"):
            self.ov["i." + key].config(text=v.get(key, "—"))
        self.ov["i.conn"].config(text=core.conn_type(s) if s else "—")
        self.show_picture(s)

    def load_picture(self, s):
        """Device picture from Wikipedia, asked once per phone this session, in the background."""
        if s in self.pics:
            return self.show_picture(s)
        self.pics[s] = ("wait", None)

        def work():
            try:
                r = core.device_image(s)
            except Exception as e:  # getprop failed (phone gone), a cut-off download, a disk error
                core.log(t("error.x", e=e))
                r = ("error", None)
            if r[0] != "ok":  # no picture of the model: show what is on its screen now
                r = self.grab_screen(s) or r
            self.later(self.got_picture, s, r)
        threading.Thread(target=work, daemon=True).start()

    @staticmethod
    def grab_screen(s):
        """("live", png of the phone's screen) or None."""
        dest = os.path.join(core.cache_dir("images"), "screen-" + re.sub(r"[^\w.-]", "_", s) + ".png")
        try:
            ok, _ = core.screen_png(s, dest)
        except OSError:
            return None
        return ("live", dest) if ok and os.path.isfile(dest) else None

    def refresh_screen(self, e=None):
        s = self.serial()
        if not s or self.pics.get(s, ("",))[0] != "live":
            return

        def work():
            r = self.grab_screen(s)
            if r:
                self.later(self.new_screen, s, r)
        threading.Thread(target=work, daemon=True).start()

    def new_screen(self, s, r):
        self.imgs = {k: v for k, v in self.imgs.items() if k[0] not in (r[1], "frame")}  # same file name, new picture
        self.got_picture(s, r)

    def framed(self, path):
        """The screen picture inside a plain phone outline."""
        key = ("frame", path, self.c["dim"])
        if key not in self.imgs:
            shot = self.image(path, PIC + 30)
            if not shot:
                return None
            w, h = shot.width(), shot.height()
            img = tk.PhotoImage(width=w + 8, height=h + 8)
            img.put(self.c["dim"], to=(0, 0, w + 8, h + 8))
            img.tk.call(img, "copy", shot, "-to", 4, 4)
            self.imgs[key] = img
        return self.imgs[key]

    def got_picture(self, s, r):
        self.pics[s] = r
        if s == self.serial():  # not the picture of a phone switched away from
            self.show_picture(s)

    def show_picture(self, s):
        what, path = self.pics.get(s, ("wait", None)) if s else ("wait", None)
        img = self.image(path, PIC) if what == "ok" else self.framed(path) if what == "live" else None
        text = t("img.live") if what == "live" and img else "" if img or what == "wait" else t(
            "img." + ("none" if what in ("ok", "live") else what))
        if not img and what in ("none", "ok", "live"):  # nothing found: a plain phone shape and the model name
            img, text = self.silhouette(), text + "\n" + self.ov["device.sub"].cget("text")
        self.ov["pic"].config(image=img or "", text=text, compound="top")

    def silhouette(self):
        """A plain phone shape in the theme colors (no picture file needed)."""
        k = ("sil", self.c["dim"], self.c["card"])
        if k not in self.imgs:
            img = self.imgs[k] = tk.PhotoImage(width=48, height=84)
            img.put(self.c["dim"], to=(0, 0, 48, 84))
            img.put(self.c["card"], to=(3, 3, 45, 81))
            img.put(self.c["dim"], to=(18, 7, 30, 9))
        return self.imgs[k]

    def image(self, path, size):
        """PhotoImage of a PNG/GIF file shrunk to at most size px, kept in self.imgs; None if it can't be read."""
        if (path, size) not in self.imgs:
            try:
                img = tk.PhotoImage(file=path)
                k = -(-max(img.width(), img.height()) // size)  # whole steps: Tk only shrinks by integers
                self.imgs[(path, size)] = img.subsample(k) if k > 1 else img
            except tk.TclError:  # deleted by "clear cache", or not an image: not kept, the helper may pull it again
                return None
        return self.imgs[(path, size)]

    def open_terminal(self):
        self.show("tools")
        self.tools_nb.select(3)
        self.cmd.focus_set()

    def open_logcat(self):
        """Journal → LogCat: the terminal in LogCat mode (one live log view, not two)."""
        self.open_terminal()
        if self.mode.get() != "logcat":
            self.mode.set("logcat")
            self.set_mode()
            self.cmd.delete(0, "end")  # a shell command left there is not a LogCat filter


    def build_devices(self, pg):
        wifi = ttk.Frame(pg)
        wifi.pack(side="bottom", fill="x", pady=(10, 0))
        self.wifi_switch_btn = self.btn(wifi, t("wifi.switch"), self.go_wireless, "Accent.TButton")
        self.wifi_switch_btn.pack(anchor="w", pady=(0, 2))
        ttk.Label(wifi, text=t("wifi.switch_tip"), style="Dim.TLabel", wraplength=440, justify="left").pack(
            anchor="w", pady=(0, 8))
        ttk.Label(wifi, text=t("wifi.label")).pack(anchor="w", pady=(0, 4))
        row = ttk.Frame(wifi)
        row.pack(fill="x")
        self.addr = ttk.Combobox(row, values=self.cfg.get("history", []), width=10)
        self.addr.bind("<Return>", lambda e: self.connect())
        self.btn(row, t("disconnect"), self.disconnect).pack(side="right")
        self.btn(row, t("connect"), self.connect, "Accent.TButton").pack(side="right", padx=(8, 4))
        self.addr.pack(side="left", fill="x", expand=True)
        extra = ttk.Frame(pg)  # own row: one row with 4 buttons does not fit 700 px
        extra.pack(side="bottom", fill="x", pady=(10, 0))
        self.btn(extra, t("pair"), self.pair).pack(side="left", padx=(0, 4))
        self.btn(extra, t("restart_adb"), self.restart_adb).pack(side="left")
        self.btn(extra, t("qr.btn"), self.qr_window).pack(side="left", padx=4)
        help_ = ttk.Label(pg, text=t("guide.btn"), style="Link.TLabel", cursor="hand2")
        help_.pack(side="bottom", anchor="w", pady=(6, 0))
        help_.bind("<Button-1>", lambda e: self.guide())
        self.dtree = ttk.Treeview(pg, columns=("name", "serial", "state"), show="headings", selectmode="browse", height=4)
        for col, key, w in (("name", "col.device", 140), ("serial", "col.serial", 150), ("state", "col.state", 100)):
            self.dtree.heading(col, text=t(key))
            self.dtree.column(col, width=w, minwidth=60, stretch=col != "state")
        self.dtree.pack(fill="both", expand=True)
        self.dtree.bind("<<TreeviewSelect>>", lambda e: self.pick_device())

    def build_apps(self, pg):
        mode = getattr(self, "apps_mode", "apps")  # kept over a rebuild (theme, language)
        bar = ttk.Frame(pg)
        bar.pack(fill="x")
        self.kindv = tk.StringVar(value=KINDS[0])
        self.tabs = {}
        for k in KINDS:
            self.tabs[k] = ttk.Button(bar, text=t("kind." + k), style="Sub.TButton", width=0,
                                      command=lambda k=k: (self.kindv.set(k), self.show_apps(), self.load()))
        self.procs_btn = ttk.Button(bar, text=t("tab.procs"), style="Sub.TButton", width=0, command=self.show_procs)
        bar.bind("<Configure>", lambda e: self.flow(bar, [*self.tabs.values(), self.procs_btn], e.width))
        self.kindv.trace_add("write", lambda *a: self.paint_tabs())
        body = self.apps_body = ttk.Frame(pg)
        body.pack(fill="both", expand=True)
        self.procs_body = ttk.Frame(pg)  # "Processes" replaces the app list under the same top bar
        self.build_procs(self.procs_body)
        self.apps_mode = "apps"

        bar2 = ttk.Frame(body, padding=(0, 6, 0, 0))
        bar2.pack(fill="x")
        self.btn(bar2, t("apk.install"), self.install, "Accent.TButton").pack(side="right")
        self.allv = tk.BooleanVar()
        self.count = ttk.Checkbutton(bar2, text=t("apps.all", n=0), variable=self.allv, command=self.select_all)
        self.count.pack(side="left")

        self.legend(body, ("err", "leg.crit"), ("warn", "leg.sys"), ("fg", "leg.user"), ("dim", "leg.off"))
        top = ttk.Frame(body)  # one "Actions" menu (per‑app) and one "More" menu (tools): less clutter, always in sight
        top.pack(fill="x", before=bar2, pady=(6, 0))
        self.act_btn = self.btn(top, t("apps.actions") + " ▾", self.show_act_menu, "Accent.TButton")
        self.more_btn = self.btn(top, t("apps.more") + " ▾", self.show_more_menu)
        top.bind("<Configure>", lambda e: self.flow(top, [self.act_btn, self.more_btn], e.width, 4))

        mid = ttk.Frame(body, padding=(0, 4, 0, 0))
        mid.pack(fill="both", expand=True)
        f = self.fonts["tree"]  # fixed columns fit their longest text in this language and font; name/pkg grow
        wide = lambda *texts: max(f.measure(x) for x in texts) + 16
        cols = (("chk", "", 26), ("name", "col.name", 80), ("pkg", "col.pkg", 80), ("ver", "col.ver", wide("00.0.0.0")),
                ("size", "col.size", wide(t("mb", n=999.9)) + 8),
                ("state", "col.state", wide(*(t("st." + k) for k in ("enabled", "disabled", "removed")))), ("act", "", 26))
        self.tree = ttk.Treeview(mid, columns=[c for c, _, _ in cols], show="tree headings", selectmode="extended",
                                 style="Apps.Treeview")
        self.tree.column("#0", width=ICON + 12, minwidth=ICON + 12, stretch=False, anchor="center")  # app icon
        for col, key, w in cols:
            self.tree.heading(col, text=t(key) if key else "", anchor="e" if col == "size" else "w")
            self.tree.column(col, width=w, minwidth=24 if not key else 70 if col in ("name", "pkg") else 40, stretch=col in ("name", "pkg"),
                             anchor="center" if col in ("chk", "act") else "e" if col == "size" else "w")
        sb = ttk.Scrollbar(mid, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")  # first: the table's wish for width must never push the scrollbar out
        self.tree.pack(side="left", fill="both", expand=True)
        self.tree.tag_configure("crit", foreground=self.c["err"])
        self.tree.tag_configure("sysapp", foreground=self.c["warn"])
        self.tree.tag_configure("off", foreground=self.c["dim"])
        self.tree.tag_configure("gone", foreground=self.c["dim"])
        self.tree.tag_configure("odd", background=blend(self.c["card"], self.c["fg"], 0.05))
        self.tree.bind("<Configure>", lambda e: self.fit_cols())
        self.tree.bind("<<TreeviewSelect>>", lambda e: self.on_select())
        self.tree.bind("<Button-1>", self.on_tree_click, add="+")
        self.tree.bind("<Button-3>", self.app_menu)
        c = self.c
        self.menu = tk.Menu(self.root, tearoff=0, bg=c["card"], fg=c["fg"], activebackground=c["acc"],
                            activeforeground=WHITE, relief="flat", borderwidth=1)
        self.act_i = {}  # menu-entry index by key: configure by index, never by label (labels change with language)

        def item(key, label, cmd):
            self.menu.add_command(label=label, command=cmd)
            self.act_i[key] = self.menu.index("end")
        for key in ACTIONS:
            item(key, t("act." + key), lambda k=key: self.do(k))
        self.menu.add_separator()
        item("acache", t("acache.btn"), self.clear_app_cache)
        item("apk", t("apk.save"), self.backup)
        item("perm", t("perm.btn"), self.app_permissions)
        self.menu.add_separator()
        item("bgon", t("bg.on"), lambda: self.restrict_background(True))
        item("bgoff", t("bg.off"), lambda: self.restrict_background(False))
        self.more_menu = tk.Menu(self.root, tearoff=0, bg=c["card"], fg=c["fg"], activebackground=c["acc"],
                                 activeforeground=WHITE, relief="flat", borderwidth=1)
        for label, cmd in ((t("reload"), self.reload_apps), (t("wiz.btn"), self.wizard), (t("ssusp.btn"), self.suspects),
                           (t("unused.btn"), self.unused_window),
                           (t("perm.btn"), self.permissions_window), (t("apk.folder.btn"), self.install_folder),
                           (t("preset.save"), self.save_preset), (t("preset.load"), self.load_preset)):
            self.more_menu.add_command(label=label, command=cmd)
        self.paint_tabs()
        self.wait_ui(pg)
        if mode == "procs":
            self.show_procs()

    def fit_cols(self):
        """A narrow window drops Version and State first, then Size, so Name and Package keep room and the scrollbar stays in view."""
        base = ["chk", "name", "pkg", "ver", "size", "state", "act"]
        w = self.tree.winfo_width() - self.tree.column("#0", "width")
        for hide in ((), OPT_COLS, (*OPT_COLS, "size")):
            if w >= 2 * 70 + sum(self.tree.column(c, "width") for c in base if c not in hide and c not in ("name", "pkg")) + 16:
                break
        show = [c for c in base if c not in hide]
        if list(self.tree["displaycolumns"]) != show and w > 1:  # w is 1 before the first layout
            self.tree.configure(displaycolumns=show)

    def legend(self, parent, *items):
        """Short colour key under a list: coloured dot + a few words per colour (wraps in a narrow window)."""
        lg = ttk.Frame(parent, height=20)
        lg.pack(side="bottom", fill="x", pady=(3, 0))
        cells = []
        for color, key in items:
            f = ttk.Frame(lg)
            ttk.Label(f, text="●", foreground=self.c[color]).pack(side="left")
            ttk.Label(f, text=t(key), style="Dim.TLabel").pack(side="left", padx=(3, 12))
            cells.append(f)
        lg.bind("<Configure>", lambda e: self.flow(lg, cells, e.width))
        return lg

    def show_apps(self):
        self.apps_mode = "apps"
        self.procs_body.pack_forget()
        self.apps_body.pack(fill="both", expand=True)
        self.paint_tabs()

    def show_procs(self):
        self.apps_mode = "procs"
        self.apps_body.pack_forget()
        self.procs_body.pack(fill="both", expand=True)
        self.paint_tabs()
        if self.serial() and self.procs_for != self.serial():
            self.load_procs()

    @staticmethod
    def flow(parent, ws, width, gap=0):
        """Lay widgets out left to right, wrapping to a new row when the next one does not fit."""
        x = y = 0
        h = max(w.winfo_reqheight() for w in ws)
        for w in ws:
            if x and x + w.winfo_reqwidth() > width:
                x, y = 0, y + h + gap
            w.place(x=x, y=y)
            x += w.winfo_reqwidth() + gap
        parent.configure(height=y + h)

    def paint_tabs(self):
        procs = self.apps_mode == "procs"
        for k, b in self.tabs.items():
            b.configure(style="SubSel.TButton" if k == self.kindv.get() and not procs else "Sub.TButton")
        self.procs_btn.configure(style="SubSel.TButton" if procs else "Sub.TButton")

    def select_all(self):
        kids = self.tree.get_children()
        self.tree.selection_set(kids if self.allv.get() else ())

    def on_select(self):
        sel, kids = set(self.tree.selection()), self.tree.get_children()
        for i in kids:
            self.tree.set(i, "chk", "☑" if i in sel else "☐")
        self.allv.set(bool(kids) and len(sel) == len(kids))
        self.sel_buttons()
        if len(sel) == 1:
            self.load_size(next(iter(sel)))

    def on_tree_click(self, e):
        col = self.tree.identify_column(e.x)
        row = self.tree.identify_row(e.y)
        if not row or self.tree.identify_region(e.x, e.y) != "cell":
            return
        if col == "#1":  # the check box: toggle this row, keep the others
            self.tree.selection_toggle(row)
            return "break"
        shown = self.tree["displaycolumns"]  # hidden columns do not count: ⋮ is the last one shown
        if col == "#%d" % (len(self.tree["columns"]) if "#all" in shown else len(shown)):  # ⋮
            self.app_menu(e)
            return "break"

    def app_menu(self, e):
        row = self.tree.identify_row(e.y)
        if row and row not in self.tree.selection():
            self.tree.selection_set(row)
        if self.tree.selection():
            self.update_act_menu()
            self.menu.tk_popup(e.x_root, e.y_root)

    def _sel_states(self):
        """The pkg dicts of the selected apps (removed / disabled / system flags), for context‑aware menus.
        Reads the tree directly: selected() would pop a "pick an app" dialog when nothing is selected."""
        sel = set(self.tree.selection())
        return [p for p in self.pkgs if p["name"] in sel]

    def update_act_menu(self):
        """Grey out actions that do not fit the selection: Restore only for removed apps, Enable only for disabled.
        Entries are addressed by index (self.act_i): a label index would break after a language change."""
        if not hasattr(self, "act_i"):
            return
        sel = self._sel_states()
        has = bool(sel)
        state = lambda flag: "normal" if flag else "disabled"
        i = self.act_i
        self.menu.entryconfigure(i["uninstall"], state=state(has))
        self.menu.entryconfigure(i["restore"], state=state(any(p["removed"] for p in sel)))
        self.menu.entryconfigure(i["disable"], state=state(any(not p["removed"] and not p["disabled"] for p in sel)))
        self.menu.entryconfigure(i["enable"], state=state(any(p["disabled"] for p in sel)))
        for k in ("acache", "apk", "perm", "bgon", "bgoff"):
            self.menu.entryconfigure(i[k], state=state(has))

    def show_act_menu(self):
        if not self.tree.selection():
            return
        self.update_act_menu()
        b = self.act_btn
        self.menu.tk_popup(b.winfo_rootx(), b.winfo_rooty() + b.winfo_height())

    def show_more_menu(self):
        b = self.more_btn
        self.more_menu.tk_popup(b.winfo_rootx(), b.winfo_rooty() + b.winfo_height())

    def load_size(self, pkg):
        """Size of one selected app, asked once per phone (it costs two adb calls)."""
        s = self.serial()
        if not s or (s, pkg) in self.sizes:
            return
        self.sizes[(s, pkg)] = None  # asked: don't ask again while it runs

        def work():
            n = core.apk_size(s, pkg)
            self.later(self.show_size, s, pkg, n)
        threading.Thread(target=work, daemon=True).start()

    def show_size(self, s, pkg, n):
        self.sizes[(s, pkg)] = n
        if s == self.serial() and self.tree.exists(pkg):
            self.tree.set(pkg, "size", self.size_text(s, pkg))

    def size_text(self, s, pkg):
        n = self.sizes.get((s, pkg))
        return "" if n is None else human(n)

    def build_mirror(self, pg):
        ttk.Label(pg, text=t("nav.mirror"), font=self.fonts["h2"]).pack(anchor="w")
        self.para(pg, t("mirror.about"), "Dim.TLabel", pady=(4, 10))
        found = bool(core.find_tool("scrcpy"))
        box = ui.Card(pg, padding=(14, 12))
        box.pack(fill="x")
        mon = ui.monitor(box, 190, 150, self.c["card"], self.c["acc"], self.c["card"])

        def show_mon(e=None):  # only where the window is wide: it must not squeeze the text
            if box.winfo_width() > 600:
                mon.place(relx=1, x=-14, y=8, anchor="ne")
                tk.Misc.tkraise(mon)
            else:
                mon.place_forget()
        box.bind("<Configure>", show_mon, add="+")
        row = ttk.Frame(box)
        row.pack(fill="x")
        self.scr_btn = self.btn(row, t("mirror.btn"), self.scrcpy, "Accent.TButton")
        self.scr_btn.pack(side="left")
        ttk.Label(box, text=t("mirror.found" if found else "mirror.missing"), style="Ok.TLabel" if found else "Err.TLabel").pack(
            anchor="w", pady=(8, 0))
        if not found:  # task() re-enables btns, so keep it out of that list
            self.btns.remove(self.scr_btn)
            self.scr_btn.state(["disabled"])
            self.scr_note = self.para(box, t("mirror.none"), "Err.TLabel", pady=(10, 0))
        self.btn(row, t("scrset.title"), self.scrcpy_settings).pack(side="left", padx=(8, 0))
        ttk.Label(box, text=t("mirror.keys"), font=self.fonts["bold"]).pack(anchor="w", pady=(14, 4))
        for k in ("mirror.k1", "mirror.k2"):
            self.para(box, "•  " + t(k), "Dim.TLabel")

    def scrcpy_settings(self):
        """Mirroring options in the side panel; each change is saved at once and used on the next scrcpy start."""
        w, f = self.modal(t("scrset.title"))
        self.para(f, t("scrset.help"), "Dim.TLabel", pady=(0, 10))
        grid = ttk.Frame(f)
        grid.pack(fill="x")
        self.scr_vars = {}
        auto = t("scrset.auto")
        for r, (key, ck, vals) in enumerate((
                ("scrset.size", "scrcpy_size", ("1024", "1280", "1600", "1920")),
                ("scrset.fps", "scrcpy_fps", ("30", "60", "90", "120")),
                ("scrset.bitrate", "scrcpy_bitrate", ("2", "4", "8", "12", "16", "24")))):
            ttk.Label(grid, text=t(key)).grid(row=r, column=0, sticky="w", pady=4, padx=(0, 8))
            cur = self.cfg.get(ck, 0)
            var = tk.StringVar(value=str(cur) if cur else auto)
            self.scr_vars[ck] = var
            cb = ttk.Combobox(grid, values=(auto,) + vals, textvariable=var, width=8, state="readonly")
            cb.grid(row=r, column=1, sticky="w", pady=4)
            cb.bind("<<ComboboxSelected>>", lambda e, k=ck, v=var: self._set_scr(k, v.get()))
        for key, ck in (("scrset.off", "scrcpy_off"), ("scrset.awake", "scrcpy_awake"), ("scrset.touches", "scrcpy_touches")):
            var = tk.BooleanVar(value=bool(self.cfg.get(ck, False)))
            self.scr_vars[ck] = var
            ttk.Checkbutton(f, text=t(key), variable=var,
                            command=lambda k=ck, v=var: self._set_scr(k, v.get())).pack(anchor="w", pady=4)

    def _set_scr(self, key, val):
        """Save one mirroring option; the "auto" choice and any non-number store 0 (or False for a checkbox)."""
        if isinstance(val, bool):
            self.cfg[key] = val
        else:
            self.cfg[key] = int(val) if str(val).isdigit() else 0
        self.save_cfg()

    def build_tools(self, pg):
        nb = self.tools_nb = ttk.Notebook(pg)
        nb.pack(fill="both", expand=True)
        main, more, info, term = (ttk.Frame(nb, padding=(0, 8, 0, 0)) for _ in range(4))
        for f, key in ((main, "tab.main"), (more, "tab.more"), (info, "tab.info"), (term, "tab.terminal")):
            nb.add(f, text=t(key))
        self.build_console(term)

        def box(parent, key):  # label + button row: no frame titles, fits 700x480
            r = len(parent.grid_slaves(column=0))
            ttk.Label(parent, text=t(key)).grid(row=r, column=0, sticky="w", pady=3, padx=(0, 8))
            f = ttk.Frame(parent)
            f.grid(row=r, column=1, sticky="w", pady=3)
            return f
        f = box(main, "tools.screen")
        self.btn(f, t("screenshot"), self.screenshot).pack(side="left", padx=(0, 4))
        self.btn(f, t("wake"), self.wake).pack(side="left")
        f = box(main, "tools.video")
        self.rec_btn = self.btn(f, t("rec.stop" if self.rec else "rec.start"), self.record)
        self.rec_btn.pack(side="left")
        f = box(main, "tools.reboot")
        for mode in ("", "recovery", "bootloader"):
            text = t("reboot." + (mode or "normal"))
            self.btn(f, text, lambda m=mode, x=text: self.reboot(m, x)).pack(side="left", padx=(0, 4))
        f = box(main, "tools.keys")
        for name, code in core.KEYS.items():
            text = t("key." + name)
            self.btn(f, text, lambda c=code, x=text: self.key(c, x)).pack(side="left", padx=(0, 4))

        f = box(more, "dns.title")
        for key, host in ADS_HOSTS:
            self.btn(f, t(key), lambda h=host: self.set_dns(h)).pack(side="left", padx=(0, 4))
        f = box(more, "text.row")
        self.text_in = ttk.Entry(f, width=16)
        self.text_in.pack(side="left", padx=(0, 4))
        self.text_in.bind("<Return>", lambda e: self.send_text())
        self.btn(f, t("text.send"), self.send_text).pack(side="left")
        ttk.Label(more, text=t("text.help"), style="Dim.TLabel", wraplength=420, justify="left").grid(
            row=9, column=0, columnspan=2, sticky="w", pady=(6, 0))
        f = box(more, "tools.cache")
        self.btn(f, t("cache.clear"), self.clear_cache).pack(side="left")
        f = box(more, "tools.logs")
        self.btn(f, t("dump.save"), self.dump_log).pack(side="left")
        f = box(more, "tools.freset")
        self.btn(f, t("freset.btn"), self.factory_reset, "Danger.TButton").pack(side="left")

        self.btn(info, t("refresh"), self.load_info).pack(side="bottom", anchor="w", pady=(8, 0))
        self.info = ttk.Label(info, text=t("nodata"), justify="left")
        self.info.pack(anchor="nw", fill="x")
        self.info.bind("<Configure>", lambda e: self.info.configure(wraplength=max(e.width, 100)))


    def build_journal(self, pg):
        c = self.c
        bar = ttk.Frame(pg, padding=(0, 0, 0, 6))
        bar.pack(fill="x")
        ttk.Label(bar, text=t("journal.actions"), font=self.fonts["bold"]).pack(side="left")
        self.btn(bar, t("dump.save"), self.dump_log).pack(side="right")
        self.btn(bar, "LogCat", self.open_logcat).pack(side="right", padx=4)
        under = ttk.Frame(pg)
        under.pack(side="bottom", fill="x", pady=(6, 0))
        self.btn(under, t("hist.title"), self.history_window).pack(side="left")
        lsb = ttk.Scrollbar(pg, orient="vertical")
        lsb.pack(side="right", fill="y")  # first, so a narrow window squeezes the text, not the scrollbar
        self.logbox = tk.Text(pg, width=1, height=1, state="disabled", wrap="word", relief="flat", borderwidth=1,
                              yscrollcommand=lsb.set, bg=c["field"], fg=c["fg"], insertbackground=c["fg"],
                              highlightbackground=c["border"])
        lsb.configure(command=self.logbox.yview)
        self.logbox.pack(side="left", fill="both", expand=True)
        for line in self.loglines:
            self.add_log(line, keep=False)


    def toggle_theme(self):
        self.cfg["theme"] = "light" if self.dark() else "dark"
        self.save_cfg()
        self.apply_theme()
        self.rebuild()

    def dark(self):
        return self.cfg["theme"] == "dark" or self.cfg["theme"] == "system" and system_dark()

    def apply_settings(self):
        """Language, theme, font size, transparency and adb choice from self.cfg."""
        i18n.LANG = self.cfg["lang"]
        size = self.cfg.get("font_size", DEFAULTS["font_size"])
        for name in ("TkDefaultFont", "TkTextFont", "TkFixedFont", "TkHeadingFont", "TkMenuFont"):
            tkfont.nametofont(name).configure(size=size)
        fam = tkfont.nametofont("TkDefaultFont").actual("family")
        for name, add in (("h1", 7), ("h2", 3), ("bold", 0)):
            self.fonts[name].configure(family=fam, size=size + add, weight="bold")
        self.fonts["tree"].configure(family=fam, size=size + 3)  # app list: big rows with big icons
        self.fonts["icon"].configure(family="Segoe MDL2 Assets" if self.mdl2 else fam, size=size + 2)
        self.apply_theme()
        try:
            self.root.attributes("-alpha", self.cfg.get("alpha", 100) / 100)
        except tk.TclError:
            pass
        adb = shutil.which("adb") if self.cfg.get("adb") == "path" else core.find_adb()
        if not adb and self.cfg.get("adb") == "path":
            core.log(t("adb.path_missing"))
            adb = core.find_adb()
        changed, core.ADB = adb != core.ADB, adb
        if hasattr(self, "adb_lbl"):
            self.paint_adb()
        return changed

    def paint_adb(self):
        key = "adb.missing" if not core.ADB else "state.device" if self.serial() else "adb.ready"
        self.adb_lbl.config(text="● " + t(key).capitalize(), fg=self.c["ok" if core.ADB else "err"])

    # --- helpers ---
    def btn(self, parent, text, cmd, style="TButton"):
        b = ttk.Button(parent, text=text, command=cmd, style=style)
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
            self.status.config(text=t("busy", what=busy))
            core.log(t("busy", what=busy))

        def worker():
            try:
                res, ok = work(), True
            except Exception as e:
                res, ok = (str(e) if str(e).startswith(t("error")) else t("error.x", e=e)), False
                core.log(res)

            def finish():
                self.busy -= 1
                if not self.busy:  # another task may still be running
                    for b in self.btns:
                        b.state(["!disabled"])
                    self.sel_buttons()
                    self.root.config(cursor="")
                    self.status.config(text=self.hint)
                if not ok:
                    self.hint = res
                    self.status.config(text=res)
                elif done:
                    done(res)
            self.later(finish)
        threading.Thread(target=worker, daemon=True).start()

    def add_log(self, line, keep=True):
        if keep:
            self.loglines = self.loglines[-999:] + [line]
            self.add_recent(line)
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
            st = self.dev_state()
            messagebox.showinfo("ADB Manager", t("hint." + (st if st in ("device", "unauthorized", "offline") else "none")))
        return s

    def report(self, title, fails, reload=True, show=True):
        """After an action: reload the list (or the devices, if the phone is gone), show failures."""
        if any("not found" in out or "offline" in out for _, out in fails):
            self.refresh()
        elif reload:
            self.load()
        if fails and show:
            lines = [f"{name}: {core.short(out)}" for name, out in fails[:10]]
            messagebox.showerror(title, t("fail.n", n=len(fails)) + "\n\n" + "\n".join(lines))

    def selected(self):
        sel = list(self.tree.selection())
        if not sel:
            messagebox.showinfo("ADB Manager", t("pick.apps"))
        return sel

    def result(self, title, ok, out):
        """Log line of one action."""
        core.log(f"{title}: " + ("OK" if ok else t("fail", e=core.short(out))))

    # --- devices and packages ---
    def refresh(self):
        if not core.ADB:
            core.ADB = core.find_adb()
            self.paint_adb()
        if not core.ADB:
            self.hint = t("adb.missing")
            self.status.config(text=self.hint)
            messagebox.showerror(t("adb.missing"), t("adb.missing.text", dir=core.base_dir()))
            return
        self.vers.clear()  # refresh: versions and sizes may have changed on the phone
        self.sizes.clear()

        def work():
            try:
                return core.devices()
            except RuntimeError as e:  # adb server itself is broken
                core.log(str(e))
                return e

        def done(r):
            self.show_devices([] if isinstance(r, Exception) else r)
            if isinstance(r, Exception):  # list cleared above; say what to do
                self.hint = t("adb.server", e=r)
                self.status.config(text=self.hint)
        self.task(work, done)

    def show_devices(self, devs, load=True, old=None):
        old = old or self.serial()
        self.devs = devs
        self.dev["values"] = [f"{m} • {s}" if m else s for s, st, m in devs]  # state: badge next to it
        self.dtree.delete(*self.dtree.get_children())
        for s, st, m in devs:
            self.dtree.insert("", "end", iid=s, values=(m or "—", s, self.state_text(st)))
        idx = next((i for i, d in enumerate(devs) if d[0] == old), 0)
        if devs:
            self.dev.current(idx)
        else:
            self.dev.set("")
        if load:
            self.on_device()
        else:  # rebuild: same phone, same lists
            self.paint_state()
            self.fill()

    def pick_device(self):
        sel = self.dtree.selection()
        i = next((i for i, d in enumerate(self.devs) if sel and d[0] == sel[0]), -1)
        if i >= 0 and i != self.dev.current():
            self.dev.current(i)
            self.on_device()

    def paint_state(self):
        st = self.dev_state()
        conn = " · " + core.conn_type(self.devs[self.dev.current()][0]) if st else ""
        self.state_lbl.config(text="● " + self.state_text(st).capitalize() + conn,
                              style="Ok.TLabel" if st == "device" else "Warn.TLabel" if st else "Err.TLabel")
        self.ov["device"].config(text=self.state_text(st).capitalize())
        self.paint_adb()
        if st and self.dtree.exists(self.devs[self.dev.current()][0]):
            self.dtree.selection_set(self.devs[self.dev.current()][0])

    @staticmethod
    def state_text(st):
        return t("state." + st) if f"state.{st}" in i18n.T else st or t("state.none")

    def on_device(self):
        if self.wait_for and self.wait_for != self.serial():  # the phone the overlay waited for is gone
            self.wait_end(self.wait_for)
        if self.logproc and self.serial() != self.log_for:  # logcat of another (or gone) phone
            self.stop_logcat()
        st = self.dev_state()
        self.paint_state()
        self.hint = self.device_hint()
        self.status.config(text=self.hint)
        if self.files_for != self.serial():  # files of the old (or no) phone
            self.reset_files()
        if self.procs_for != self.serial():
            self.procs, self.procs_for = [], None
            self.fill_procs()
            if self.page == "apps" and self.apps_mode == "procs" and self.serial():
                self.load_procs()
        if st == "device":
            self.load()
            self.load_icons(self.serial())
            if self.page in ("tools", "overview") and self.info_for != self.serial():  # info of the old phone
                self.load_info()
            if self.page == "files":
                self.load_files()
        else:
            self.pkgs = []
            self.fill()
            self.info_for = None
            self.info.config(text=t("nodata"))
            self.show_overview(None)

    def device_hint(self):
        st = self.dev_state()
        return t("hint." + (st or "none")) if st in (None, "device", "unauthorized", "offline") else t("hint.other", st=st)

    def load(self):
        s = self.serial()
        if s:
            kind = self.kindv.get()
            vers = self.vers.get(s)

            def work():
                return core.packages(s, kind), vers if vers is not None else core.versions(s)

            def done(r):
                if r[1]:  # {}: the read failed, ask again next time
                    self.vers[s] = r[1]
                if (self.serial(), self.kindv.get()) == (s, kind):  # the user switched filter/device meanwhile
                    self.set_pkgs(r[0])
            self.task(work, done)

    def load_icons(self, s, force=False):
        """App labels and icons from the helper app, in the background. A phone that gave nothing is asked again
        (not before ICON_RETRY s pass, unless "Refresh data" forces it): one failed run must not last until restart."""
        if s in self.helper_busy or not force and (s in self.helper_ok or time.monotonic() - self.helper_fail.get(s, -ICON_RETRY) < ICON_RETRY):
            return
        dest = os.path.join(core.cache_dir("icons"), re.sub(r"[^\w.-]", "_", s))
        if not self.helper.get(s):  # last session's names and icons at once; the helper refreshes them
            self.helper[s] = core.read_index(dest)
            if self.helper[s] and s == self.serial():
                self.fill()
        self.helper_fail[s] = time.monotonic()
        self.helper_busy.add(s)
        if not self.helper[s]:
            self.wait_show(s)

        def work():
            try:
                ok, out, res = core.app_icons(s, dest)
            except (RuntimeError, OSError) as e:
                ok, out, res = False, str(e), None
            self.later(self.show_icons, s, ok, out, res)
        threading.Thread(target=work, daemon=True).start()

    def show_icons(self, s, ok, out, res):
        self.helper_busy.discard(s)
        if res:
            self.helper[s] = res
            self.helper_ok.add(s)
            old = os.path.dirname(next(iter(res[1].values()), "")) or core.cache_dir("icons")  # new files, same names
            self.imgs = {k: v for k, v in self.imgs.items() if not (isinstance(k, tuple) and str(k[0]).startswith(old))}
        elif not self.helper.get(s):
            self.helper[s] = None
        self.wait_end(s)
        if res and s == self.serial():
            self.fill()
            if self.procs_for == s:
                self.fill_procs()
        if ok or self.helper_warned:
            return
        self.helper_warned = True  # once per session: the list works without icons
        w, f = self.modal(t("helper.title"))
        why = t("helper.missing") if out == "missing" else t("fail.short", e=core.short(out))
        self.para(f, why + "\n\n" + t("helper.text", p=os.path.dirname(core.helper_apk())), pady=(0, 10)).configure(width=60)
        ttk.Button(f, text="OK", style="Accent.TButton", command=w.destroy).pack(anchor="e")

    def wait_ui(self, pg):
        """Overlay over the Apps page while the helper collects names and icons (placed by wait_show)."""
        self.wait_box = ttk.Frame(pg, style="Bg.TFrame")
        mid = ttk.Frame(self.wait_box, style="Card.TFrame", padding=16)
        mid.place(relx=0.5, rely=0.5, anchor="center")
        ttk.Label(mid, text=t("wait.text"), wraplength=340, justify="center").pack(pady=(0, 10))
        self.wait_bar = ttk.Progressbar(mid, mode="indeterminate", length=240)
        self.wait_bar.pack(pady=(0, 12))
        ttk.Button(mid, text=t("wait.skip"), command=lambda: self.wait_end(self.wait_for)).pack()
        if self.wait_for:  # rebuilt (theme, language) while waiting
            self.wait_place()

    def wait_place(self):
        self.wait_box.place(x=0, y=0, relwidth=1, relheight=1)
        self.wait_box.lift()
        self.wait_bar.start(15)

    def wait_show(self, s):
        self.wait_for = s
        self.wait_place()
        self.wait_job = self.root.after(int(ICON_WAIT * 1000), self.wait_end, s, True)

    def wait_end(self, s, timeout=False):
        """Close the overlay (done, skipped, time out). The helper may still finish later: its icons then appear."""
        if s != self.wait_for:
            return
        if self.wait_job:
            self.root.after_cancel(self.wait_job)
        self.wait_for = self.wait_job = None
        self.wait_bar.stop()
        self.wait_box.place_forget()
        if timeout:
            core.log(t("wait.timeout", n=ICON_WAIT))

    def poll(self):
        """Auto-detect: every POLL ms ask adb for the device list in a thread (never while a task runs)."""
        try:
            if POLL:
                self.root.after(POLL, self.poll)
        except tk.TclError:  # window closed
            return
        if self.busy or self.polling or not core.ADB:
            return
        self.polling = True

        def work():
            try:
                r = core.devices()
            except Exception:  # adb server trouble: the next check tries again, the window stays alive
                r = None
            self.later(self.polled, r)
        threading.Thread(target=work, daemon=True).start()

    def polled(self, r):
        self.polling = False
        if r is None or self.busy or r == self.devs:  # a task started meanwhile will refresh by itself
            return
        old, new = {d[0] for d in self.devs}, {d[0] for d in r}
        for s in sorted(new - old):
            core.log(t("poll.on", s=s))
        for s in sorted(old - new):
            core.log(t("poll.off", s=s))
        self.vers.clear()
        self.sizes.clear()
        i = self.dev.current()  # serial() is None for an unauthorized phone: keep it selected anyway
        self.show_devices(r, old=self.devs[i][0] if 0 <= i < len(self.devs) else None)

    def set_pkgs(self, pkgs):
        self.pkgs = pkgs
        self.fill()

    def fill(self):
        q = self.q.get().strip().lower()
        sel, top = self.tree.selection(), self.tree.yview()[0]  # keep them across reloads
        self.tree.delete(*self.tree.get_children())
        s = self.serial()
        vers = self.vers.get(s, {})
        n = 0
        labels, icons = self.helper.get(s) or ({}, {})
        for p in self.pkgs:
            pkg = p["name"]
            name = labels.get(pkg) or core.app_name(pkg)
            if q and q not in f"{name} {pkg}".lower():
                continue
            crit = core.is_critical(pkg)
            state = t("st.removed" if p["removed"] else "st.disabled" if p["disabled"] else "st.enabled")
            tags = (("crit",) if crit else ("gone",) if p["removed"] else ("off",) if p["disabled"]
                    else ("sysapp",) if p["system"] else ()) + (("odd",) if n % 2 else ())
            img = icons.get(pkg) and self.image(icons[pkg], ICON)
            self.tree.insert("", "end", iid=pkg, tags=tags, image=img or "",
                             values=("☐", "⚠ " + name if crit else name, pkg, vers.get(pkg, ""), self.size_text(s, pkg), state, "⋮"))
            n += 1
        self.count.config(text=t("apps.all", n=n))
        self.tree.selection_set([i for i in sel if self.tree.exists(i)])
        self.tree.yview_moveto(top)
        self.on_select()

    # --- actions ---
    def do(self, key, pkgs=None, system=None):
        s = self.need_serial()
        pkgs = pkgs or (s and self.selected())
        if not pkgs:
            return
        title, fn = t("title." + key), ACTIONS[key]
        system = system if system is not None else {p["name"] for p in self.pkgs if p["system"]}
        copy = key == "uninstall" and self.cfg.get("backup_apk", True)
        if key == "uninstall":  # normal apps go for good, system ones are only hidden for user 0
            fn = lambda s, p: core.uninstall(s, p, full=p not in system)
        crit_any = any(core.is_critical(p) for p in pkgs)
        if key in CONFIRM and (crit_any or not self.cfg.get("quiet")):  # quiet mode still warns on critical
            ask, undo = t("confirm." + key, n=len(pkgs)), t("undo." + key)
            if key == "uninstall":
                sysn = [p for p in pkgs if p in system]
                undo = (t("undo.full") if len(sysn) < len(pkgs) else "") + (
                    ("\n\n" if len(sysn) < len(pkgs) else "") + undo if sysn else "")
            nm = {p: f"{core.app_name(p)} ({p})" for p in pkgs}
            lst = "\n".join(nm[p] for p in pkgs[:15]) + (t("more", n=len(pkgs) - 15) if len(pkgs) > 15 else "")
            crit = [p for p in pkgs if core.is_critical(p)]
            if crit:  # straight to the strong warning, default "No"; all names, critical first and marked
                names = [nm[p] + t("crit.mark") for p in crit] + [nm[p] for p in pkgs if p not in crit]
                lst = "\n".join(names[:15]) + (t("more", n=len(names) - 15) if len(names) > 15 else "")
                ok = messagebox.askyesno(t("crit.title"), f"{ask}\n\n{lst}\n\n" + t("crit.text"),
                                         icon="warning", default="no")
            else:
                ok = messagebox.askyesno(title, f"{ask}\n\n{lst}\n\n{undo}")
            if not ok:
                return

        def work():
            fails = []
            for p in pkgs:
                full, files = key == "uninstall" and p not in system, []
                if full and copy:  # keep an APK copy, so that "history" can bring the app back
                    saved, files, out = tools.apk_copy(s, p)
                    if not saved:  # no copy: do not delete
                        core.log(f"{title} {p}: " + t("apkcopy.fail", e=core.short(out)))
                        fails.append((p, t("apkcopy.fail", e=core.short(out))))
                        continue
                ok, out = fn(s, p)
                self.result(f"{title} {p}", ok, out)
                if ok:
                    tools.history_add(s, "full" if full else key, p, files)
                fails += [] if ok else [(p, out)]
            core.log(t("log.summary", title=title, ok=len(pkgs) - len(fails), n=len(pkgs)))
            return fails
        def done(fails):
            self.report(title, fails)
            if self.apps_mode == "procs":  # deleted apps must leave the process list too
                self.load_procs()
        self.task(work, done, busy=title)

    def install(self):
        s = self.need_serial()
        paths = s and filedialog.askopenfilenames(title=t("apk.pick"), filetypes=[("APK, XAPK, APKS", "*.apk *.xapk *.apks *.apkm")])
        if not paths:
            return
        plain = all(p.lower().endswith(".apk") for p in paths)
        split = len(paths) > 1 and plain and messagebox.askyesnocancel(t("title.apk"), t("apk.split", n=len(paths)))
        if split is None:
            return
        self.install_paths(s, [list(paths)] if split else [[p] for p in paths])  # split: parts of one app (install-multiple)

    def backup(self):
        s = self.need_serial()
        pkgs = s and self.selected()
        folder = pkgs and filedialog.askdirectory(title=t("backup.folder"))
        if not folder:
            return

        def work():
            fails, saved, split = [], 0, []
            for p in pkgs:
                ok, out, files = core.backup(s, p, folder)
                saved += len(files)
                split += [p] if len(files) > 1 else []
                core.log(f"{t('title.backup')} {p}: " + (t("backup.ok", n=len(files)) if ok else t("fail", e=core.short(out))))
                fails += [] if ok else [(p, out)]
            return fails, saved, split

        def done(r):
            fails, saved, split = r
            if saved:
                messagebox.showinfo(t("title.backup"), t("backup.done", n=saved, folder=folder) + (
                    t("backup.split", list="\n".join(split)) if split else ""))
            self.report(t("title.backup"), fails, reload=False)
        self.task(work, done, busy=t("title.backup"))

    def sel_buttons(self):
        """Buttons that need a selection: off without one (task() turns all buttons on when it ends)."""
        if self.busy:
            return
        if hasattr(self, "act_btn"):
            self.act_btn.state(["!disabled" if self.tree.selection() else "disabled"])
            self.update_act_menu()
        if hasattr(self, "pact_btn"):
            self.pact_btn.state(["!disabled" if self.sel_procs() else "disabled"])
            self.update_pact_menu()

    def reload_apps(self):
        """"Refresh data": the list now, versions and sizes read again."""
        s = self.serial()
        self.vers.pop(s, None)
        self.sizes = {k: v for k, v in self.sizes.items() if k[0] != s}
        self.load()
        if s:
            self.load_icons(s, force=True)

    def clear_app_cache(self):
        s = self.need_serial()
        pkgs = s and self.selected()
        if not pkgs:
            return
        title = t("acache.title")
        if not self.cfg.get("quiet") and not messagebox.askyesno(title, t("acache.ask", n=len(pkgs), list="\n".join(
                f"{core.app_name(p)} ({p})" for p in pkgs[:15]))):
            return

        def work():
            res = []
            for p in pkgs:
                st, n = core.clear_app_cache(s, p)
                core.log(f"{title} {p}: " + ("OK, " + human(n) if st == "ok" else t("acache." + st)))
                res.append((p, st, n))
            return res

        def done(res):
            lines = [f"{core.app_name(p)}: " + (t("acache.freed", n=human(n)) if st == "ok" else t("acache." + st))
                     for p, st, n in res]
            messagebox.showinfo(title, "\n".join(lines[:20]) + "\n\n" + t("acache.note"))
        self.task(work, done, busy=title)

    def modal(self, title):
        """Open a dialog inside the right-hand side panel (one at a time), returning (panel, content frame).
        The panel stands in for a Toplevel, so the existing dialog code is unchanged; its buttons leave
        self.btns when it closes."""
        return self.open_panel(title)

    def open_panel(self, title, width=360):
        if self.panel is not None:
            self.panel.destroy()
        c = self.c
        # a drawer that floats over the right edge: the content below is not reflowed, so a narrow window stays usable
        width = max(300, min(width, self.root.winfo_width() - 160 or width))
        wrap = tk.Frame(self.root, bg=c["border"])
        wrap.place(relx=1.0, rely=0, anchor="ne", relheight=1.0, width=width)
        wrap.lift()
        inner = tk.Frame(wrap, bg=c["card"])
        inner.pack(side="right", fill="both", expand=True, padx=(1, 0))  # 1 px divider on the left edge
        bar = tk.Frame(inner, bg=c["head"])
        bar.pack(fill="x")
        head = tk.Label(bar, text=title, bg=c["head"], fg=c["fg"], font=self.fonts["h2"], anchor="w")
        head.pack(side="left", fill="x", expand=True, padx=12, pady=8)
        body = ttk.Frame(inner, padding=14)
        panel = Panel(self, wrap, head, body)
        ttk.Button(bar, text="✕", style="Icon.TButton", width=0, command=panel.destroy).pack(side="right", padx=(0, 8))
        body.pack(fill="both", expand=True)
        self.panel = panel
        self._esc = self.root.bind("<Escape>", lambda e: panel.destroy(), add="+")
        return panel, body

    def _panel_width(self, w):
        if self.panel is not None:
            self.panel._wrap.place_configure(width=max(300, min(w, self.root.winfo_width() - 140 or w)))

    def _close_panel(self, panel):
        if panel is None:
            return
        for fn in panel._on_destroy:
            try:
                fn(None)
            except Exception:
                pass
        body = str(panel._body)
        self.btns = [b for b in self.btns if not str(b).startswith(body)]
        try:
            self.root.unbind("<Escape>", self._esc)
        except (tk.TclError, AttributeError):
            pass
        try:
            panel._wrap.destroy()
        except tk.TclError:
            pass
        if self.panel is panel:
            self.panel = None

    def factory_reset(self):
        """No root: adb cannot reset. Guided: step 1 remove Google accounts (FRP), step 2 open the reset screen.
        The reset step stays locked until the phone has no Google account, so a reset never triggers an FRP lock."""
        s = self.need_serial()
        if not s:
            return
        w, f = self.modal(t("freset.title"))
        ttk.Label(f, text=t("freset.title"), font=self.fonts["h2"], foreground=self.c["err"]).pack(anchor="w")
        ttk.Label(f, text=t("freset.text"), wraplength=440, justify="left").pack(anchor="w", pady=(6, 10))

        ttk.Label(f, text=t("frp.step1"), font=self.fonts["bold"]).pack(anchor="w")
        self.frp_lbl = ttk.Label(f, text=t("frp.checking"), wraplength=440, justify="left", style="Dim.TLabel")
        self.frp_lbl.pack(anchor="w", pady=(2, 6))
        arow = ttk.Frame(f)
        arow.pack(anchor="w", pady=(0, 12))
        self.frp_open_btn = self.btn(arow, t("frp.open"), lambda: self._frp_open(s))
        self.frp_open_btn.pack(side="left", padx=(0, 4))
        self.btn(arow, t("frp.recheck"), lambda: self._frp_check(s, w)).pack(side="left")

        ttk.Label(f, text=t("frp.step2"), font=self.fonts["bold"]).pack(anchor="w")
        ttk.Label(f, text=t("freset.type", word=RESET_WORD), wraplength=440, justify="left").pack(anchor="w", pady=(2, 0))
        self.frp_word = tk.StringVar()
        self.frp_entry = ttk.Entry(f, textvariable=self.frp_word, width=16)
        self.frp_entry.pack(anchor="w", pady=(4, 10))
        bar = ttk.Frame(f)
        bar.pack(fill="x")
        self.frp_go = self.btn(bar, t("freset.go"), lambda: self.do_reset(w, s), "Danger.TButton")
        self.frp_go.pack(side="right")
        self.frp_go.state(["disabled"])
        self.btns.remove(self.frp_go)  # only cleared accounts + the typed word turn it on
        self.btn(bar, t("cancel"), w.destroy).pack(side="right", padx=4)
        self.frp_clear = False
        self.frp_word.trace_add("write", lambda *a: self._frp_update())
        self._frp_check(s, w)
        core.log(t("freset.opened"))

    def _frp_update(self):
        """The reset button turns on only when accounts are clear AND the confirm word is typed."""
        ok = self.frp_clear and self.frp_word.get().strip().upper() == RESET_WORD
        self.frp_go.state(["!disabled" if ok else "disabled"])

    def _frp_check(self, s, w):
        """Look for Google accounts; show them, and lock or unlock the reset step accordingly."""
        self.frp_lbl.config(text=t("frp.checking"), style="Dim.TLabel")

        def done(accounts):
            if not w.winfo_exists():
                return
            if accounts is None:
                self.frp_clear = False
                self.frp_lbl.config(text=t("frp.unknown"), style="Err.TLabel")
            elif accounts:
                self.frp_clear = False
                self.frp_lbl.config(text=t("frp.has") + "\n•  " + "\n•  ".join(accounts), style="Err.TLabel")
            else:
                self.frp_clear = True
                self.frp_lbl.config(text=t("frp.none"), style="Ok.TLabel")
            self.frp_open_btn.state(["!disabled" if accounts else "disabled"])
            self._frp_update()
        self.task(lambda: core.google_accounts(s), done, busy=t("frp.checking"))

    def _frp_open(self, s):
        """Open the Accounts settings screen so the user can remove each Google account."""
        def work():
            ok, out = core.open_accounts(s)
            self.result(t("frp.open"), ok, out)
            return ok, out

        def done(r):
            if r[0]:
                messagebox.showinfo(t("freset.title"), t("frp.opened"))
            else:
                messagebox.showerror(t("freset.title"),
                                     t("phone.gone") if "not found" in r[1] else t("fail.short", e=core.short(r[1])))
        self.task(work, done, busy=t("frp.open"))

    def do_reset(self, w, s):
        if not getattr(self, "frp_clear", False):  # belt and suspenders: the button is already locked
            return messagebox.showinfo(t("freset.title"), t("frp.locked"), parent=w)
        w.destroy()
        title = t("freset.title")

        def work():
            ok, out = core.open_reset(s)
            self.result(t("freset.log", how=out if ok else "—"), ok, out)
            return ok, out

        def done(r):
            ok, out = r
            if ok:
                messagebox.showinfo(title, t("freset.where") + ("\n\n" + t("freset.main") if out == "settings" else ""))
            else:
                messagebox.showerror(title, t("phone.gone") if "not found" in out else t("fail.short", e=core.short(out)))
        self.task(work, done, busy=title)

    # --- unwanted apps wizard ---
    def suspects(self):
        """Window with apps that look suspicious (reasons shown); the chosen ones are deleted for good."""
        s = self.need_serial()
        if not s:
            return
        w, f = self.modal(t("ssusp.title"))
        w.geometry("640x420")
        w.minsize(480, 320)
        marks, found = set(), []
        self.para(f, t("ssusp.help"), "Dim.TLabel", side="top", pady=(0, 6))
        bar = ttk.Frame(f)
        bar.pack(side="bottom", fill="x", pady=(8, 0))
        count = ttk.Label(bar, text="", style="Dim.TLabel")
        count.pack(side="left")
        tree = ttk.Treeview(f, columns=("chk", "name", "why"), show="headings", selectmode="none")
        for col, key, wd in (("chk", "", 30), ("name", "col.name", 200), ("why", "ssusp.why", 300)):
            tree.heading(col, text=t(key) if key else "")
            tree.column(col, width=wd, minwidth=30, stretch=col != "chk", anchor="center" if col == "chk" else "w")

        def fill():
            tree.delete(*tree.get_children())
            for p, why in found:
                tree.insert("", "end", iid=p, values=("☑" if p in marks else "☐", f"{core.app_name(p)} ({p})",
                                                      ", ".join(t(k) for k in why)))
            count.config(text=t("wiz.count", n=len(marks), total=len(found)) if found else t("ssusp.none"))

        def go():
            pkgs = [p for p, _ in found if p in marks]
            if not pkgs:
                return messagebox.showinfo(t("ssusp.title"), t("wiz.pick"), parent=w)
            w.destroy()
            self.do("uninstall", pkgs, system=set())  # normal apps only: asked, then removed for good

        self.btn(bar, t("ssusp.go"), go, "Danger.TButton").pack(side="right")
        self.btn(bar, t("close"), w.destroy).pack(side="right", padx=4)
        tree.pack(fill="both", expand=True)

        def toggle(e):
            row = tree.identify_row(e.y)
            if row:
                marks.symmetric_difference_update({row})
                fill()
        tree.bind("<Button-1>", toggle)

        def done(r):
            if w.winfo_exists():
                found[:] = r
                fill()
        self.task(lambda: core.suspicious(s), done, busy=t("ssusp.title"))

    def unused_window(self):
        """Panel of apps Android marks as rarely/never opened (App Standby buckets); the chosen ones are deleted."""
        s = self.need_serial()
        if not s:
            return
        w, f = self.modal(t("unused.title"))
        w.geometry("640x420")
        w.minsize(480, 320)
        marks, found = set(), []
        self.para(f, t("unused.help"), "Dim.TLabel", side="top", pady=(0, 6))
        bar = ttk.Frame(f)
        bar.pack(side="bottom", fill="x", pady=(8, 0))
        count = ttk.Label(bar, text="", style="Dim.TLabel")
        count.pack(side="left")
        tree = ttk.Treeview(f, columns=("chk", "name", "why"), show="headings", selectmode="none")
        for col, key, wd in (("chk", "", 30), ("name", "col.name", 240), ("why", "unused.col", 180)):
            tree.heading(col, text=t(key) if key else "")
            tree.column(col, width=wd, minwidth=30, stretch=col != "chk", anchor="center" if col == "chk" else "w")

        def fill():
            tree.delete(*tree.get_children())
            for p, why in found:
                tree.insert("", "end", iid=p, values=("☑" if p in marks else "☐",
                                                      f"{core.app_name(p)} ({p})", t("unused." + why)))
            count.config(text=t("wiz.count", n=len(marks), total=len(found)) if found else t("unused.none"))

        def go():
            pkgs = [p for p, _ in found if p in marks]
            if not pkgs:
                return messagebox.showinfo(t("unused.title"), t("wiz.pick"), parent=w)
            w.destroy()
            self.do("uninstall", pkgs, system=set())  # normal apps only: asked, then removed for good

        self.btn(bar, t("ssusp.go"), go, "Danger.TButton").pack(side="right")
        self.btn(bar, t("close"), w.destroy).pack(side="right", padx=4)
        tree.pack(fill="both", expand=True)

        def toggle(e):
            row = tree.identify_row(e.y)
            if row:
                marks.symmetric_difference_update({row})
                fill()
        tree.bind("<Button-1>", toggle)

        def done(r):
            if not w.winfo_exists():
                return
            if r is None:  # device does not report standby buckets (Android 8 and older)
                w.destroy()
                return messagebox.showinfo(t("unused.title"), t("unused.unsupported"))
            found[:] = r
            fill()
        self.task(lambda: core.unused_apps(s), done, busy=t("unused.title"))

    def wizard(self):
        s = self.need_serial()
        if not s:
            return
        w, f = self.modal(t("wiz.title"))
        w.geometry("600x440")
        w.minsize(480, 360)
        lvl, marks, found = tk.IntVar(value=1), set(), []
        top = ttk.Frame(f)
        top.pack(fill="x")
        for i in range(1, 5):
            ttk.Radiobutton(top, text=t(f"wiz.l{i}"), value=i, variable=lvl, command=lambda: load()).pack(side="left", padx=(0, 10))
        desc = ttk.Label(f, text="", wraplength=560, justify="left")
        desc.pack(fill="x", pady=(6, 6))
        bar = ttk.Frame(f)
        bar.pack(side="bottom", fill="x", pady=(8, 0))
        go = self.btn(bar, t("wiz.go"), lambda: apply(), "Danger.TButton")
        go.pack(side="right")
        self.btn(bar, t("close"), w.destroy).pack(side="right", padx=4)
        self.btn(bar, t("ssusp.btn"), lambda: (w.destroy(), self.suspects())).pack(side="right")
        count = ttk.Label(bar, text="", style="Dim.TLabel")
        count.pack(side="left")
        tree = ttk.Treeview(f, columns=("chk", "name", "pkg", "lvl"), show="headings", selectmode="none")
        for col, key, wd in (("chk", "", 30), ("name", "col.name", 140), ("pkg", "col.pkg", 220), ("lvl", "wiz.col", 90)):
            tree.heading(col, text=t(key) if key else "")
            tree.column(col, width=wd, minwidth=30, stretch=col in ("name", "pkg"), anchor="center" if col == "chk" else "w")
        sb = ttk.Scrollbar(f, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        tree.pack(fill="both", expand=True)

        def fill():
            tree.delete(*tree.get_children())
            for p, n in found:
                tree.insert("", "end", iid=p, values=("☑" if p in marks else "☐", core.app_name(p), p, t(f"wiz.l{n}")))
            count.config(text=t("wiz.count", n=len(marks), total=len(found)) if found else t("wiz.none"))

        def toggle(e):
            row = tree.identify_row(e.y)
            if row:
                marks.symmetric_difference_update({row})
                fill()

        def load():
            n = lvl.get()
            desc.config(text=t(f"wiz.d{n}"), foreground=self.c["err" if n == 4 else "fg"])

            def done(r):
                if lvl.get() != n or not w.winfo_exists():  # the user picked another level meanwhile
                    return
                found[:] = r
                marks.clear()
                marks.update(p for p, _ in r if n < 4)  # Maximum: nothing checked, the user picks
                fill()
            self.task(lambda: core.debloat(s, n), done, busy=t("wiz.title"))

        def apply():
            pkgs = [p for p, _ in found if p in marks]
            if not pkgs:
                return messagebox.showinfo(t("wiz.title"), t("wiz.pick"), parent=w)
            lst = "\n".join(f"{core.app_name(p)} ({p})" for p in pkgs[:15]) + (
                t("more", n=len(pkgs) - 15) if len(pkgs) > 15 else "")
            if not messagebox.askyesno(t("wiz.title"), t("wiz.ask", n=len(pkgs)) + f"\n\n{lst}\n\n" + t("undo.disable"),
                                       icon="warning", default="no", parent=w):
                return

            def work():
                fails = []
                for p in pkgs:
                    ok, out = core.disable(s, p)
                    self.result(f"{t('wiz.log')} {p}", ok, out)
                    if ok:
                        tools.history_add(s, "wizard", p)
                    fails += [] if ok else [(p, out)]
                core.log(t("log.summary", title=t("wiz.log"), ok=len(pkgs) - len(fails), n=len(pkgs)))
                return fails

            def done(fails):
                messagebox.showinfo(t("wiz.title"), t("log.summary", title=t("wiz.log"), ok=len(pkgs) - len(fails),
                                                      n=len(pkgs)), **({"parent": w} if w.winfo_exists() else {}))
                self.report(t("wiz.log"), fails)
                if w.winfo_exists():
                    load()
            self.task(work, done, busy=t("wiz.log"))
        tree.bind("<Button-1>", toggle)
        self.wiz = (w, lvl, marks, found, apply, load)  # tests drive it
        load()

    # --- presets ---
    def save_preset(self):
        s = self.need_serial()
        path = s and filedialog.asksaveasfilename(title=t("preset.save"), defaultextension=".json",
                                                  initialfile=f"preset-{time.strftime('%Y%m%d')}.json",
                                                  filetypes=[("JSON", "*.json")])
        if not path:
            return

        def work():
            data = core.make_preset(s)
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=1)
            core.log(t("preset.saved", d=len(data["disabled"]), u=len(data["uninstalled"]), p=path))
            return data
        self.task(work, lambda d: messagebox.showinfo(t("preset.title"), t(
            "preset.saved", d=len(d["disabled"]), u=len(d["uninstalled"]), p=path)), busy=t("preset.save"))

    def load_preset(self):
        s = self.need_serial()
        path = s and filedialog.askopenfilename(title=t("preset.load"), filetypes=[("JSON", "*.json")])
        if not path:
            return
        try:
            data = core.read_preset(path)
        except ValueError as e:
            return messagebox.showerror(t("preset.title"), str(e))
        w, f = self.modal(t("preset.title"))

        def names(lst):
            return "\n".join("  " + p for p in lst[:8]) + (t("more", n=len(lst) - 8) if len(lst) > 8 else "")
        text = t("preset.summary", file=os.path.basename(path), d=len(data["disabled"]), u=len(data["uninstalled"]))
        text += "".join(f"\n\n{t(k)}\n{names(data[k2])}" for k, k2 in (("preset.dis", "disabled"), ("preset.un", "uninstalled"))
                        if data[k2])
        ttk.Label(f, text=text + "\n\n" + t("preset.help"), wraplength=440, justify="left").pack(anchor="w")
        bar = ttk.Frame(f)
        bar.pack(fill="x", pady=(10, 0))
        self.btn(bar, t("apply"), lambda: (w.destroy(), self.apply_preset(s, data)), "Accent.TButton").pack(side="right")
        self.btn(bar, t("cancel"), w.destroy).pack(side="right", padx=4)

    def apply_preset(self, s, data):
        title = t("preset.title")

        def work():
            r = core.apply_preset(s, data, lambda i, n: self.later(self.status.config, {"text": t("preset.step", i=i, n=n)}),
                                  lambda action, pkg: tools.history_add(s, action, pkg))
            core.log(t("preset.log", ok=len(r["ok"]), m=len(r["missing"]), c=len(r["critical"]), f=len(r["failed"])))
            return r

        def done(r):
            msg = t("preset.log", ok=len(r["ok"]), m=len(r["missing"]), c=len(r["critical"]), f=len(r["failed"]))
            if r["critical"]:
                msg += "\n\n" + t("preset.crit") + "\n" + "\n".join(r["critical"][:10])
            if r["failed"]:
                msg += "\n\n" + "\n".join(f"{p}: {core.short(o, 120)}" for p, o in r["failed"][:10])
            (messagebox.showwarning if r["failed"] else messagebox.showinfo)(title, msg)
            self.report(title, r["failed"], show=False)
        self.task(work, done, busy=title)


    # --- tools ---
    def load_info(self):
        s = self.need_serial()
        if not s:
            return

        def work():
            return core.device_info(s), core.battery(s), core.storage(s)

        def done(r):
            if self.serial() != s:  # phone switched or gone meanwhile: this info is stale
                return
            info, bat, store = r
            self.info_for = s
            self.show_overview((info, bat, store))
            self.load_picture(s)
            self.info.config(text="\n".join("   ".join(f"{k}: {v}" for k, v in info[i:i + 2])
                                            for i in range(0, len(info), 2)))
        self.task(work, done, busy=t("info.title"))

    def run_act(self, title, fn, *a, done=None):
        """One adb action: log it, show the error, optional done()."""
        def work():
            ok, out = fn(*a)
            self.result(title, ok, out)
            return ok, out

        def fin(r):
            if not r[0] and ("not found" in r[1] or "offline" in r[1]):
                messagebox.showerror(title, t("phone.gone"))
                self.refresh()
            elif not r[0]:
                messagebox.showerror(title, t("act.timeout") if "timed out" in r[1] else t("fail.short", e=core.short(r[1])))
            elif done:
                done()
        self.task(work, fin, busy=title)

    def screenshot(self):
        s = self.need_serial()
        dest = s and filedialog.asksaveasfilename(title=t("shot.save"), defaultextension=".png",
                                                  initialfile=time.strftime("screen_%Y%m%d_%H%M%S.png"),
                                                  filetypes=[("PNG", "*.png")])
        if dest:
            self.run_act(t("screenshot"), core.screenshot, s, dest, done=lambda: core.log(t("shot.saved", p=dest)))

    def record(self):
        if self.rec:  # stop: ask where to save, then pull
            s, proc = self.rec
            self.rec = None
            self.rec_btn.config(text=t("rec.start"))
            dest = filedialog.asksaveasfilename(title=t("video.save"), defaultextension=".mp4",
                                                initialfile=time.strftime("video_%Y%m%d_%H%M%S.mp4"),
                                                filetypes=[("MP4", "*.mp4")])
            # as a task even without dest: its rm must finish before a new recording can start
            self.run_act(t("rec.title"), core.record_stop, s, proc, dest or None)
            return
        s = self.need_serial()
        if s:
            self.rec = (s, core.record_start(s))
            self.rec_btn.config(text=t("rec.stop"))
            core.log(t("rec.started"))

    def scrcpy(self):
        s = self.need_serial()
        err = s and core.scrcpy(s, self.cfg)
        if err:
            messagebox.showerror("scrcpy", err)
        elif s:
            core.log(t("scrcpy.started"))

    def battery_info(self):
        """Overview battery card, "More": every figure the phone gives about its battery."""
        s = self.need_serial()
        if not s:
            return

        def done(rows):
            w, f = self.modal(t("bat.title"))
            for r, (key, val) in enumerate(rows):
                if val in ("?", "yes", "no"):
                    val = t(f"{key}.{val}" if key == "bat.wfast" and val != "?" else "bat." + val)
                ttk.Label(f, text=t(key) + ":", style="Dim.TLabel").grid(row=r, column=0, sticky="w", padx=(0, 16), pady=1)
                ttk.Label(f, text=val).grid(row=r, column=1, sticky="w", pady=1)
            ttk.Label(f, text=t("bat.note"), style="Dim.TLabel", wraplength=360, justify="left").grid(
                row=len(rows), column=0, columnspan=2, sticky="w", pady=8)
            self.btn(f, t("close"), w.destroy, "Accent.TButton").grid(row=len(rows) + 1, column=1, sticky="e")
            self.btn(f, t("bat.raw"), lambda: self.save_battery_raw(s)).grid(row=len(rows) + 1, column=0, sticky="w")
        self.task(lambda: core.battery_details(s), done, busy=t("bat.title"))

    def save_battery_raw(self, s):
        path = filedialog.asksaveasfilename(title=t("bat.raw"), defaultextension=".txt", initialfile="battery.txt")
        if not path:
            return

        def work():
            text = core.battery_raw(s)
            with open(path, "w", encoding="utf-8") as f:
                f.write(text)
            core.log(t("dump.done", path=path))
        self.task(work, busy=t("bat.raw"))

    def reboot_menu(self):
        """Overview "Reboot": a menu right under the button (Normal / Recovery / Bootloader), then the usual confirmation."""
        if not self.need_serial():
            return
        b = self.reboot_btn
        m = tk.Menu(self.root, tearoff=0, bg=self.c["card"], fg=self.c["fg"], activebackground=self.c["acc"],
                    activeforeground=WHITE, relief="flat", borderwidth=1)
        for mode in ("", "recovery", "bootloader"):
            text = t("reboot." + (mode or "normal"))
            m.add_command(label=text, command=lambda m=mode, x=text: self.reboot(m, x))
        self.reboot_popup = m
        m.tk_popup(b.winfo_rootx(), b.winfo_rooty() + b.winfo_height())

    def reboot(self, mode, text):
        s = self.need_serial()
        if s and messagebox.askyesno(t("reboot.title"), t("reboot.ask", mode=text), icon="warning", default="no"):
            self.run_act(t("reboot.log", mode=text), core.reboot, s, mode, done=self.refresh)

    def clear_cache(self):
        """All apps' caches (Tools and Overview buttons); the report compares the used space before and after."""
        s, title, m = self.need_serial(), t("cache.clear"), {}
        if not s or not messagebox.askyesno(title, t("cache.ask")):
            return

        def work():
            ok, out, *m["r"] = core.clear_all_caches(s)
            return ok, out

        def done():
            freed, before, after = m["r"]
            text = t("cache.nodf") if freed is None else t("cache.report", x=t("mb", n=freed / 1e6),
                                                             y=t("gb", n=before / 1e9), z=t("gb", n=after / 1e9))
            core.log(f"{title}: {text}")
            messagebox.showinfo(title, text)
            self.load_info()  # the storage card shows the new numbers
        self.run_act(title, work, done=done)

    def dump_log(self):
        s = self.need_serial()
        path = s and filedialog.asksaveasfilename(title=t("dump.save"), defaultextension=".txt",
                                                  initialfile=f"logcat-{time.strftime('%Y%m%d-%H%M%S')}.txt")
        if path:
            self.run_act(t("dump.save"), core.log_dump, s, path, done=lambda: messagebox.showinfo(
                t("dump.save"), t("dump.done", path=path)))

    def wake(self):
        s = self.need_serial()
        if s:
            self.run_act(t("wake"), core.key, s, core.WAKE)

    def key(self, code, text):
        s = self.need_serial()
        if s:
            self.run_act(t("key.log", k=text), core.key, s, code)


    # --- Wi-Fi ---
    def connect(self):
        addr = self.addr.get().strip()
        if not addr:
            messagebox.showinfo("Wi‑Fi", t("wifi.help"))
            return

        def work():
            ok, out = core.connect(addr)
            self.result(t("log.connect", a=addr), ok, out)
            return ok, out

        def done(r):
            ok, out = r
            if ok and self.cfg.get("keep_history", True):
                hist = [addr] + [h for h in self.cfg.get("history", []) if h != addr]
                self.cfg["history"] = hist[:10]
                self.addr["values"] = self.cfg["history"]
                self.save_cfg()
            if not ok:
                messagebox.showerror("Wi‑Fi", t("wifi.fail", a=addr, e=core.short(out)))
            self.refresh()
        self.task(work, done, busy=t("log.connect", a=addr))

    def go_wireless(self):
        """One click USB → Wi‑Fi: read the phone's IP, switch adbd to TCP/IP, connect, so the cable can come out."""
        s = self.need_serial()
        if not s:
            return
        if ":" in s:  # already a Wi‑Fi device
            messagebox.showinfo("Wi‑Fi", t("wifi.need_usb"))
            return

        def work():
            ok, res = core.go_wireless(s)
            self.result(t("log.wifi_switch"), ok, res)
            return ok, res

        def done(r):
            ok, res = r
            if ok:
                if self.cfg.get("keep_history", True):
                    self.cfg["history"] = [res] + [h for h in self.cfg.get("history", []) if h != res][:9]
                    self.addr["values"] = self.cfg["history"]
                    self.save_cfg()
                messagebox.showinfo("Wi‑Fi", t("wifi.switched", a=res))
            else:
                messagebox.showerror("Wi‑Fi", t("wifi.switch_fail", e=core.short(res)))
            self.refresh()
        self.task(work, done, busy=t("log.wifi_switch"))

    def pair(self):
        w, f = self.modal(t("pair"))
        ttk.Label(f, text=t("pair.help"), wraplength=380, justify="left").pack(anchor="w", pady=(0, 8))
        ttk.Label(f, text=t("pair.addr")).pack(anchor="w")
        a = ttk.Entry(f, width=28)
        a.pack(anchor="w", pady=(0, 6))
        ttk.Label(f, text=t("pair.code")).pack(anchor="w")
        c = ttk.Entry(f, width=12)
        c.pack(anchor="w", pady=(0, 8))
        a.focus_set()

        def go():
            addr, code = a.get().strip(), c.get().strip()
            w.destroy()

            def work():
                ok, out = core.pair(addr, code)
                self.result(t("log.pair", a=addr), ok, out)
                return ok, out

            def done(r):
                messagebox.showinfo("Wi‑Fi", t("pair.ok")) if r[0] else messagebox.showerror("Wi‑Fi", t("pair.fail", e=core.short(r[1])))
            self.task(work, done, busy=t("log.pair", a=addr))
        self.btn(f, t("pair"), go, "Accent.TButton").pack(anchor="e")
        c.bind("<Return>", lambda e: go())

    def restart_adb(self):
        def work():
            ok, out = core.restart_server()
            self.result(t("log.restart_adb"), ok, out)
        self.task(work, lambda r: self.refresh(), busy=t("log.restart_adb"))

    def disconnect(self):
        addr = self.addr.get().strip()

        def work():
            ok, out = core.disconnect(addr)
            self.result(t("log.disconnect", a=addr or t("wifi.all")), ok, out)
            return ok
        self.task(work, lambda ok: self.refresh(), busy=t("disconnect"))


    # --- theme and updates ---
    def apply_theme(self):
        """ttk styles and dropdown colors; plain tk widgets take self.c when built."""
        c = self.c = dict(THEMES["dark" if self.dark() else "light"], acc=self.cfg["accent"])
        acc, hover = c["acc"], blend(c["card"], c["acc"], 0.12)
        self.root.after_idle(dwm_titlebar, self.root, c, self.dark())  # after the window exists
        st = self.style
        ui.Card.colors = (c["bg"], c["card"], c["border"])
        st.configure(".", background=c["card"], foreground=c["fg"], fieldbackground=c["field"], bordercolor=c["border"],
                     lightcolor=c["card"], darkcolor=c["card"], troughcolor=c["bg"], selectbackground=acc,
                     selectforeground=WHITE, insertcolor=c["fg"], arrowcolor=c["fg"], focuscolor=acc)
        st.configure("Bg.TFrame", background=c["bg"])
        st.configure("BgDim.TLabel", background=c["bg"], foreground=c["dim"])
        st.configure("Bg.TLabel", background=c["bg"], foreground=c["fg"])
        st.configure("Card.TFrame", background=c["card"], relief="solid", borderwidth=1, bordercolor=c["border"],
                     lightcolor=c["border"], darkcolor=c["border"])
        st.configure("TButton", background=c["card"], foreground=acc, bordercolor=blend(c["card"], acc, 0.35),
                     lightcolor=c["card"], darkcolor=c["card"], padding=(8, 4), width=-6)  # clam default: 11-char minimum
        st.map("TButton", background=[("disabled", c["card"]), ("active", hover)],
               foreground=[("disabled", c["dim"])], bordercolor=[("disabled", c["border"])])
        st.configure("Accent.TButton", background=acc, foreground=WHITE, bordercolor=acc, lightcolor=acc, darkcolor=acc)
        st.map("Accent.TButton", background=[("disabled", c["border"]), ("active", blend(acc, "#000000", 0.15))],
               foreground=[("disabled", c["dim"])], lightcolor=[("active", blend(acc, "#000000", 0.15))],
               darkcolor=[("active", blend(acc, "#000000", 0.15))])
        st.configure("Danger.TButton", foreground=c["err"], bordercolor=blend(c["card"], c["err"], 0.45))
        st.map("Danger.TButton", background=[("disabled", c["card"]), ("active", c["errbg"])])
        st.configure("Icon.TButton", font=self.fonts["icon"], width=0, padding=(6, 3), foreground=c["fg"],
                     bordercolor=c["border"])
        st.configure("Sub.TButton", anchor="w", foreground=c["fg"], bordercolor=c["card"], padding=(10, 5))
        st.configure("SubSel.TButton", anchor="w", background=hover, foreground=acc, bordercolor=hover, padding=(10, 5))
        self.btnimgs = []  # PhotoImages of the rounded buttons (Tk drops unreferenced ones)
        card, errc, dark = c["card"], c["err"], blend(acc, "#000000", 0.15)
        for name, normal, active, off in (
                ("TButton", (card, blend(card, acc, .35)), (hover, blend(card, acc, .35)), (card, c["border"])),
                ("Accent.TButton", (acc, acc), (dark, dark), (c["border"], c["border"])),
                ("Danger.TButton", (card, blend(card, errc, .45)), (c["errbg"], blend(card, errc, .45)), (card, c["border"])),
                ("Icon.TButton", (card, c["border"]), (hover, c["border"]), (card, c["border"])),
                ("Sub.TButton", (card, card), (hover, hover), (card, card)),
                ("SubSel.TButton", (hover, hover), (hover, hover), (hover, hover))):
            ui.round_button(st, name, card, (normal, active, off), self.btnimgs)
        for name in ("Ok", "Warn", "Err", "Info"):  # status badges
            k = name.lower()
            st.configure(f"{name}.TLabel", background=c[k + "bg"], foreground=c[k], padding=(8, 2))
        st.configure("Dim.TLabel", foreground=c["dim"])
        st.configure("Ph.TLabel", foreground=c["dim"], background=c["field"])
        st.configure("Link.TLabel", foreground=acc)
        for w in ("TRadiobutton", "TCheckbutton"):
            st.configure(w, indicatorbackground=c["field"], indicatorforeground=c["fg"], upperbordercolor=c["dim"],
                         lowerbordercolor=c["dim"])
            st.map(w, background=[("active", c["card"])], indicatorbackground=[("selected", acc)],
                   indicatorforeground=[("selected", WHITE)])
        st.map("TCombobox", fieldbackground=[("readonly", c["field"])], foreground=[("readonly", c["fg"])],
               selectbackground=[("readonly", c["field"])], selectforeground=[("readonly", c["fg"])],
               background=[("readonly", c["card"])])
        st.configure("TNotebook", background=c["card"], bordercolor=c["border"])
        st.configure("TNotebook.Tab", background=c["card"], foreground=c["dim"], padding=(5, 5),  # 5 tabs in 700 px
                     bordercolor=c["border"])
        st.map("TNotebook.Tab", background=[("selected", c["card"])], foreground=[("selected", acc)],
               lightcolor=[("selected", acc)])
        st.configure("Treeview", background=c["card"], fieldbackground=c["card"], foreground=c["fg"],
                     rowheight=self.fonts["bold"].metrics("linespace") + 10, bordercolor=c["border"])
        st.configure("Apps.Treeview", font=self.fonts["tree"], rowheight=max(ICON + 16, self.fonts["tree"].metrics("linespace") + 16))
        st.configure("Treeview.Heading", background=c["head"], foreground=c["dim"], bordercolor=c["border"],
                     lightcolor=c["head"], darkcolor=c["head"], relief="flat")
        st.map("Treeview", background=[("selected", acc)], foreground=[("selected", WHITE)])
        st.map("Treeview.Heading", background=[("active", hover)])
        st.configure("Vertical.TScrollbar", background=c["border"], troughcolor=c["card"], bordercolor=c["card"],
                     lightcolor=c["border"], darkcolor=c["border"], arrowcolor=c["dim"])
        st.map("Vertical.TScrollbar", background=[("disabled", c["card"]), ("active", acc)],
               arrowcolor=[("disabled", c["border"])])
        st.configure("TProgressbar", background=acc, troughcolor=c["bg"])
        self.root.configure(bg=c["bg"])
        for opt, val in (("background", c["field"]), ("foreground", c["fg"]), ("selectBackground", acc),
                         ("selectForeground", WHITE)):  # dropdown lists of comboboxes built after this
            self.root.option_add("*TCombobox*Listbox." + opt, val)

    def save_cfg(self):
        try:
            with open(SETTINGS, "w", encoding="utf-8") as f:
                json.dump(self.cfg, f)
        except OSError as e:
            core.log(t("save.fail", e=e))

    def auto_update(self):
        r = core.check_update()
        if isinstance(r, tuple):  # silent unless there is something new
            self.later(self.offer_update, r)

    def manual_update(self):
        self.task(core.check_update, lambda r: self.offer_update(r) if isinstance(r, tuple) else (
            messagebox.showinfo if r == "latest" else messagebox.showwarning)(t("upd.title"), t("upd." + r, v=core.VERSION)),
            busy=t("upd.busy"))

    def offer_setup(self):
        self.cfg["parts_asked"] = core.VERSION  # ask once per version
        self.save_cfg()
        if messagebox.askyesno(t("parts.title"), t("parts.text", parts=", ".join(core.missing_parts()))):
            self.task(core.run_setup, lambda _: self.root.destroy(), busy=t("parts.busy"))

    def offer_update(self, r):
        ver, url = r
        if messagebox.askyesno(t("upd.offer.title"), t("upd.offer", new=ver, v=core.VERSION)):
            core.log(t("upd.log", v=ver))
            if getattr(sys, "frozen", False) and core.WIN and url.endswith(".exe"):
                self.bar.pack(side="bottom", fill="x", padx=12, before=self.status)
                self.task(lambda: self.delta_update(url), self.restart, busy=t("upd.download"))
            else:  # from source: the release page in the browser
                self.task(lambda: core.download_update(url), lambda quit_: quit_ and self.root.destroy(),
                          busy=t("upd.download"))

    def delta_update(self, url):
        """Worker thread: only the changed parts; whole exe the old way if the release has no manifest."""
        try:
            got, size = updater.update(url, sys.executable, os.path.join(core.data_dir(), "update-cache"),
                                       lambda d, n: self.later(self.bar.configure, {"value": d / max(n, 1)}))
        except urllib.error.HTTPError as e:
            if e.code != 404:
                raise
            core.log(t("upd.nomanifest"))
            return core.download_update(url) and "exit"
        except (OSError, http.client.HTTPException) as e:  # network gone mid-way; parts already saved stay
            raise RuntimeError(t("upd.net", e=e)) from e
        finally:
            self.later(self.bar.pack_forget)
        core.log(t("upd.got", got=got / 1e6, size=size / 1e6, saved=(size - got) / 1e6))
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
