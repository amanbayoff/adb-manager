"""GUI smoke tests with a fake adb. Skipped when there is no display (Linux: run under xvfb-run)."""
import http.client
import json
import os
import sys
import threading

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
REAL_THREAD = threading.Thread  # the fixture swaps threading.Thread for SyncThread
tk = pytest.importorskip("tkinter")
import adbcore as core  # noqa: E402
import app  # noqa: E402
import ui_console  # noqa: E402

PM = "-s S shell pm list packages"
TABLE = {
    "devices -l": (True, "List of devices attached\r\nS device usb:1 model:Pixel_7\r\n"),
    PM: (True, "package:com.user.app\r\npackage:com.android.systemui\r\npackage:com.vendor.bloat\r\n"),
    PM + " -u": (True, "package:com.user.app\npackage:com.android.systemui\npackage:com.vendor.bloat\npackage:com.gone"),
    PM + " -s -u": (True, "package:com.android.systemui\npackage:com.vendor.bloat\npackage:com.gone"),
    PM + " -d": (True, ""),
}


class SyncThread:  # run worker inline so the test is deterministic
    def __init__(self, target, daemon=None):
        self.target = target

    def start(self):
        self.target()


@pytest.fixture
def gui(monkeypatch, tmp_path):
    try:
        root = tk.Tk()
    except tk.TclError:
        pytest.skip("no display")
    calls, asks, infos = [], [], []

    def run(args, adb=None, timeout=120):
        calls.append(args)
        return TABLE.get(" ".join(args), (True, "Success"))
    monkeypatch.setattr(core, "run", run)
    monkeypatch.setattr(core, "find_adb", lambda base=None: "/fake/adb")
    monkeypatch.setattr(app.tools, "apk_copy", lambda s, p: (True, [], ""))  # the APK copy has its own tests
    monkeypatch.setattr(core, "check_update", lambda current=None: None)
    monkeypatch.setattr(core, "base_dir", lambda: str(tmp_path))
    monkeypatch.setattr(app, "SETTINGS", str(tmp_path / "settings.json"))
    monkeypatch.setattr(app.threading, "Thread", SyncThread)
    monkeypatch.setattr(app, "POLL", 0)  # no background timer in tests: poll() is called by hand
    answers = []
    monkeypatch.setattr(app.messagebox, "askyesno", lambda t, m, **k: asks.append(t) or answers.pop(0))
    monkeypatch.setattr(app.messagebox, "askyesnocancel", lambda t, m, **k: asks.append(t) or answers.pop(0))
    monkeypatch.setattr(app.messagebox, "showinfo", lambda *a, **k: infos.append(a))
    monkeypatch.setattr(app.messagebox, "showerror", lambda *a, **k: infos.append(("error",) + a))
    monkeypatch.setattr(app.messagebox, "showwarning", lambda *a, **k: infos.append(("warning",) + a))
    a = app.App(root)
    a.t = dict(root=root, calls=calls, asks=asks, infos=infos, answers=answers, tmp=tmp_path, table=dict(TABLE))
    monkeypatch.setattr(core, "run", lambda args, adb=None, timeout=120: calls.append(args) or a.t["table"].get(
        " ".join(args), (True, "Success")))
    pump(a)
    yield a
    root.destroy()
    app.i18n.LANG = "ru"  # a test that switched the language must not change the next ones


def pump(a):
    for _ in range(5):
        a.root.after(30)
        a.root.update()


def test_smoke_list_search_uninstall_theme(gui):
    t = gui.t
    assert gui.serial() == "S" and gui.status.cget("text") == "Подключено."
    assert gui.dev.get() == "Pixel 7 • S" and gui.state_lbl.cget("text") == "● Подключено · USB"
    assert gui.tree.set("com.user.app", "name") == "User" and gui.tree.set("com.user.app", "pkg") == "com.user.app"
    assert gui.tree.get_children() == ("com.user.app",)
    gui.kindv.set("all")
    gui.load()
    pump(gui)
    assert len(gui.tree.get_children()) == 4
    assert gui.tree.set("com.gone", "state") == "Удалено"
    assert "crit" in gui.tree.item("com.android.systemui", "tags")
    gui.q.set("VENDOR")
    assert gui.tree.get_children() == ("com.vendor.bloat",)

    # normal app: one confirmation, then pm uninstall --user 0, logged with result
    gui.tree.selection_set("com.vendor.bloat")
    t["answers"][:] = [True]
    gui.do("uninstall")
    pump(gui)
    assert len(t["asks"]) == 1 and not t["infos"]
    assert ["-s", "S", "shell", "pm", "uninstall", "-k", "--user", "0", "com.vendor.bloat"] in t["calls"]
    log = (t["tmp"] / "adb-manager.log").read_text(encoding="utf-8")
    assert "Удаление com.vendor.bloat: OK" in log and "успешно 1 из 1" in gui.logbox.get("1.0", "end")
    assert "Выполняется: Удаление…" in log and gui.status.cget("text") == "Подключено."

    # critical app: the first dialog is already the strong warning; "no" means nothing runs
    gui.q.set("")
    gui.tree.selection_set("com.android.systemui")
    pump(gui)  # the selected app's size is read now, not by the action
    t["asks"].clear()
    t["answers"][:] = [False]
    n = len(t["calls"])
    gui.do("disable")
    pump(gui)
    assert len(t["asks"]) == 1 and "ВНИМАНИЕ" in t["asks"][0] and len(t["calls"]) == n

    # restore never asks
    t["asks"].clear()
    gui.tree.selection_set("com.gone")
    gui.do("restore")
    pump(gui)
    assert not t["asks"] and ["-s", "S", "shell", "cmd", "package", "install-existing", "com.gone"] in t["calls"]

    assert gui.logbox.cget("bg") == app.THEMES["light"]["field"]  # system theme; not Windows: light
    gui.var["theme"].set("dark")
    gui.save_settings()
    assert json.load(open(app.SETTINGS))["theme"] == "dark"
    assert gui.logbox.cget("bg") == app.THEMES["dark"]["field"]  # rebuilt with the new colors
    assert gui.style.lookup("Treeview", "background") == app.THEMES["dark"]["card"]
    assert str(gui.btns[0].instate(["!disabled"]))


def test_theme_reaches_open_dropdown(gui):
    gui.var["theme"].set("dark")
    gui.save_settings()
    lb = gui.root.tk.eval(f"ttk::combobox::PopdownWindow {gui.dev}") + ".f.l"
    assert gui.root.tk.call(lb, "cget", "-background") == app.THEMES["dark"]["field"]


@pytest.mark.parametrize("content", ["{broken", "[]", '"dark"'])
def test_bad_settings_file(gui, content):
    with open(app.SETTINGS, "w", encoding="utf-8") as f:
        f.write(content)
    top = tk.Toplevel(gui.root)
    a = app.App(top)  # must not crash
    assert isinstance(a.cfg, dict) and a.style.lookup("Treeview", "background") == app.THEMES["light"]["card"]


def test_buttons_stay_disabled_while_another_task_runs(gui):
    pending = []
    gui.task(lambda: None)  # finishes at once (SyncThread)
    app.threading.Thread = lambda target, daemon=None: type("T", (), {"start": lambda s: pending.append(target)})()
    gui.task(lambda: None)
    gui.task(lambda: None)
    pending.pop()()
    pump(gui)
    assert gui.btns[0].instate(["disabled"])
    pending.pop()()
    pump(gui)
    assert gui.btns[0].instate(["!disabled"])


def test_stale_package_list_dropped(gui):
    pending = []
    app.threading.Thread = lambda target, daemon=None: type("T", (), {"start": lambda s: pending.append(target)})()
    gui.kindv.set("all")
    gui.load()
    gui.kindv.set("user")  # user switched back before "Все" arrived
    pending.pop()()
    pump(gui)
    assert gui.tree.get_children() == ("com.user.app",)  # old list stays until the right one arrives


def test_action_without_device_explains(gui):
    gui.devs = []
    gui.dev.set("")
    gui.do("uninstall")
    assert gui.t["infos"][-1][1] == app.t("hint.none")


def test_worker_error_logged_and_buttons_back(gui):
    def boom():
        raise RuntimeError("adb exploded")
    gui.task(boom, lambda r: pytest.fail("done must not run"))
    pump(gui)
    assert "Ошибка: adb exploded" in gui.logbox.get("1.0", "end")
    assert gui.status.cget("text") == "Ошибка: adb exploded"
    assert gui.btns[0].instate(["!disabled"])


def test_real_thread_under_mainloop(gui, monkeypatch):
    monkeypatch.setattr(app.threading, "Thread", __import__("threading").Thread)
    gui.root.after(10, gui.refresh)
    gui.root.after(1500, gui.root.quit)
    gui.root.mainloop()
    assert gui.tree.get_children() == ("com.user.app",) and gui.busy == 0


def ask_log(monkeypatch, answer=True):
    seen = []
    monkeypatch.setattr(app.messagebox, "askyesno", lambda t, m, **k: seen.append((t, m, k)) or answer)
    return seen


def test_normal_app_uninstalled_fully(gui):
    gui.tree.selection_set("com.user.app")
    gui.t["answers"][:] = [True]
    gui.do("uninstall")
    pump(gui)
    assert ["-s", "S", "shell", "pm", "uninstall", "com.user.app"] in gui.t["calls"]


def test_confirm_wording(gui, monkeypatch):
    seen = ask_log(monkeypatch, False)
    gui.tree.selection_set("com.user.app")
    gui.do("uninstall")
    gui.do("disable")
    (t1, m1, _), (t2, m2, _) = seen
    assert "для пользователя" not in m1 + m2
    assert m1.startswith("Удалить выбранные приложения (1)?") and "полностью" in m1 and "«Восстановить»" not in m1 and "«Включить»" not in m1
    assert m2.startswith("Отключить выбранные приложения (1)?") and "«Включить»" in m2 and "Восстановить" not in m2
    seen.clear()
    gui.kindv.set("all")
    gui.load()
    pump(gui)
    gui.tree.selection_set(["com.user.app", "com.android.systemui"])
    gui.do("uninstall")
    assert len(seen) == 1 and seen[0][2] == {"icon": "warning", "default": "no"}
    assert "Системный интерфейс (com.android.systemui)  ← ВАЖНОЕ" in seen[0][1] and "(2)" in seen[0][1]
    assert "\nUser (com.user.app)\n" in seen[0][1]  # the normal one is named too, unmarked


def test_action_failure_dialog_and_device_gone(gui, monkeypatch):
    ask_log(monkeypatch)
    t = gui.t
    t["table"]["-s S shell pm uninstall com.user.app"] = (True, "Failure [DELETE_FAILED_USER_RESTRICTED]")
    gui.tree.selection_set("com.user.app")
    gui.do("uninstall")
    pump(gui)
    kind, title, msg = t["infos"][-1]
    assert kind == "error" and "DELETE_FAILED_USER_RESTRICTED" in msg and "Не удалось: 1." in msg
    assert "ОШИБКА: Failure [DELETE_FAILED_USER_RESTRICTED]" in gui.logbox.get("1.0", "end")
    # phone unplugged: error dialog, then the device list is refreshed
    t["table"]["-s S shell pm uninstall com.user.app"] = (False, "adb: device 'S' not found")
    t["table"]["devices -l"] = (True, "List of devices attached\n\n")
    gui.tree.selection_set("com.user.app")
    gui.do("uninstall")
    pump(gui)
    assert t["infos"][-1][0] == "error" and gui.status.cget("text") == app.t("hint.none")
    assert not any(c[-3:] == ["pm", "list", "packages"] for c in t["calls"][-3:])  # no futile reload
    assert gui.dev.get() == "" and not gui.tree.get_children()


def test_adb_server_error_shown(gui):
    gui.t["table"]["devices -l"] = (False, "error: could not install *smartsocket* listener: cannot bind")
    gui.refresh()
    pump(gui)
    assert gui.status.cget("text").startswith("Ошибка adb: error: could not install")
    assert "Перезапустите программу" in gui.status.cget("text")
    assert gui.dev.get() == "" and not gui.devs and not gui.tree.get_children() and gui.serial() is None


def test_device_labels_russian(gui):
    gui.show_devices([("S", "device", "Pixel 7"), ("X9", "unauthorized", ""), ("Y", "offline", "")])
    assert list(gui.dev["values"]) == ["Pixel 7 • S", "X9", "Y"]
    gui.dev.current(1)
    gui.on_device()
    assert gui.state_lbl.cget("text") == "● Нет разрешения · USB"
    gui.show_devices([("192.168.1.5:5555", "device", "Pixel 7"), ("adb-X._adb-tls-connect._tcp", "device", "")])
    assert gui.state_lbl.cget("text") == "● Подключено · Wi‑Fi"
    gui.dev.current(1)
    gui.on_device()
    assert gui.state_lbl.cget("text") == "● Подключено · Wi‑Fi"


def test_selection_and_scroll_kept_after_reload(gui):
    gui.pkgs = [{"name": f"com.p{i:03}", "system": False, "disabled": False, "removed": False} for i in range(200)]
    gui.fill()
    gui.root.update()
    gui.tree.selection_set(["com.p150", "com.p151"])
    gui.tree.yview_moveto(0.7)
    top = gui.tree.yview()[0]
    gui.fill()
    assert gui.tree.selection() == ("com.p150", "com.p151") and abs(gui.tree.yview()[0] - top) < 0.01


def test_install_multiple_split(gui, monkeypatch):
    t = gui.t
    monkeypatch.setattr(app.filedialog, "askopenfilenames", lambda **k: ("/x/Мои файлы/base.apk", "/x/split_a.apk"))
    t["answers"][:] = [True]
    gui.install()
    pump(gui)
    assert ["-s", "S", "install-multiple", "-r", "/x/Мои файлы/base.apk", "/x/split_a.apk"] in t["calls"]
    assert not t["infos"]  # one app: no per-file report
    n = len(t["calls"])
    t["answers"][:] = [None]  # cancel: nothing is installed
    gui.install()
    pump(gui)
    assert not [c for c in t["calls"][n:] if "install" in c or "install-multiple" in c]


def test_install_separate_apps_progress_and_report(gui, monkeypatch):
    t = gui.t
    monkeypatch.setattr(app.filedialog, "askopenfilenames", lambda **k: ("/x/a.apk", "/x/b.apk", "/x/c.apk"))
    t["table"]["-s S install -r /x/b.apk"] = (False, "adb: failed to install /x/b.apk: Failure [INSTALL_FAILED_OLDER_SDK]")
    shown = []
    monkeypatch.setattr(gui.status, "config", lambda *a, **k: shown.append(a[0]["text"] if a else k.get("text")))
    t["answers"][:] = [False]
    gui.install()
    pump(gui)
    order = [c[-1] for c in t["calls"] if c[2:3] == ["install"]]
    assert order == ["/x/a.apk", "/x/b.apk", "/x/c.apk"]  # one after another
    assert "Установка APK 2/3: b.apk" in shown
    kind, title, msg = t["infos"][-1]
    assert kind == "error" and "Установлено 2 из 3." in msg
    assert "✓ a.apk" in msg and "✓ c.apk" in msg and "✗ b.apk: " in msg and "INSTALL_FAILED_OLDER_SDK" in msg
    assert len(t["infos"]) == 1  # not a second error box from report()


def test_backup_reports_split_files(gui, monkeypatch, tmp_path):
    monkeypatch.setattr(app.filedialog, "askdirectory", lambda **k: str(tmp_path))
    gui.t["table"]["-s S shell pm path com.user.app"] = (True, "package:/data/app/u/base.apk\npackage:/data/app/u/split_config.ru.apk")
    gui.tree.selection_set("com.user.app")
    gui.backup()
    pump(gui)
    msg = gui.t["infos"][-1][1]
    assert "Сохранено файлов: 2." in msg and "com.user.app" in msg and "Установить APK" in msg


@pytest.mark.parametrize("res,kind,text", [("latest", None, "последняя версия"),
                                           ("offline", "warning", "Нет соединения"),
                                           ("error", "warning", "ошибка сервера")])
def test_manual_update_messages(gui, monkeypatch, res, kind, text):
    monkeypatch.setattr(core, "check_update", lambda current=None: res)
    gui.manual_update()
    pump(gui)
    last = gui.t["infos"][-1]
    assert text in last[-1] and (last[0] == kind if kind else last[0] == "Обновления")


def test_auto_update_silent(gui, monkeypatch):
    for r in ("latest", "offline", "error"):
        monkeypatch.setattr(core, "check_update", lambda current=None: r)
        gui.auto_update()
        pump(gui)
    assert not gui.t["infos"]


def test_dark_scrollbars(gui):
    gui.cfg["theme"] = "dark"
    gui.apply_theme()
    d = app.THEMES["dark"]
    assert gui.style.lookup("Vertical.TScrollbar", "background") == d["border"]
    assert gui.style.lookup("Vertical.TScrollbar", "background", ["disabled"]) == d["card"]


def walk(w):
    return [w] + [d for c in w.winfo_children() for d in walk(c)]


@pytest.mark.parametrize("lang", ["ru", "uz"])
@pytest.mark.parametrize("font", ["default", "max"])
@pytest.mark.parametrize("theme", ["dark", "light"])
@pytest.mark.parametrize("size", ["920x640", "700x480"])
def test_everything_fits(gui, size, theme, font, lang):
    gui.cfg.update(theme=theme, lang=lang)
    gui.cfg["font_size"] = app.LIMITS["font_size"][1] if font == "max" else app.DEFAULTS["font_size"]
    gui.apply_settings()
    gui.rebuild()
    gui.status.config(text=app.t("hint.unauthorized"))
    gui.root.geometry(size)
    r = gui.root
    for page in app.SECTIONS:  # every section, its buttons mapped, not squeezed, inside the window
        for sub in (app.SUBS if page == "settings" else [None]):
            gui.show(page)
            if sub:
                gui.show_sub(sub)
            pump(gui)
            checks = [w for w in walk(gui.pages[page]) if w.winfo_class() in ("TCheckbutton", "TRadiobutton", "TLabel")]
            nav = [w for ws in gui.nav.values() for w in ws]
            shown = [w for w in gui.btns + list(gui.tabs.values()) + nav + [gui.count, gui.status, gui.state_lbl] + checks if w.winfo_ismapped()]
            assert shown and all(w.winfo_ismapped() for w in nav)
            for b in shown:
                assert b.winfo_width() >= b.winfo_reqwidth() and b.winfo_height() >= b.winfo_reqheight(), b.cget("text")
                assert b.winfo_rootx() + b.winfo_width() <= r.winfo_rootx() + r.winfo_width(), b.cget("text")
                if page != "overview":  # the overview scrolls vertically
                    assert b.winfo_rooty() + b.winfo_height() <= r.winfo_rooty() + r.winfo_height(), b.cget("text")
            if page == "overview":
                assert gui.recent.winfo_height() > 40
    gui.show("apps")
    pump(gui)
    assert gui.tree.winfo_height() > 60


def test_wifi_connect_history(gui):
    t = gui.t
    t["table"]["connect 1.2.3.4:5555"] = (True, "connected to 1.2.3.4:5555")
    gui.addr.set("1.2.3.4")
    gui.connect()
    pump(gui)
    i = t["calls"].index(["connect", "1.2.3.4:5555"])
    assert ["devices", "-l"] in t["calls"][i:]  # device list refreshed after connect
    assert json.load(open(app.SETTINGS))["history"] == ["1.2.3.4"] and list(gui.addr["values"]) == ["1.2.3.4"]
    gui.addr.set("9.9.9.9")  # failure: error shown, not added
    gui.connect()
    pump(gui)
    assert t["infos"][-1][0] == "error" and gui.cfg["history"] == ["1.2.3.4"]
    gui.var["keep_history"].set(False)
    gui.save_settings()
    gui.addr.set("1.2.3.4")
    gui.cfg["history"] = []
    gui.connect()
    pump(gui)
    assert gui.cfg["history"] == []  # history off
    gui.cfg["history"] = ["x"]
    gui.clear_history()
    assert json.load(open(app.SETTINGS))["history"] == [] and not gui.addr["values"]
    gui.addr.set("1.2.3.4")
    gui.disconnect()
    pump(gui)
    assert ["disconnect", "1.2.3.4:5555"] in t["calls"]


def test_go_wireless_one_click(gui, monkeypatch):
    t = gui.t
    monkeypatch.setattr(core.time, "sleep", lambda *a: None)  # adbd restart wait: skip it in the test
    t["table"]["-s S shell ip -f inet addr show wlan0"] = (True, "inet 192.168.1.9/24 scope global wlan0")
    t["table"]["connect 192.168.1.9:5555"] = (True, "connected to 192.168.1.9:5555")
    gui.go_wireless()
    pump(gui)
    assert ["-s", "S", "tcpip", "5555"] in t["calls"] and ["connect", "192.168.1.9:5555"] in t["calls"]
    assert gui.cfg["history"][0] == "192.168.1.9:5555"  # added to the Wi‑Fi history
    assert "192.168.1.9:5555" in t["infos"][-1][1]  # success message names the address


def test_mirror_settings_saved_and_passed_to_scrcpy(gui, monkeypatch):
    gui.show("mirror")
    pump(gui)
    gui.scrcpy_settings()  # opens the side panel with the controls
    pump(gui)
    assert "scrcpy_size" in gui.scr_vars
    gui._set_scr("scrcpy_size", "1280")
    gui._set_scr("scrcpy_off", True)
    assert gui.cfg["scrcpy_size"] == 1280 and gui.cfg["scrcpy_off"] is True
    assert json.load(open(app.SETTINGS))["scrcpy_size"] == 1280  # persisted
    gui._set_scr("scrcpy_size", "Авто")  # "Авто" / non-number -> 0 (scrcpy default)
    assert gui.cfg["scrcpy_size"] == 0
    seen = {}
    monkeypatch.setattr(core, "scrcpy", lambda s, opts=None: seen.update(s=s, opts=opts))
    gui._set_scr("scrcpy_fps", "60")
    gui.scrcpy()
    assert seen["opts"]["scrcpy_fps"] == 60 and seen["opts"]["scrcpy_off"] is True


def test_nav_switches_sections(gui):
    gui.nav["mirror"][2].event_generate("<Button-1>")  # click on the text
    pump(gui)
    assert gui.page == "mirror" and not gui.tree.winfo_ismapped() and gui.nav["mirror"][0].cget("bg") == gui.c["acc"]
    gui.show("apps")
    pump(gui)
    assert gui.tree.winfo_ismapped() and gui.nav["mirror"][0].cget("bg") == gui.c["side"]


def test_sidebar_and_columns_not_clipped_at_min_size(gui):
    from tkinter import font
    gui.root.geometry("700x480")
    gui.show("apps")
    pump(gui)
    f = font.nametofont("TkDefaultFont")
    todo = [gui.side]
    while todo:  # every sidebar widget: full width, button text fully visible
        w = todo.pop()
        todo += w.winfo_children()
        assert w.winfo_width() >= w.winfo_reqwidth(), w
        if w.winfo_class() in ("TButton", "Label"):
            assert w.winfo_width() >= f.measure(w.cget("text")) + (8 if w.winfo_class() == "TButton" else 0), w.cget("text")
    cols = sum(gui.tree.column(c, "width") for c in gui.tree["displaycolumns"]) + gui.tree.column("#0", "width")
    assert cols <= gui.tree.winfo_width() + 2, "last column («Состояние») cut off"


def test_checkbutton_accent_and_settings_save_error_logged(gui):
    assert gui.style.lookup("TCheckbutton", "indicatorbackground", ["selected"]) == app.ACCENTS[0]
    os.remove(app.SETTINGS) if os.path.exists(app.SETTINGS) else None
    os.mkdir(app.SETTINGS)  # cannot be written
    gui.var["quiet"].set(True)
    gui.save_settings()
    pump(gui)
    assert "Не удалось сохранить настройки" in gui.logbox.get("1.0", "end")


def test_state_colors_and_light_contrast(gui):
    assert gui.state_lbl.cget("style") == "Ok.TLabel"
    gui.show_devices([("X9", "unauthorized", "")])
    assert gui.state_lbl.cget("style") == "Warn.TLabel"
    gui.show_devices([])
    assert gui.state_lbl.cget("style") == "Err.TLabel" and gui.adb_lbl.cget("text") == "● Готов к подключению"
    gui.cfg["accent"] = app.ACCENTS[3]
    gui.apply_theme()
    assert gui.style.lookup("Link.TLabel", "foreground") == app.ACCENTS[3]


def test_tools_info(gui):
    t = gui.t
    t["table"]["-s S shell getprop"] = (True, "[ro.product.model]: [Pixel 7]\n")
    gui.show("tools")
    gui.load_info()  # the overview (start page) already loaded it with the default table
    pump(gui)
    assert "Модель: Pixel 7" in gui.info.cget("text")
    assert not [c for c in t["calls"] if "wm" in c]  # screen size is gone


def test_overview_battery_details_window(gui):
    gui.t["table"]["-s S shell " + core.BAT_CMD] = (True, "level: 83\n  technology: Li-ion\n  voltage: 4217\n  temperature: 307\n"
                                                    "===\ncycle_count=247\nfirst_use_date=20260212")
    gui.battery_info()
    pump(gui)
    assert gui.panel is not None and gui.panel.title() == "Батарея: подробно"
    win = gui.panel._body
    text = " ".join(w.cget("text") for w in walk(win) if w.winfo_class() == "TLabel")
    assert "247" in text and "4,217 V" in text and "30,7 °C" in text and "12.02.2026" in text
    assert "Неизвестно" in text  # what the fake phone does not give


def test_overview_reboot_opens_menu_under_button(gui, monkeypatch):
    t = gui.t
    seen = []
    monkeypatch.setattr(tk.Menu, "tk_popup", lambda self, x, y: seen.append((x, y)))
    t["answers"][:] = [True]
    tops = lambda: [w for w in gui.root.winfo_children() if isinstance(w, tk.Toplevel)]
    before = len(tops())
    gui.reboot_menu()
    b = gui.reboot_btn
    assert seen == [(b.winfo_rootx(), b.winfo_rooty() + b.winfo_height())]  # under the button, no extra window
    assert len(tops()) == before
    m = gui.reboot_popup
    assert [m.entrycget(i, "label") for i in range(3)] == ["Обычная", "Recovery", "Bootloader"]
    m.invoke(1)  # asks, then reboots into recovery
    pump(gui)
    assert ["-s", "S", "reboot", "recovery"] in t["calls"]


def test_tools_reboot_confirm_and_keys(gui):
    t = gui.t
    t["answers"][:] = [False, True]
    gui.reboot("bootloader", "Bootloader")
    assert ["-s", "S", "reboot", "bootloader"] not in t["calls"] and "Перезагрузка" in t["asks"]
    gui.reboot("bootloader", "Bootloader")
    pump(gui)
    i = t["calls"].index(["-s", "S", "reboot", "bootloader"])
    assert ["devices", "-l"] in t["calls"][i:]  # device list refreshed after reboot
    gui.key(24, "Звук +")
    pump(gui)
    assert ["-s", "S", "shell", "input", "keyevent", "24"] in t["calls"]
    t["table"]["-s S shell input keyevent 26"] = (True, "Exception occurred")
    gui.key(26, "Питание")
    pump(gui)
    assert t["infos"][-1][0] == "error" and "ОШИБКА" in gui.logbox.get("1.0", "end")


def test_tools_screenshot_record_scrcpy(gui, monkeypatch, tmp_path):
    t = gui.t
    dest = str(tmp_path / "s.png")
    monkeypatch.setattr(app.filedialog, "asksaveasfilename", lambda **k: dest)
    gui.screenshot()
    pump(gui)
    assert ["-s", "S", "pull", "/sdcard/adbm_screen.png", dest] in t["calls"]
    started, stopped = [], []
    monkeypatch.setattr(core, "record_start", lambda s: started.append(s) or "proc")
    monkeypatch.setattr(core, "record_stop", lambda s, p, d: stopped.append((s, p, d)) or (True, ""))
    gui.record()
    assert started == ["S"] and gui.rec_btn.cget("text") == "Остановить запись"
    gui.record()
    pump(gui)
    assert stopped == [("S", "proc", dest)] and gui.rec_btn.cget("text") == "Начать запись"
    assert gui.scr_btn.instate(["disabled"]) and "scrcpy" in gui.scr_note.cget("text")  # not installed here
    gui.task(lambda: None)
    pump(gui)
    assert gui.scr_btn.instate(["disabled"])  # task() must not re-enable it


def test_record_cancel_save_runs_as_task(gui, monkeypatch):
    # cancelled save: stop as a task (buttons off until rm is done), no pull to os.devnull
    t = gui.t
    monkeypatch.setattr(app.filedialog, "asksaveasfilename", lambda **k: "")
    stopped = []
    monkeypatch.setattr(core, "record_start", lambda s: "proc")
    monkeypatch.setattr(core, "record_stop", lambda s, p, d: stopped.append(d) or (True, ""))
    gui.record()
    gui.record()
    pump(gui)
    assert stopped == [None] and "Запись экрана: OK" in gui.logbox.get("1.0", "end")


def test_tools_info_follows_device_change(gui):
    t = gui.t
    t["table"]["devices -l"] = (True, "List of devices attached\nS device model:A\nT device model:B\n")
    t["table"]["-s T shell getprop"] = (True, "[ro.product.model]: [Phone B]\n")
    gui.refresh()
    pump(gui)
    gui.show("tools")
    pump(gui)
    gui.dev.current(1)
    gui.on_device()
    pump(gui)
    assert "Phone B" in gui.info.cget("text")


def test_tools_device_gone_and_stale_info(gui):
    t = gui.t
    t["table"]["-s S shell getprop"] = (True, "[ro.product.model]: [Pixel 7]\n")
    gui.show("tools")
    gui.load_info()
    pump(gui)
    assert "Pixel 7" in gui.info.cget("text")
    t["table"]["-s S shell input keyevent 26"] = (False, "adb: device 'S' not found")
    t["table"]["devices -l"] = (True, "List of devices attached\n")
    gui.key(26, "Питание")
    pump(gui)
    assert "Телефон не отвечает" in t["infos"][-1][2] and gui.serial() is None
    assert gui.info.cget("text") == "Нет данных." and gui.state_lbl.cget("text") == "● Нет устройства"


def test_console_shell_quick_find_copy(gui):
    t = gui.t
    gui.show("tools")
    t["table"]["-s S shell dumpsys battery"] = (True, "level: 87\nAC powered: false")
    gui.cmd.insert(0, "dumpsys battery")
    gui.run_cmd()
    pump(gui)
    out = gui.out.get("1.0", "end")
    assert "$ dumpsys battery" in out and "level: 87" in out
    assert "Консоль (shell): dumpsys battery" in gui.logbox.get("1.0", "end")
    gui.cmd.delete(0, "end")
    gui.cmd.insert(0, "uptime")
    gui.add_quick()  # current command saved once
    gui.add_quick()
    assert json.load(open(app.SETTINGS))["quick"].count("uptime") == 1
    gui.quick.selection_set(0)
    gui.del_quick()
    assert gui.cfg["quick"][0] != app.QUICK[0]
    gui.quick.selection_set(0)
    gui.pick_quick()
    assert gui.cmd.get() == gui.cfg["quick"][0]
    gui.find_q.insert(0, "LEVEL")
    gui.find()
    assert gui.out.get(*gui.out.tag_ranges("found")) == "level"
    gui.copy_out()
    assert "level: 87" in gui.root.clipboard_get()
    gui.clear_out()
    assert gui.out.get("1.0", "end").strip() == ""


def test_console_fastboot_danger_confirm(gui, monkeypatch):
    t = gui.t
    ran = []
    monkeypatch.setattr(core, "fastboot", lambda cmd: ran.append(cmd) or (True, "OKAY"))
    gui.mode.set("fastboot")
    gui.set_mode()
    t["answers"][:] = [False]
    gui.cmd.insert(0, "flash boot boot.img")
    gui.run_cmd()
    pump(gui)
    assert not ran and t["asks"] == ["Fastboot"]
    gui.cmd.delete(0, "end")
    gui.cmd.insert(0, "devices")
    gui.run_cmd()  # harmless: no question
    pump(gui)
    assert ran == ["devices"] and len(t["asks"]) == 1


def test_console_logcat_stream_and_trim(gui, monkeypatch):
    class P:
        def __init__(self):
            self.stdout, self.killed = iter(["line1\n", "line2\n"]), False

        def kill(self):
            self.killed = True
    proc = P()
    monkeypatch.setattr(core, "logcat", lambda s, a: proc)
    gui.mode.set("logcat")
    gui.set_mode()
    assert gui.run_btn.cget("text") == "Старт"
    gui.run_cmd()  # SyncThread: reads all lines, then the stream ends by itself
    pump(gui)
    out = gui.out.get("1.0", "end")
    assert "line1" in out and "line2" in out and "LogCat остановлен" in out and gui.logproc is None
    gui.logproc = proc
    gui.run_cmd()  # running: the button stops it
    assert proc.killed and gui.logproc is None
    monkeypatch.setattr(ui_console, "MAX_LINES", 10)
    for i in range(30):
        gui.write_out(f"x{i}")
    assert int(gui.out.index("end-1c").split(".")[0]) <= 11 and "x29" in gui.out.get("1.0", "end")


def test_close_stops_logcat_and_recording(gui):
    killed = []
    gui.logproc = type("P", (), {"kill": lambda s: killed.append("logcat")})()
    gui.rec = ("S", type("P", (), {"kill": lambda s: killed.append("rec")})())
    root = gui.root
    gui.root = type("R", (), {"destroy": lambda s: killed.append("destroy")})()  # keep the fixture's window
    gui.close()
    gui.root = root
    assert killed == ["logcat", "rec", "destroy"]


def test_console_fastboot_danger_after_options(gui, monkeypatch):
    ran = []
    monkeypatch.setattr(core, "fastboot", lambda cmd: ran.append(cmd) or (True, "OKAY"))
    gui.mode.set("fastboot")
    for cmd in ("-s ABC flash boot boot.img", "--slot all erase userdata", "-w", "update img.zip"):
        gui.t["answers"][:] = [False]
        gui.cmd.delete(0, "end")
        gui.cmd.insert(0, cmd)
        gui.run_cmd()
        pump(gui)
    assert not ran and len(gui.t["asks"]) == 4


def test_console_output_read_only(gui):
    gui.clear_out()
    gui.write_out("hello")
    gui.root.clipboard_clear()
    gui.root.clipboard_append("PASTED")
    gui.show("tools")
    gui.out.master.master.master.select(1)  # the Terminal tab
    gui.out.focus_force()
    gui.root.update()
    for key in ("<Control-v>", "<Control-x>", "<Control-h>", "<Control-d>", "<Shift-Insert>", "<Key-a>"):
        gui.out.event_generate(key)
        gui.root.update()
    assert gui.out.get("1.0", "end-1c") == "hello\n"
    assert gui.out_key(type("E", (), {"state": 4, "keysym": "c"})()) is None  # Ctrl+C still copies
    assert gui.out_key(type("E", (), {"state": 4, "keysym": "Cyrillic_es"})()) is None  # Russian layout


def test_console_bad_quick_in_settings(gui):
    for bad in (5, "abc", {"a": 1}, [1, None]):
        with open(app.SETTINGS, "w") as f:
            json.dump({"quick": bad}, f)
        top = tk.Toplevel(gui.root)
        a = app.App(top)
        assert a.quick.get(0, "end") == tuple(app.QUICK)
        top.destroy()


def test_console_logcat_batched_and_device_switch(gui, monkeypatch):
    class P:
        def __init__(self, n):
            self.stdout, self.killed = iter([f"l{i}\n" for i in range(n)]), False

        def kill(self):
            self.killed = True
    proc = P(2000)
    monkeypatch.setattr(core, "logcat", lambda s, a: proc)
    writes = []
    real = gui.write_out
    monkeypatch.setattr(gui, "write_out", lambda t: writes.append(t) or real(t))
    gui.mode.set("logcat")
    gui.run_cmd()
    pump(gui)
    assert len(writes) < 10 and "l1999" in gui.out.get("1.0", "end") and gui.logproc is None
    # running logcat of phone S; the user picks no / another device: it stops
    gui.logproc = proc = P(0)
    gui.show_devices([("T", "device", "")])
    assert proc.killed and gui.logproc is None


def test_console_timeout_message_and_scroll_kept(gui):
    t = gui.t
    t["table"]["-s S shell top"] = (False, "Command '['adb', 'shell', 'top']' timed out after 60 seconds")
    gui.cmd.insert(0, "top")
    gui.run_cmd()
    pump(gui)
    out = gui.out.get("1.0", "end")
    assert "не завершилась за отведённое время" in out and "timed out" not in out
    assert "Выполняется: top" in (t["tmp"] / "adb-manager.log").read_text(encoding="utf-8")
    for i in range(200):
        gui.write_out(f"x{i}")
    pump(gui)
    gui.out.yview_moveto(0)
    gui.write_out("new")
    pump(gui)
    assert gui.out.yview()[0] == 0  # reading old lines: no jump to the end


def test_settings_quiet_mode_still_warns_on_critical(gui):
    t = gui.t
    gui.var["quiet"].set(True)
    gui.save_settings()
    gui.kindv.set("all")
    gui.load()
    pump(gui)
    gui.tree.selection_set("com.vendor.bloat")
    gui.do("uninstall")
    pump(gui)
    assert not t["asks"] and ["-s", "S", "shell", "pm", "uninstall", "-k", "--user", "0", "com.vendor.bloat"] in t["calls"]
    gui.tree.selection_set("com.android.systemui")
    t["answers"][:] = [False]
    gui.do("disable")
    assert "ВНИМАНИЕ" in t["asks"][0]


def test_settings_font_alpha_adb_reset(gui, monkeypatch):
    t = gui.t
    gui.var["font_size"].set(12)
    gui.var["alpha"].set(80)
    monkeypatch.setattr(app.shutil, "which", lambda n: "/usr/bin/adb")
    gui.var["adb"].set("path")
    gui.save_settings()
    pump(gui)
    assert app.tkfont.nametofont("TkDefaultFont").cget("size") == 12
    assert core.ADB == "/usr/bin/adb" and "adb: /usr/bin/adb" in gui.logbox.get("1.0", "end")
    saved = json.load(open(app.SETTINGS))
    assert saved["font_size"] == 12 and saved["alpha"] == 80 and saved["adb"] == "path"
    t["answers"][:] = [True]
    gui.cfg["history"] = ["1.2.3.4"]
    gui.reset_settings()
    saved = json.load(open(app.SETTINGS))
    assert all(saved[k] == v for k, v in app.DEFAULTS.items()) and saved["history"] == ["1.2.3.4"]
    assert core.ADB == "/fake/adb"


def test_settings_kill_adb_on_close_and_no_auto_update(gui, monkeypatch):
    t = gui.t
    gui.var["kill_adb"].set(True)
    gui.save_settings()
    root = gui.root
    gui.root = type("R", (), {"destroy": lambda s: t["calls"].append("destroy")})()
    gui.close()
    gui.root = root
    assert t["calls"][-2:] == ["destroy", ["kill-server"]]  # window closes first, a slow adb cannot freeze it
    gui.var["auto_update"].set(False)
    gui.save_settings()
    checked = []
    monkeypatch.setattr(app.App, "auto_update", lambda self: checked.append(1))
    app.App(tk.Toplevel(root))
    assert not checked


@pytest.mark.parametrize("old,theme", [({"theme": "light"}, "light"), ({"theme": "dark"}, "dark"), ({}, "system"),
                                       ({"dark": True}, "dark"), ({"dark": False}, "light"),
                                       ({"theme": "light", "dark": True}, "dark"),  # 1.0.x -> 1.1.0 -> now
                                       ({"font_size": "big", "dark": "yes", "lang": "en", "accent": 5}, "system")])
def test_settings_from_old_or_broken_file(gui, old, theme):
    with open(app.SETTINGS, "w", encoding="utf-8") as f:
        json.dump(old, f)
    a = app.App(tk.Toplevel(gui.root))  # must not crash; 1.0.x "theme" and 1.1.0 "dark" kept
    assert a.cfg["theme"] == a.var["theme"].get() == theme and a.cfg["font_size"] == app.DEFAULTS["font_size"]
    assert a.cfg["lang"] == "ru" and a.cfg["accent"] == app.ACCENTS[0]


def test_settings_out_of_range_clamped(gui):
    with open(app.SETTINGS, "w", encoding="utf-8") as f:
        json.dump({"alpha": 0, "font_size": 40}, f)  # alpha 0: invisible window nobody can fix from the UI
    a = app.App(tk.Toplevel(gui.root))
    assert a.cfg["alpha"] == 50 and a.cfg["font_size"] == app.LIMITS["font_size"][1]


def test_settings_path_adb_missing_falls_back(gui, monkeypatch):
    monkeypatch.setattr(app.shutil, "which", lambda n: None)
    gui.var["adb"].set("path")
    gui.save_settings()
    pump(gui)
    assert core.ADB == "/fake/adb" and "adb в PATH не найден" in gui.logbox.get("1.0", "end")


def test_settings_unsaved_dropped_on_leave(gui):
    gui.show("settings")
    gui.var["quiet"].set(True)
    gui.show("apps")
    assert gui.var["quiet"].get() is False and not gui.cfg.get("quiet")


@pytest.mark.parametrize("old,shown", [(None, False), ({"dark": True}, True),
                                       ({"dark": True, "seen_version": "X"}, True)])
def test_whats_new_once_after_update(gui, monkeypatch, old, shown):
    monkeypatch.setattr(app.updater, "WHATS_NEW", {core.VERSION: {"ru": "• Новое", "uz": "• Yangi"}})
    if old is None:  # fresh install: no settings, empty log
        os.path.exists(app.SETTINGS) and os.remove(app.SETTINGS)
        (gui.t["tmp"] / "adb-manager.log").write_text("")
    else:
        json.dump(old, open(app.SETTINGS, "w"))
    gui.t["infos"].clear()
    top = tk.Toplevel(gui.root)
    app.App(top)
    pump(gui)
    gui.root.after(900)
    pump(gui)
    seen = [i for i in gui.t["infos"] if "Что нового" in str(i[0])]
    assert bool(seen) is shown and json.load(open(app.SETTINGS))["seen_version"] == core.VERSION
    gui.t["infos"].clear()
    app.App(tk.Toplevel(gui.root))  # second start: never again
    gui.root.after(900)
    pump(gui)
    assert not [i for i in gui.t["infos"] if "Что нового" in str(i[0])]


def test_delta_update_flow(gui, monkeypatch):
    seen = {}
    monkeypatch.setattr(app.updater, "update", lambda url, exe, cache, progress: progress(5, 10) or (2_000_000, 12_000_000))
    assert gui.delta_update("https://github.com/x/adb-manager.exe") == "restart"
    pump(gui)
    assert "сэкономлено 10.0 МБ" in gui.logbox.get("1.0", "end") and not gui.bar.winfo_ismapped()

    def missing(*a):
        raise app.urllib.error.HTTPError("u", 404, "nf", {}, None)
    monkeypatch.setattr(app.updater, "update", missing)
    monkeypatch.setattr(core, "download_update", lambda url: seen.setdefault("full", url) or True)
    assert gui.delta_update("https://github.com/x/adb-manager.exe") == "exit" and seen["full"].endswith(".exe")
    started, destroyed = [], []
    monkeypatch.setattr(app.subprocess, "Popen", lambda args, **k: started.append(k["env"]["PYINSTALLER_RESET_ENVIRONMENT"]))
    root = gui.root
    gui.root = type("R", (), {"destroy": lambda s: destroyed.append(1)})()
    gui.restart("restart")
    gui.restart(None)  # failed or cancelled: keep running
    gui.root = root
    assert started == ["1"] and destroyed == [1]


def test_whats_new_for_10x_user_without_settings(gui, monkeypatch):
    monkeypatch.setattr(app.updater, "WHATS_NEW", {core.VERSION: {"ru": "• Новое", "uz": "• Yangi"}})
    os.path.exists(app.SETTINGS) and os.remove(app.SETTINGS)
    (gui.t["tmp"] / "adb-manager.log").write_text("2026-12-01 Запуск ADB Manager 1.0.0\n", encoding="utf-8")
    gui.t["infos"].clear()
    app.App(tk.Toplevel(gui.root))
    gui.root.after(900)
    pump(gui)
    assert [i for i in gui.t["infos"] if "Что нового" in str(i[0])]


def test_delta_update_network_error_russian(gui, monkeypatch):
    def down(*a):
        raise OSError("[Errno 11001] getaddrinfo failed")
    monkeypatch.setattr(app.updater, "update", down)
    with pytest.raises(RuntimeError, match="продолжится с места остановки"):
        gui.delta_update("https://github.com/x/adb-manager.exe")


def test_language_switch_rebuilds_and_keeps_state(gui):
    t = gui.t
    gui.show("apps")
    gui.kindv.set("all")
    gui.load()
    pump(gui)
    gui.addr.set("1.2.3.4")
    gui.show("settings")
    gui.var["lang"].set("uz")
    gui.save_settings()
    pump(gui)
    try:
        assert json.load(open(app.SETTINGS))["lang"] == "uz" and app.i18n.LANG == "uz"
        assert gui.nav["apps"][2].cget("text") == "Ilovalar" and gui.page == "settings"
        assert gui.serial() == "S" and gui.state_lbl.cget("text") == "● Ulangan · USB" and gui.addr.get() == "1.2.3.4"
        assert gui.kindv.get() == "all" and gui.tabs["all"].cget("text") == "Hammasi" and len(gui.tree.get_children()) == 4
        assert gui.tree.set("com.gone", "state") == "O'chirilgan"
        assert "Sozlamalar saqlandi." in gui.logbox.get("1.0", "end")  # log kept, new lines in Uzbek
        assert "Запуск ADB Manager" in gui.logbox.get("1.0", "end")
        t["answers"][:] = [False]
        gui.tree.selection_set("com.vendor.bloat")
        gui.do("uninstall")
        assert t["asks"][-1] == "O'chirish"
        a = app.App(tk.Toplevel(gui.root))  # next start: still Uzbek
        assert a.nav["devices"][2].cget("text") == "Qurilmalar"
    finally:
        app.i18n.LANG = "ru"


def test_rebuild_reloads_info_and_keeps_mode_and_hint_language(gui):
    gui.show("tools")
    pump(gui)
    gui.mode.set("fastboot")
    gui.set_mode()
    gui.show("settings")
    gui.var["lang"].set("uz")
    gui.save_settings()
    gui.show("tools")
    pump(gui)
    try:
        assert gui.info.cget("text").startswith("Model:")  # not "no data" for the same phone
        assert gui.mode.get() == "fastboot" and gui.run_btn.cget("text") == "Bajarish"
        assert gui.status.cget("text") == app.i18n.t("hint.device")  # not the Russian text from before
    finally:
        app.i18n.LANG = "ru"


def test_theme_system_toggle_and_accent(gui, monkeypatch):
    monkeypatch.setattr(app, "system_dark", lambda: True)
    gui.cfg["theme"] = "system"
    gui.apply_theme()
    gui.rebuild()
    assert gui.dark() and gui.logbox.cget("bg") == app.THEMES["dark"]["field"]
    gui.toggle_theme()  # top bar button: the opposite of what is shown, saved
    assert gui.cfg["theme"] == "light" and json.load(open(app.SETTINGS))["theme"] == "light"
    assert gui.logbox.cget("bg") == app.THEMES["light"]["field"]
    monkeypatch.setattr(app, "system_dark", lambda: False)
    gui.show("settings")
    gui.var["accent"].set(app.ACCENTS[1])
    gui.save_settings()
    assert gui.style.lookup("Accent.TButton", "background") == app.ACCENTS[1]
    assert gui.nav["settings"][0].cget("bg") == app.ACCENTS[1]


def test_ctrl_k_and_top_search(gui):
    gui.show("devices")
    gui.root.focus_force()
    gui.root.event_generate("<Control-k>")
    pump(gui)
    assert gui.root.focus_get() is gui.search
    gui.q.set("vendor")  # typing on another page: the apps list is shown, filtered
    assert gui.page == "apps" and gui.tree.get_children() == ()  # user apps only
    gui.kindv.set("all")
    gui.load()
    pump(gui)
    assert gui.tree.get_children() == ("com.vendor.bloat",)


def test_devices_page_lists_and_switches(gui):
    t = gui.t
    t["table"]["devices -l"] = (True, "List of devices attached\nS device model:A\nT unauthorized\n")
    gui.refresh()
    pump(gui)
    assert gui.dtree.get_children() == ("S", "T") and gui.dtree.set("T", "state") == "нет разрешения"
    gui.dtree.selection_set("T")
    pump(gui)
    assert gui.dev.current() == 1 and gui.state_lbl.cget("text") == "● Нет разрешения · USB"
    assert gui.adb_lbl.cget("text") == "● Готов к подключению"  # T is not authorized
    gui.dtree.selection_set("S")
    pump(gui)
    assert gui.adb_lbl.cget("text") == "● Подключено"


def test_search_hint_never_covers_theme_button(gui):
    gui.cfg["font_size"] = app.LIMITS["font_size"][1]
    gui.apply_settings()
    gui.rebuild()
    gui.root.geometry("700x480")
    gui.root.focus_force()
    pump(gui)
    ph = next(w for w in walk(gui.root) if w.winfo_class() == "TLabel" and w.cget("text") == app.t("search"))
    theme = next(w for w in walk(gui.root) if w.winfo_class() == "TButton" and w.cget("command") and
                 str(w.cget("command")).endswith("toggle_theme"))
    assert theme.winfo_ismapped() and theme.winfo_width() >= theme.winfo_reqwidth()
    assert ph.winfo_rootx() + ph.winfo_width() <= theme.winfo_rootx()


def test_overview_cards_info_quick_and_recent(gui, monkeypatch):
    t = gui.t
    t["table"]["-s S shell getprop"] = (True, "[ro.product.model]: [Pixel 7]\n[ro.build.version.release]: [14]\n"
                                              "[ro.build.version.sdk]: [34]\n[ro.build.display.id]: [AP3A.1]\n")
    t["table"]["-s S shell dumpsys battery"] = (True, "  level: 82\n")
    t["table"]["-s S shell df -k /data"] = (True, "Filesystem 1K-blocks Used Available Use% Mounted on\n"
                                                   "/dev/x 125000000 62500000 62500000 50% /data")
    gui.show("overview")  # the start page: already loaded with the default table, refresh it
    gui.load_info()
    pump(gui)
    ov = gui.ov
    assert ov["device"].cget("text") == "Подключено" and ov["device.sub"].cget("text") == "Pixel 7"
    assert ov["android"].cget("text") == "14" and ov["battery"].cget("text") == "82%"
    assert ov["storage"].cget("text") == "128.0 ГБ" and ov["storage.sub"].cget("text") == "64.0 ГБ из 128.0 ГБ"
    assert abs(float(ov["storage.bar"].cget("value")) - 0.5) < 1e-6 and ov["i.conn"].cget("text") == "USB"
    assert ov["i.rom"].cget("text") == "AP3A.1"
    # recent actions come from the log: results only, newest first, both outcomes
    t["answers"][:] = [True]
    gui.tree.selection_set("com.user.app")
    gui.do("uninstall")
    t["table"]["-s S shell input keyevent 26"] = (True, "Exception occurred")
    gui.key(26, "Питание")
    pump(gui)
    rows = [gui.recent.item(i, "values") for i in gui.recent.get_children()]
    assert rows[0][1:] == ("Кнопка Питание", "Ошибка") and rows[1][1:] == ("Удаление com.user.app", "Успешно")
    assert len(rows) == 2  # "Выполняется…" and summaries are not actions
    gui.cfg["lang"] = "uz"
    gui.apply_settings()
    gui.rebuild()
    try:
        assert [gui.recent.item(i, "values")[2] for i in gui.recent.get_children()] == ["Xato", "Bajarildi"]
    finally:
        app.i18n.LANG = "ru"
    gui.open_terminal()  # quick action: tools page, terminal tab, command field
    pump(gui)
    assert gui.page == "tools" and gui.tools_nb.index("current") == 3
    gui.show_devices([])  # phone gone: cards cleared
    assert gui.ov["battery"].cget("text") == "—" and gui.ov["device"].cget("text") == "Нет устройства"


@pytest.mark.parametrize("size", ["700x480", "920x640"])
def test_overview_scroll_height_after_layout_switch(gui, size):
    gui.root.geometry("920x640" if size == "700x480" else "700x480")  # the layout switches on the resize below
    pump(gui)
    gui.root.geometry(size)
    pump(gui)
    inner = gui.ov_row.master
    cv = inner.master
    assert inner.winfo_height() == max(inner.winfo_reqheight(), cv.winfo_height())  # nothing cut off at the bottom
    assert cv.cget("scrollregion").split()[-1] == str(inner.winfo_height())


def test_overview_ignores_info_of_gone_phone(gui):
    gui.t["table"]["-s S shell dumpsys battery"] = (True, "  level: 82\n")
    gui.show("overview")
    gui.load_info()  # worker done, result still queued
    gui.show_devices([])  # phone unplugged before the result arrives
    pump(gui)
    assert gui.ov["battery"].cget("text") == "—" and gui.ov["device"].cget("text") == "Нет устройства"
    assert gui.info_for is None


def test_overview_device_card_after_rebuild_unauthorized(gui):
    gui.show_devices([("S", "unauthorized", "")])
    gui.rebuild()
    assert gui.ov["device"].cget("text") == "Нет разрешения"


def test_apps_page_tabs_versions_size_select_menu(gui, monkeypatch):
    tb = gui.t["table"]
    tb["-s S shell dumpsys package packages | grep -E 'Package \\[|versionName='"] = (
        True, "  Package [com.user.app] (1):\n    versionName=2.5.1\n  Package [com.gone] (2):\n    versionName=1.0\n")
    tb["-s S shell pm path com.vendor.bloat"] = (True, "package:/data/app/b/base.apk\npackage:/data/app/b/split.apk\n")
    tb["-s S shell stat -c %s /data/app/b/base.apk /data/app/b/split.apk"] = (True, "3000000\n500000\n")
    gui.vers.clear()
    gui.show("apps")
    gui.tabs["all"].invoke()  # tab button: filter + reload
    pump(gui)
    assert gui.kindv.get() == "all" and str(gui.tabs["all"].cget("style")) == "SubSel.TButton"
    assert gui.tree.set("com.user.app", "ver") == "2.5.1" and gui.tree.set("com.android.systemui", "ver") == ""
    assert gui.count.cget("text") == "Выбрать все (4)"
    assert "off" not in gui.tree.item("com.gone", "tags") and "gone" in gui.tree.item("com.gone", "tags")
    # one selected row: its size is read once and shown
    gui.tree.selection_set("com.vendor.bloat")
    pump(gui)
    assert gui.tree.set("com.vendor.bloat", "size") == "3.5 МБ" and gui.tree.set("com.vendor.bloat", "chk") == "☑"
    n = len(gui.t["calls"])
    gui.tree.selection_set(())
    gui.tree.selection_set("com.vendor.bloat")
    pump(gui)
    assert len(gui.t["calls"]) == n  # cached
    # select all / none
    gui.allv.set(True)
    gui.select_all()
    pump(gui)
    assert len(gui.tree.selection()) == 4 and {gui.tree.set(i, "chk") for i in gui.tree.get_children()} == {"☑"}
    gui.tree.selection_remove("com.gone")
    pump(gui)
    assert not gui.allv.get()
    # search finds the package name too
    gui.q.set("bloat")
    assert gui.tree.get_children() == ("com.vendor.bloat",)
    # ⋮ menu holds every action and APK saving
    labels = [gui.menu.entrycget(i, "label") for i in range(gui.menu.index("end") + 1) if gui.menu.type(i) == "command"]
    assert labels == ["Удалить", "Восстановить", "Отключить", "Включить", "Очистить кэш", "Сохранить APK", "Разрешения",
                      "Ограничить работу в фоне", "Разрешить работу в фоне"]
    # installing an APK asks the versions again
    monkeypatch.setattr(app.filedialog, "askopenfilenames", lambda **k: ("/x/a.apk",))
    gui.vers["S"] = {}
    gui.install()
    pump(gui)
    assert gui.vers["S"].get("com.user.app") == "2.5.1"


VERS = "-s S shell dumpsys package packages | grep -E 'Package \\[|versionName='"


def test_failed_version_read_is_asked_again(gui):
    gui.vers.clear()
    gui.t["table"][VERS] = (False, "error: closed")
    gui.load()
    pump(gui)
    assert "S" not in gui.vers and gui.tree.set("com.user.app", "ver") == ""
    gui.t["table"][VERS] = (True, "  Package [com.user.app] (1):\n    versionName=3.0\n")
    gui.load()
    pump(gui)
    assert gui.tree.set("com.user.app", "ver") == "3.0"


def test_install_rereads_versions_and_sizes_after_it_ends(gui, monkeypatch):
    tb = gui.t["table"]
    tb[VERS] = (True, "  Package [com.user.app] (1):\n    versionName=1.0\n")
    gui.vers.clear()
    gui.sizes[("S", "com.user.app")] = 1000000

    def install(s, *paths):  # the user clicks a tab while the APK installs: versions read before the update
        gui.load()
        tb[VERS] = (True, "  Package [com.user.app] (1):\n    versionName=2.0\n")
        return True, "Success"
    monkeypatch.setattr(core, "install_apk", install)
    monkeypatch.setattr(app.filedialog, "askopenfilenames", lambda **k: ("/x/a.apk",))
    gui.install()
    pump(gui)
    assert gui.tree.set("com.user.app", "ver") == "2.0" and ("S", "com.user.app") not in gui.sizes


def test_refresh_rereads_versions_and_sizes(gui):
    gui.vers["S"] = {"com.user.app": "1.0"}
    gui.sizes[("S", "com.user.app")] = 1000000
    gui.t["table"][VERS] = (True, "  Package [com.user.app] (1):\n    versionName=1.1\n")
    gui.refresh()
    pump(gui)
    assert gui.tree.set("com.user.app", "ver") == "1.1" and ("S", "com.user.app") not in gui.sizes


def test_apps_critical_mark_size_column_and_undo_text(gui):
    gui.show("apps")
    gui.tabs["all"].invoke()
    pump(gui)
    assert gui.tree.set("com.android.systemui", "name").startswith("⚠ ") and gui.tree.set("com.user.app", "name") == "User"
    assert gui.tree.set("com.android.systemui", "state") == "Включено"  # the mark no longer hides in a narrow column
    assert gui.tree.column("size", "width") >= gui.root.tk.call("font", "measure", "TkDefaultFont", "999.9 МБ")
    assert "«Удалённые»" in app.t("undo.uninstall") and "Показать" not in app.t("undo.uninstall")
    # tabs wrap as rows of their own size, not in a grid under each other
    gui.root.geometry("700x480")
    pump(gui)
    ys = {b.winfo_y() for b in gui.tabs.values()}
    first = [b for b in gui.tabs.values() if b.winfo_y() == min(ys)]
    assert first[0].winfo_x() == 0 and all(b.winfo_ismapped() for b in gui.tabs.values())


LS_SD = ("total 8\ndrwxrwx--x 4 root sdcard_rw 3488 2024-05-01 10:00 .\n"
         "drwxrwx--x 2 root sdcard_rw 3488 2024-05-01 10:00 DCIM\n"
         "-rw-rw---- 1 root sdcard_rw 2500000 2024-05-02 11:30 song.mp3\n"
         "-rw-rw---- 1 root sdcard_rw 1200 2024-05-02 11:31 note.txt\n")


def test_files_page_browse_search_upload_download(gui, monkeypatch, tmp_path):
    tb = gui.t["table"]
    tb["-s S shell ls -la /sdcard/"] = (True, LS_SD)
    tb["-s S shell ls -la /sdcard/DCIM/"] = (True, "-rw-rw---- 1 root sdcard_rw 3000 2024-05-03 09:00 a.jpg\n")
    gui.show("files")
    pump(gui)
    assert gui.ftable.get_children() == ("DCIM", "note.txt", "song.mp3")  # folders first
    assert gui.ftable.set("song.mp3", "size") == "2.5 МБ" and gui.ftable.set("note.txt", "size") == "1.2 КБ"
    # the tree lists subfolders when opened
    gui.ftree.item(app.ROOT, open=True)
    gui.open_dir(app.ROOT)
    pump(gui)
    assert gui.ftree.get_children(app.ROOT) == ("/sdcard/DCIM",)
    # into a folder and back up
    gui.ftable.selection_set("DCIM")
    gui.enter_dir()
    pump(gui)
    assert gui.path.get() == "/sdcard/DCIM" and gui.ftable.get_children() == ("a.jpg",)
    gui.files_up()
    pump(gui)
    assert gui.path.get() == "/sdcard" and len(gui.ftable.get_children()) == 3
    # search on this page filters files, stays here
    gui.q.set("song")
    assert gui.page == "files" and gui.ftable.get_children() == ("song.mp3",)
    gui.q.set("")
    # upload: a name that exists asks first; "no" sends nothing
    up = tmp_path / "note.txt"
    up.write_text("x")
    monkeypatch.setattr(app.filedialog, "askopenfilenames", lambda **k: (str(up),))
    gui.t["answers"][:] = [False]
    gui.upload()
    assert gui.t["asks"][-1] == "Загрузка на телефон" and not any(c[2:3] == ["push"] for c in gui.t["calls"])
    gui.t["answers"][:] = [True]
    gui.upload()
    pump(gui)
    assert ["-s", "S", "push", str(up), "/sdcard/"] in gui.t["calls"]
    # download: selected files to a chosen folder
    dest = tmp_path / "out"
    dest.mkdir()
    monkeypatch.setattr(app.filedialog, "askdirectory", lambda **k: str(dest))
    gui.ftable.selection_set(["song.mp3", "DCIM"])
    gui.download()
    pump(gui)
    assert ["-s", "S", "pull", "/sdcard/song.mp3", str(dest)] in gui.t["calls"]
    assert ["-s", "S", "pull", "/sdcard/DCIM", str(dest)] in gui.t["calls"]
    assert "Скачивание song.mp3: OK" in gui.logbox.get("1.0", "end")


def test_titlebar_colors_and_noop_off_windows(gui, monkeypatch):
    assert app.colorref("#112233") == 0x332211 and app.colorref("#ffffff") == 0xFFFFFF and app.colorref("#000000") == 0
    monkeypatch.setattr(core, "WIN", False)
    app.dwm_titlebar(gui.root, gui.c, True)  # not Windows: nothing happens, no error


def test_titlebar_real_call_never_raises(gui):
    app.dwm_titlebar(gui.root, gui.c, True)  # on the Windows CI this is the real DWM call; elsewhere a no-op


def test_titlebar_sets_dwm_attributes_on_windows(gui, monkeypatch):
    import types
    calls = []
    dwm = types.SimpleNamespace(DwmSetWindowAttribute=types.SimpleNamespace(), )

    def setattr_(hwnd, attr, ref, size):
        calls.append((hwnd, attr, ref._obj.value, size))
    dwm.DwmSetWindowAttribute = setattr_
    fake = types.SimpleNamespace(windll=types.SimpleNamespace(user32=types.SimpleNamespace(GetParent=lambda i: 77), dwmapi=dwm),
                                 c_void_p=object, c_uint=object, c_int=__import__("ctypes").c_int,
                                 byref=__import__("ctypes").byref, sizeof=__import__("ctypes").sizeof)
    monkeypatch.setitem(sys.modules, "ctypes", fake)
    monkeypatch.setattr(core, "WIN", True)
    app.dwm_titlebar(gui.root, gui.c, True)
    assert [(a, v) for _, a, v, _ in calls] == [(20, 1), (33, 2), (34, app.colorref(gui.c["border"])),
                                                (35, app.colorref(gui.c["side"])), (36, app.colorref(gui.c["fg"]))]
    assert all(h == 77 and n == 4 for h, _, _, n in calls)


def test_terminal_runs_adb_commands(gui, monkeypatch):
    t = gui.t
    t["table"]["devices"] = (True, "List of devices attached\nS\tdevice")
    t["table"]["-s S shell ls /sdcard"] = (True, "DCIM\nDownload")

    def run(text):
        gui.cmd.delete(0, "end")
        gui.cmd.insert(0, text)
        gui.run_cmd()
        pump(gui)
    run("adb devices")
    assert ["devices"] in t["calls"] and "List of devices attached" in gui.out.get("1.0", "end")  # no -s for adb itself
    run("adb shell ls /sdcard")
    assert ["-s", "S", "shell", "ls", "/sdcard"] in t["calls"] and "DCIM" in gui.out.get("1.0", "end")
    n = len(t["calls"])
    run("adb shell")  # interactive: refused with the reason, nothing runs
    assert len(t["calls"]) == n and "Интерактивный" in gui.out.get("1.0", "end")
    t["answers"][:] = [False, False, True]
    run("adb shell rm -rf /sdcard/x")  # a risky word inside shell asks too
    assert t["asks"][-1] == "adb" and ["-s", "S", "shell", "rm", "-rf", "/sdcard/x"] not in t["calls"]
    run("adb reboot recovery")  # dangerous ones ask first
    assert t["asks"][-1] == "adb" and ["-s", "S", "reboot", "recovery"] not in t["calls"]
    run("adb reboot recovery")
    assert ["-s", "S", "reboot", "recovery"] in t["calls"]
    started = []

    stop = threading.Event()

    def lines():  # blocks like a running logcat, ends when killed
        stop.wait(10)
        return
        yield

    class P:
        stdout = lines()

        def kill(self):
            started.append("killed")
            stop.set()
    monkeypatch.setattr(core, "logcat", lambda s, a: started.append((s, a)) or P())
    gui.cmd.delete(0, "end")
    gui.cmd.insert(0, "adb logcat *:E")
    gui.run_cmd()  # streams like the LogCat mode, the Run button turns into Stop (no pump: it waits for idle)
    gui.root.update()
    assert started[0] == ("S", "*:E") and gui.logproc is not None and gui.run_btn.cget("text") == "Стоп"
    gui.cmd.delete(0, "end")
    gui.cmd.insert(0, "anything")
    gui.run_cmd()  # while it streams the button only stops it
    assert gui.logproc is None and started[-1] == "killed"


def test_files_delete_asks_first_and_blocks_roots(gui):
    tb = gui.t["table"]
    tb["-s S shell ls -la /sdcard/"] = (True, LS_SD)
    gui.show("files")
    pump(gui)
    gui.delete_files()  # nothing selected
    assert gui.t["infos"][-1][1] == "Выберите файлы или папки в списке."
    gui.ftable.selection_set(["song.mp3", "DCIM"])
    gui.t["answers"][:] = [False]
    gui.delete_files()
    ask = gui.t["asks"][-1]
    assert ask == "Удаление" and not any("rm -rf" in " ".join(c) for c in gui.t["calls"])  # "no": nothing deleted
    gui.t["answers"][:] = [True]
    gui.delete_files()
    pump(gui)
    assert ["-s", "S", "shell", "rm -rf -- /sdcard/song.mp3"] in gui.t["calls"]
    assert ["-s", "S", "shell", "rm -rf -- /sdcard/DCIM"] in gui.t["calls"]
    assert "Удаление song.mp3: OK" in gui.logbox.get("1.0", "end")
    gui.path.set("/")  # a root's children: "/sdcard" itself is never deleted
    gui.files = [dict(name="sdcard", dir=True, size=0, date="")]
    gui.fill_files()
    gui.ftable.selection_set("sdcard")
    gui.t["answers"][:] = [True]
    n = len([c for c in gui.t["calls"] if "rm -rf" in " ".join(c)])
    gui.files_at = "/"
    gui.delete_files()
    pump(gui)
    assert len([c for c in gui.t["calls"] if "rm -rf" in " ".join(c)]) == n and "Удаление sdcard: ОШИБКА" in gui.logbox.get("1.0", "end")


def test_files_cleared_when_phone_gone(gui):
    gui.t["table"]["-s S shell ls -la /sdcard/"] = (True, LS_SD)
    gui.show("files")
    pump(gui)
    assert gui.ftable.get_children()
    gui.t["table"]["devices -l"] = (True, "List of devices attached\n")
    gui.refresh()
    pump(gui)
    assert gui.ftable.get_children() == () and gui.files_for is None


def test_files_typed_path_normalized_and_error_restores_path(gui):
    tb = gui.t["table"]
    tb["-s S shell ls -la /sdcard/"] = (True, LS_SD)
    tb["-s S shell ls -la /sdcard/DCIM/"] = (True, "-rw-rw---- 1 root sdcard_rw 3000 2024-05-03 09:00 a.jpg\n")
    gui.show("files")
    pump(gui)
    gui.path.set("DCIM/")  # relative, trailing slash: inside the current folder
    gui.load_files()
    pump(gui)
    assert gui.path.get() == "/sdcard/DCIM" and gui.files_at == "/sdcard/DCIM"
    gui.files_up()
    pump(gui)
    tb["-s S shell ls -la /sdcard/nope/"] = (False, "ls: /sdcard/nope/: No such file or directory")
    gui.path.set("/sdcard/nope")
    gui.load_files()
    pump(gui)
    # the table still shows /sdcard, so the path (and upload target) must say so too
    assert gui.path.get() == "/sdcard" == gui.files_at and "/sdcard/nope" in gui.status.cget("text")
    assert "No such file" in (gui.t["tmp"] / "adb-manager.log").read_text(encoding="utf-8")  # raw text: in the log


def test_files_tree_stale_phone_and_reselect(gui):
    tb = gui.t["table"]
    tb["-s S shell ls -la /sdcard/"] = (True, LS_SD)
    tb["-s S shell ls -la /sdcard/DCIM/"] = (True, "-rw-rw---- 1 root sdcard_rw 3000 2024-05-03 09:00 a.jpg\n")
    gui.show("files")
    pump(gui)
    gui.reset_files()
    gui.open_dir(app.ROOT)  # answer comes after the phone changed: not this phone's folders
    gui.serial = lambda: "T"
    pump(gui)
    assert not gui.ftree.item(gui.ftree.get_children(app.ROOT)[0], "text")
    del gui.serial
    gui.open_dir(app.ROOT)
    pump(gui)
    gui.ftree.selection_set("/sdcard/DCIM")
    pump(gui)
    assert gui.files_at == "/sdcard/DCIM"
    gui.files_up()
    pump(gui)
    assert gui.ftree.selection() == ()  # so clicking DCIM in the tree opens it again


def test_files_plain_error_and_done_message(gui, monkeypatch, tmp_path):
    gui.t["table"]["-s S shell ls -la /sdcard/"] = (True, LS_SD)
    gui.t["table"]["-s S shell ls -la /sdcard/Nope/"] = (False, "ls: /sdcard/Nope/: No such file or directory")
    gui.show("files")
    pump(gui)
    gui.load_files("/sdcard/Nope")
    pump(gui)
    assert gui.status.cget("text") == "Не удалось открыть папку: /sdcard/Nope" and gui.path.get() == "/sdcard"
    gui.load_files()
    pump(gui)
    assert gui.status.cget("text") == "Подключено."  # the error does not stay after a good listing
    monkeypatch.setattr(app.filedialog, "askdirectory", lambda **k: str(tmp_path))
    gui.ftable.selection_set("note.txt")
    gui.download()
    pump(gui)
    assert gui.status.cget("text") == "Скачивание: готово (1)."
    assert app.human(5) == "5 Б" and app.human(1500) == "1.5 КБ"


def test_tools_tabs_wake_cache_dump_and_journal_logcat(gui, monkeypatch, tmp_path):
    t = gui.t
    gui.show("tools")
    tabs = [gui.tools_nb.tab(i, "text") for i in gui.tools_nb.tabs()]
    assert tabs == ["Основные", "Дополнительно", "Инфо", "Терминал"]  # processes moved to Apps
    gui.cmd.insert(0, "getprop x")
    gui.wake()
    pump(gui)
    assert ["-s", "S", "shell", "input", "keyevent", "224"] in t["calls"]
    t["answers"][:] = [False]  # clearing the cache asks first
    gui.clear_cache()
    assert not any("trim-caches" in c for c in t["calls"])
    t["answers"][:] = [True]
    gui.clear_cache()
    pump(gui)
    assert ["-s", "S", "shell", "pm", "trim-caches", "999G"] in t["calls"] and t["infos"][-1][1] == app.t("cache.nodf")  # fake df gives no numbers
    t["table"]["-s S logcat -d"] = (True, "line one\nline two\n")
    out = tmp_path / "log.txt"
    monkeypatch.setattr(app.filedialog, "asksaveasfilename", lambda **k: str(out))
    gui.dump_log()
    pump(gui)
    assert out.read_text(encoding="utf-8") == "line one\nline two\n"
    gui.show("journal")
    gui.open_logcat()
    pump(gui)
    assert gui.page == "tools" and gui.tools_nb.index("current") == 3 and gui.mode.get() == "logcat"
    assert gui.cmd.get() == ""  # the shell command is not taken as a LogCat filter
    assert "Разбудить экран: OK" in gui.logbox.get("1.0", "end")


def test_action_timeout_is_plain_text(gui):
    gui.t["table"]["-s S shell pm trim-caches 999G"] = (False, "Command '['adb']' timed out after 120 seconds")
    gui.t["answers"][:] = [True]
    gui.clear_cache()
    pump(gui)
    assert gui.t["infos"][-1][2] == "Телефон не ответил вовремя. Проверьте подключение и попробуйте ещё раз."


def test_rebuild_keeps_tools_tab(gui):
    gui.open_logcat()
    gui.toggle_theme()  # the theme button works on every page: the Terminal tab must stay open
    pump(gui)
    assert gui.page == "tools" and gui.tools_nb.index("current") == 3 and gui.mode.get() == "logcat"


class FakeWinreg:
    """Just enough of winreg for the Run key."""
    HKEY_CURRENT_USER, KEY_READ, KEY_SET_VALUE, REG_SZ = 1, 1, 2, 1

    def __init__(self):
        self.vals = {}

    def OpenKey(self, *a):
        if "nokey" in self.vals:
            raise FileNotFoundError
        return self

    def CreateKeyEx(self, *a):
        self.vals.pop("nokey", None)
        return self

    def __enter__(self):
        return self

    def __exit__(self, *a):
        pass

    def SetValueEx(self, k, name, _, typ, val):
        if "denied" in self.vals:
            raise PermissionError
        self.vals[name] = val

    def DeleteValue(self, k, name):
        if name not in self.vals:
            raise FileNotFoundError
        del self.vals[name]

    def QueryValueEx(self, k, name):
        if name not in self.vals:
            raise FileNotFoundError
        return self.vals[name], 1


def test_autostart_with_windows(gui, monkeypatch):
    assert app.autostart() is None  # tests run from .py: the option is shown disabled with a reason
    gui.show("settings")
    gui.show_sub("general")
    assert "adb-manager.exe на Windows" in " ".join(w.cget("text") for w in walk(gui.subs["general"]) if w.winfo_class() == "TLabel")
    reg = FakeWinreg()
    monkeypatch.setitem(sys.modules, "winreg", reg)
    monkeypatch.setattr(core, "WIN", True)
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", r"C:\Apps\adb-manager.exe")
    assert app.autostart() is False
    gui.autov.set(True)
    gui.save_settings()
    assert reg.vals == {"ADB Manager": r'"C:\Apps\adb-manager.exe"'} and app.autostart() is True
    monkeypatch.setattr(sys, "executable", r"D:\moved\adb-manager.exe")
    assert app.autostart() is False  # the entry points to an old place: shown as off, saving fixes it
    gui.autov.set(False)
    gui.save_settings()
    pump(gui)
    assert reg.vals == {}  # the moved exe's entry is dropped quietly


def test_window_icon_loaded(gui):
    assert gui.logo is not None and gui.logo.width() == 64 and gui.small_logo.width() == 32


def test_autostart_no_run_key_or_no_access(gui, monkeypatch):
    reg = FakeWinreg()
    reg.vals["nokey"] = 1  # fresh profile without the Run key: still offered (was shown as unavailable)
    monkeypatch.setitem(sys.modules, "winreg", reg)
    monkeypatch.setattr(core, "WIN", True)
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", r"C:\Apps\adb-manager.exe")
    assert app.autostart() is False
    assert app.autostart(True) is True and "nokey" not in reg.vals  # writing creates the key
    del reg.vals["ADB Manager"]
    reg.vals["denied"] = 1  # policy blocks the write: say so, never "enabled"
    gui.show("settings")
    gui.autov.set(True)
    gui.save_settings()
    pump(gui)
    log = gui.logbox.get("1.0", "end")
    assert "Не удалось изменить автозапуск" in log and "Автозапуск с Windows включён." not in log


def test_uninstall_removes_autostart_entry():
    iss = open(os.path.join(os.path.dirname(app.__file__), "installer.iss"), encoding="utf-8").read()
    assert 'ValueName: "ADB Manager"; Flags: uninsdeletevalue' in iss and app.RUN_KEY in iss


def test_reset_keeps_language_and_quiet_autostart_log(gui, monkeypatch):
    gui.show("settings")
    gui.var["lang"].set("uz")
    gui.save_settings()
    pump(gui)
    try:
        gui.t["answers"][:] = [True]
        gui.reset_settings()
        pump(gui)
        assert app.i18n.LANG == "uz"
    finally:
        gui.var["lang"].set("ru")
        gui.save_settings()
        pump(gui)
    reg = FakeWinreg()
    monkeypatch.setitem(sys.modules, "winreg", reg)
    monkeypatch.setattr(core, "WIN", True)
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    gui.autov.set(False)
    gui.save_settings()
    gui.save_settings()
    pump(gui)
    assert "o'chirildi" not in gui.logbox.get("1.0", "end") and "выключен" not in gui.logbox.get("1.0", "end")


def test_find_phone_button_picks_up_new_phone(gui):
    t = gui.t
    t["table"]["devices -l"] = (True, "List of devices attached\n\n")
    gui.refresh()
    pump(gui)
    assert gui.serial() is None and gui.state_lbl.cget("text") == "● Нет устройства"
    t["table"]["devices -l"] = TABLE["devices -l"]  # the phone is plugged in: no restart needed
    find = next(b for b in gui.btns if b.cget("text").startswith("↻") and b.cget("command") and
                str(b.cget("command")).endswith("refresh"))
    find.invoke()
    pump(gui)
    assert gui.serial() == "S" and gui.tree.get_children() == ("com.user.app",)
    gui.root.geometry("920x640")
    pump(gui)
    assert find.cget("text") == "↻ Найти телефон"


def test_app_cache_button_needs_selection_and_reports(gui):
    t = gui.t
    gui.show("apps")
    pump(gui)
    cache_state = lambda: gui.menu.entrycget("Очистить кэш", "state")  # the per-app cache item in the Actions menu
    assert cache_state() == "disabled"
    gui.tree.selection_set("com.user.app")
    pump(gui)
    assert cache_state() == "normal"
    gui.task(lambda: None)  # a finished task must not turn it on without a selection
    gui.tree.selection_set(())
    pump(gui)
    gui.task(lambda: None)
    pump(gui)
    assert cache_state() == "disabled"
    d = "/sdcard/Android/data/com.user.app/cache"
    du = iter(["10244\t" + d, "4\t" + d])
    real = core.run
    core.run = lambda args, adb=None, timeout=120: t["calls"].append(args) or (
        (True, next(du)) if args[-1].startswith("du ") else real(args))
    try:
        gui.tree.selection_set("com.user.app")
        t["answers"][:] = [True]
        gui.clear_app_cache()
        pump(gui)
    finally:
        core.run = real
    assert ["-s", "S", "shell", f"rm -rf {d}/* {d}/.[!.]*"] in t["calls"]
    assert "освобождено 10.5 МБ" in t["infos"][-1][1] and "root" in t["infos"][-1][1]
    assert "Очистка кэша приложения com.user.app: OK, 10.5 МБ" in gui.logbox.get("1.0", "end")
    t["table"]["-s S shell du -sk " + d] = (False, f"du: {d}: No such file or directory")
    t["answers"][:] = [True]
    gui.clear_app_cache()
    pump(gui)
    assert "внешний кэш не найден или недоступен" in t["infos"][-1][1]
    assert not [c for c in t["calls"] if "clear" in c]  # never pm clear


def test_factory_reset_needs_typed_word(gui):
    t = gui.t
    gui.factory_reset()
    pump(gui)
    w = gui.panel._body
    go = next(b for b in walk(w) if b.winfo_class() == "TButton" and b.cget("text") == "Открыть экран сброса")
    entry = next(e for e in walk(w) if e.winfo_class() == "TEntry")
    assert go.instate(["disabled"]) and "СБРОС" in " ".join(x.cget("text") for x in walk(w) if x.winfo_class() == "TLabel")
    entry.insert(0, "сбро")
    assert go.instate(["disabled"])
    gui.task(lambda: None)  # a task elsewhere must not turn it on
    pump(gui)
    assert go.instate(["disabled"])
    entry.insert("end", "с")  # lower case is fine
    assert go.instate(["!disabled"])
    for c in core.RESET_SCREENS[:2]:
        t["table"]["-s S shell am start -n '" + c + "'"] = (True, "Error: Activity class {x} does not exist.")
    go.invoke()
    pump(gui)
    assert not w.winfo_exists()
    assert ["-s", "S", "shell", "am start -n '" + core.RESET_SCREENS[2] + "'"] in t["calls"]
    assert "Удалить все данные" in t["infos"][-1][1]
    log = gui.logbox.get("1.0", "end")
    assert "Открыто окно сброса" in log and "Сброс до заводских: экран на телефоне (reset): OK" in log


def test_factory_reset_blocks_until_google_accounts_removed(gui):
    t = gui.t
    t["table"]["-s S shell dumpsys account"] = (True, "  Account {name=seller@gmail.com, type=com.google}\n")
    gui.factory_reset()
    pump(gui)
    w = gui.panel._body
    btns = {b.cget("text"): b for b in walk(w) if b.winfo_class() == "TButton"}
    go = btns["Открыть экран сброса"]
    entry = next(e for e in walk(w) if e.winfo_class() == "TEntry")
    labels = " ".join(x.cget("text") for x in walk(w) if x.winfo_class() == "TLabel")
    assert "seller@gmail.com" in labels and go.instate(["disabled"])  # account present -> reset locked
    assert btns["Открыть аккаунты на телефоне"].instate(["!disabled"])
    entry.insert(0, "СБРОС")  # the word alone is not enough while an account remains
    assert go.instate(["disabled"])
    btns["Открыть аккаунты на телефоне"].invoke()
    pump(gui)
    assert ["-s", "S", "shell", "am", "start", "-a", "android.settings.SYNC_SETTINGS"] in t["calls"]
    assert "аккаунт" in t["infos"][-1][1].lower()
    t["table"]["-s S shell dumpsys account"] = (True, "Accounts: 0\n")  # user removed it on the phone
    btns["Проверить снова"].invoke()
    pump(gui)
    assert go.instate(["!disabled"])  # cleared + word typed -> unlocked
    for c in core.RESET_SCREENS[:2]:
        t["table"]["-s S shell am start -n '" + c + "'"] = (True, "Error: Activity class {x} does not exist.")
    go.invoke()
    pump(gui)
    assert not w.winfo_exists() and ["-s", "S", "shell", "am start -n '" + core.RESET_SCREENS[2] + "'"] in t["calls"]


def test_wizard_levels_marks_and_disable(gui):
    t = gui.t
    t["table"]["-s S shell pm list packages -e"] = (True, "package:com.miui.analytics\npackage:com.miui.weather2\n"
                                                          "package:com.google.android.youtube\npackage:com.android.systemui")
    gui.wizard()
    pump(gui)
    w, lvl, marks, found, apply, load = gui.wiz
    assert found == [("com.miui.analytics", 1)] and marks == {"com.miui.analytics"}
    lvl.set(4)
    load()
    pump(gui)
    assert [p for p, _ in found] == ["com.miui.analytics", "com.miui.weather2", "com.google.android.youtube"]
    assert not marks  # maximum: the user picks
    apply()
    assert "Отметьте" in t["infos"][-1][1] and not [c for c in t["calls"] if "disable-user" in c]
    marks.update({"com.miui.weather2", "com.google.android.youtube"})
    t["answers"][:] = [False]
    apply()
    assert not [c for c in t["calls"] if "disable-user" in c]
    t["answers"][:] = [True]
    apply()
    pump(gui)
    assert ["-s", "S", "shell", "pm", "disable-user", "--user", "0", "com.miui.weather2"] in t["calls"]
    assert ["-s", "S", "shell", "pm", "disable-user", "--user", "0", "com.google.android.youtube"] in t["calls"]
    assert "успешно 2 из 2" in t["infos"][-1][1]
    assert "Мастер отключения com.miui.weather2: OK" in gui.logbox.get("1.0", "end")
    w.destroy()
    gui.task(lambda: None)  # its buttons left self.btns with it
    pump(gui)


PS = ("USER PID RSS NAME\nroot 1 4000 init\nsystem 900 200000 system_server\nu0_a1 2000 80000 com.user.app:push\n"
      "u0_a2 2001 60000 com.android.systemui\nu0_a3 2002 50000 com.vendor.bloat\n")


def test_apps_columns_legend_colors_and_stripes(gui):
    gui.show("apps")
    gui.kindv.set("all")
    gui.load()
    pump(gui)
    gui.root.geometry("920x640")
    pump(gui)
    assert list(gui.tree["displaycolumns"]) == ["chk", "name", "pkg", "ver", "size", "state", "act"]
    assert not hasattr(gui, "cols_menu")  # the "Columns" button is gone
    assert "sysapp" in gui.tree.item("com.vendor.bloat", "tags") and "crit" in gui.tree.item("com.android.systemui", "tags")
    assert not {"sysapp", "crit", "off"} & set(gui.tree.item("com.user.app", "tags"))
    assert "odd" in gui.tree.item(gui.tree.get_children()[1], "tags") and "odd" not in gui.tree.item(gui.tree.get_children()[0], "tags")
    texts = lambda root: [w.cget("text") for w in walk(root) if w.winfo_class() == "TLabel"]
    assert {"Не удалять", "Осторожно", "Безопасно", "Отключено"} <= set(texts(gui.apps_body))  # legend under the app list
    assert {"Не останавливать", "Осторожно", "Безопасно", "Без пакета"} <= set(texts(gui.procs_body))  # and under processes


def test_process_manager(gui, monkeypatch):
    t = gui.t
    t["table"]["-s S shell ps -A -o USER,PID,RSS,NAME"] = (True, PS)
    t["table"]["-s S shell pm list packages -3"] = (True, "package:com.user.app")
    gui.show("apps")
    gui.procs_btn.invoke()  # "Процессы" next to the app filters
    pump(gui)
    assert gui.procs_for == "S" and gui.procs_body.winfo_ismapped() and not gui.apps_body.winfo_ismapped()
    assert gui.ptree.item("#user", "text") == "Пользовательские (1)" and gui.ptree.item("#sys", "text") == "Системные (4)"
    assert gui.ptree.parent("2000") == "#user" and gui.ptree.set("2000", "mem") == "81.9 МБ"
    assert "native" in gui.ptree.item("1", "tags") and "crit" in gui.ptree.item("2001", "tags")
    gui.ptree.selection_set("1")  # native: cannot be stopped
    pump(gui)
    assert gui.pmenu.entrycget(gui.pact_i["stop"], "state") == "disabled" and "root" in gui.proc_note.cget("text")
    gui.ptree.selection_set(("2001", "2000"))  # critical one skipped with a message, the user app asked normally
    pump(gui)
    assert gui.pmenu.entrycget(gui.pact_i["stop"], "state") == "normal"
    t["answers"][:] = [True]
    gui.stop_procs()
    pump(gui)
    assert "com.android.systemui" in t["infos"][0][1] and t["asks"][-1] == "Остановка"
    assert ["-s", "S", "shell", "am", "force-stop", "com.user.app"] in t["calls"]
    assert not [c for c in t["calls"] if c[-1] == "com.android.systemui" and "force-stop" in c]
    assert "Остановка com.user.app: OK" in gui.logbox.get("1.0", "end")
    gui.ptree.selection_set("2002")  # other system app: strong warning, "no" stops nothing
    t["answers"][:] = [False]
    n = len(t["calls"])
    gui.stop_procs()
    assert "ВНИМАНИЕ" in t["asks"][-1] and len(t["calls"]) == n
    gui.ptree.selection_set("2000")  # "Удалить" in the process list: a normal app goes for good (no --user 0)
    pump(gui)
    assert gui.pmenu.entrycget(gui.pact_i["del"], "state") == "normal"
    t["table"]["-s S shell pm list packages -s -u"] = (True, "package:com.android.systemui")
    t["answers"][:] = [True]
    gui.uninstall_procs()
    pump(gui)
    assert ["-s", "S", "shell", "pm", "uninstall", "com.user.app"] in t["calls"]
    gui.q.set("SERVER")  # Ctrl+K search filters the process list here
    assert gui.page == "apps" and gui.ptree.get_children("#sys") == ("900",) and not gui.ptree.get_children("#user")
    gui.q.set("")
    t["table"]["-s S shell ps -A -o USER,PID,RSS,NAME"] = (True, PS.replace("u0_a3 2002 50000 com.vendor.bloat\n", ""))
    next(b for b in gui.btns if b.cget("text") == "Обновить данные" and str(b.cget("command")).endswith("load_procs")).invoke()
    pump(gui)
    assert not gui.ptree.exists("2002")
    gui.helper["S"] = ({"com.user.app": "Моё приложение"}, {})  # helper names, as in the Apps list
    gui.fill_procs()
    assert gui.ptree.item("2000", "text").startswith("Моё приложение") and gui.ptree.set("2000", "pkg") == "com.user.app"
    assert gui.ptree.item("1", "text") == gui.ptree.set("1", "pkg") + gui.ptree.item("1", "text")  # native: raw name, no package


def test_reload_apps_drops_cached_versions_and_sizes(gui):
    gui.vers["S"] = {"com.user.app": "old"}
    gui.sizes[("S", "com.user.app")] = 5
    gui.t["table"]["-s S shell dumpsys package packages | grep -E 'Package \\[|versionName='"] = (
        True, "Package [com.user.app] (x):\n    versionName=2.0")
    gui.reload_apps()
    pump(gui)
    assert gui.tree.set("com.user.app", "ver") == "2.0" and ("S", "com.user.app") not in gui.sizes


def test_presets_save_load_apply(gui, monkeypatch, tmp_path):
    t = gui.t
    t["table"][PM + " -d"] = (True, "package:com.vendor.bloat")
    out = tmp_path / "p.json"
    monkeypatch.setattr(app.filedialog, "asksaveasfilename", lambda **k: str(out))
    gui.save_preset()
    pump(gui)
    assert json.loads(out.read_text(encoding="utf-8")) == {"version": 1, "disabled": ["com.vendor.bloat"],
                                                           "uninstalled": ["com.gone"]}
    bad = tmp_path / "bad.json"
    bad.write_text('{"version": 1, "disabled": ["x; reboot"], "uninstalled": []}', encoding="utf-8")
    monkeypatch.setattr(app.filedialog, "askopenfilename", lambda **k: str(bad))
    gui.load_preset()
    assert t["infos"][-1][0] == "error" and "не похож на пресет" in t["infos"][-1][2]
    out.write_text(json.dumps({"version": 1, "disabled": ["com.user.app", "com.android.systemui", "com.nothere"],
                               "uninstalled": ["com.vendor.bloat"]}), encoding="utf-8")
    monkeypatch.setattr(app.filedialog, "askopenfilename", lambda **k: str(out))
    gui.load_preset()
    pump(gui)
    w = gui.panel._body
    assert "Отключить: 3" in " ".join(x.cget("text") for x in walk(w) if x.winfo_class() == "TLabel")
    assert not [c for c in t["calls"] if "disable-user" in c]  # nothing before "Apply"
    next(b for b in walk(w) if b.winfo_class() == "TButton" and b.cget("text") == "Применить").invoke()
    pump(gui)
    assert ["-s", "S", "shell", "pm", "disable-user", "--user", "0", "com.user.app"] in t["calls"]
    assert ["-s", "S", "shell", "pm", "uninstall", "-k", "--user", "0", "com.vendor.bloat"] in t["calls"]
    assert not [c for c in t["calls"] if "com.android.systemui" in c]
    msg = t["infos"][-1][1]
    assert "успешно 2, нет на телефоне 1, пропущено важных 1, ошибок 0" in msg and "com.android.systemui" in msg


def test_program_cache_in_settings(gui, monkeypatch, tmp_path):
    t = gui.t
    img = tmp_path / "cache" / "images"
    img.mkdir(parents=True, exist_ok=True)
    (img / "a.jpg").write_bytes(b"x" * 2_000_000)
    gui.show("settings")
    gui.show_sub("cache")
    pump(gui)
    assert "Изображения: 2.0 МБ" in gui.own_lbl.cget("text") and str(tmp_path) in gui.own_lbl.cget("text")
    t["answers"][:] = [False]
    gui.clear_own()
    assert img.exists()
    t["answers"][:] = [True]
    gui.clear_own()
    assert not img.exists() and "Освобождено: 2.0 МБ" in t["infos"][-1][1]
    assert "Изображения: 0 Б" in gui.own_lbl.cget("text")
    assert "Кэш программы очищен" in (tmp_path / "adb-manager.log").read_text(encoding="utf-8")


@pytest.mark.parametrize("lang", ["ru", "uz"])
def test_tools_tabs_fit_at_min_size(gui, lang):
    gui.cfg.update(lang=lang, font_size=app.LIMITS["font_size"][1])
    gui.apply_settings()
    gui.rebuild()
    gui.root.geometry("700x480")
    gui.show("tools")
    pump(gui)
    nb = gui.tools_nb
    assert nb.tk.call(nb, "identify", "tab", nb.winfo_width() - 3, 10) == ""  # the last tab ends inside


def png(tmp, name, size):
    path = str(tmp / name)
    tk.PhotoImage(width=size, height=size).write(path, format="png")
    return path


def test_overview_picture_once_and_messages(gui, monkeypatch):
    asked = []
    big = png(gui.t["tmp"], "phone.png", 300)
    monkeypatch.setattr(core, "device_image", lambda s: asked.append(s) or ("ok", big))
    gui.pics.clear()
    gui.show("overview")
    gui.load_info()
    pump(gui)
    img = gui.ov["pic"].cget("image")
    assert img and gui.ov["pic"].cget("text") == "" and asked == ["S"]
    assert max(gui.root.tk.call("image", "width", img), gui.root.tk.call("image", "height", img)) <= app.PIC
    gui.rebuild()  # new widgets, same session: not asked again
    gui.load_info()
    pump(gui)
    assert gui.ov["pic"].cget("image") and asked == ["S"]
    gui.pics["S"] = ("offline", None)
    gui.show_picture("S")
    assert gui.ov["pic"].cget("text") == "Нет изображения: нет подключения к интернету" and not gui.ov["pic"].cget("image")
    gui.pics["S"] = ("none", None)  # a plain phone shape and the model name instead of a bare text
    gui.show_picture("S")
    assert gui.ov["pic"].cget("text").startswith("Изображение не найдено") and gui.ov["pic"].cget("image")
    gui.show_devices([])
    assert gui.ov["pic"].cget("text") == "" and not gui.ov["pic"].cget("image")


def test_helper_missing_apk_message_once_list_still_works(gui):
    assert gui.panel is not None and gui.panel.title() == "Значки приложений недоступны"  # fixture's phone: no APK
    text = " ".join(w.cget("text") for w in walk(gui.panel._body) if w.winfo_class() == "TLabel")
    assert os.path.dirname(core.helper_apk()) in text and "без значков" in text and "adb-helper.apk" in text
    assert gui.tree.get_children() == ("com.user.app",) and gui.tree.set("com.user.app", "name") == "User"
    panel = gui.panel
    gui.helper.clear()
    gui.helper_ok.clear()
    gui.helper_fail.clear()
    gui.refresh()
    pump(gui)
    assert gui.helper_warned and gui.panel is panel  # once per session: not shown again (no new panel)


def test_helper_labels_and_icons_in_list(gui, monkeypatch, tmp_path):
    icon = png(tmp_path, "com.user.app.png", 96)
    monkeypatch.setattr(core, "helper_install", lambda s: (True, ""))
    monkeypatch.setattr(core, "helper_dump", lambda s, dest: ({"com.user.app": "Моё приложение"}, {"com.user.app": icon}))
    gui.helper.clear()
    gui.helper_ok.clear()
    gui.helper_fail.clear()
    gui.load_icons("S")
    pump(gui)
    assert gui.tree.set("com.user.app", "name") == "Моё приложение"
    img = gui.tree.item("com.user.app", "image")[0]
    assert gui.root.tk.call("image", "width", img) <= app.ICON + 1
    gui.q.set("моё")  # search finds the helper's label
    assert gui.tree.get_children() == ("com.user.app",)
    gui.q.set("")
    os.remove(icon)  # icons cache cleared: the image stays in memory, the list keeps working
    gui.fill()
    assert gui.tree.item("com.user.app", "image")


def test_overview_picture_unexpected_error_shows_message(gui, monkeypatch):
    def boom(s):
        raise http.client.IncompleteRead(b"")  # cut-off download: not an OSError
    monkeypatch.setattr(core, "device_image", boom)
    gui.pics.clear()
    gui.show("overview")
    gui.load_picture("S")
    pump(gui)
    assert gui.pics["S"] == ("error", None)
    assert gui.ov["pic"].cget("text") == "Нет изображения: сервер не ответил, попробуйте позже"


def test_overview_picture_of_other_phone_not_shown(gui, monkeypatch):
    gui.got_picture("OTHER", ("offline", None))
    assert gui.ov["pic"].cget("text") != "Нет изображения: нет подключения к интернету"


# --- v1.4.0: auto-detect, waiting overlay, all-caches report, bigger app list ---
NONE = (True, "List of devices attached\r\n")
ONE = TABLE["devices -l"]


def test_autodetect_plug_and_unplug(gui):
    t = gui.t
    assert [d[0] for d in gui.devs] == ["S"]
    t["table"]["devices -l"] = NONE  # unplugged
    gui.poll()
    pump(gui)
    assert gui.devs == [] and gui.dev.get() == "" and gui.dev_state() is None
    n = t["calls"].count(["devices", "-l"])
    gui.poll()  # nothing changed: no reload of the lists
    pump(gui)
    assert gui.devs == [] and t["calls"].count(["devices", "-l"]) == n + 1 and ["-s", "S", "shell", "dumpsys", "battery"] not in t["calls"][-3:]
    t["table"]["devices -l"] = ONE  # plugged in
    gui.poll()
    pump(gui)
    assert [d[0] for d in gui.devs] == ["S"] and gui.dev_state() == "device" and gui.pkgs
    assert any("S" in l and l[21:].startswith(app.t("poll.on", s="S")) for l in gui.loglines)


def test_autodetect_skips_while_busy_and_survives_adb_error(gui, monkeypatch):
    t = gui.t
    t["table"]["devices -l"] = NONE
    gui.busy = 1  # a long action runs
    n = len(t["calls"])
    gui.poll()
    pump(gui)
    assert len(t["calls"]) == n and gui.devs
    gui.busy = 0
    monkeypatch.setattr(core, "devices", lambda: (_ for _ in ()).throw(RuntimeError("adb server broke")))
    gui.poll()
    pump(gui)
    assert gui.devs and not gui.polling  # list kept, next check can run
    monkeypatch.setattr(core, "devices", lambda: (_ for _ in ()).throw(OSError("boom")))
    gui.poll()
    pump(gui)
    assert gui.devs and not gui.polling


def test_autodetect_result_dropped_if_task_started_meanwhile(gui):
    gui.busy = 1  # an answer arriving while a task runs
    gui.polled([])
    gui.busy = 0
    assert gui.devs


def spin(gui, ms, until=lambda: False):
    """Run the real Tk mainloop (worker threads post results with after()) for up to ms, or until() is true."""
    def check(left=ms):
        if until() or left <= 0:
            gui.root.quit()
        else:
            gui.root.after(20, check, left - 20)
    gui.root.after(20, check)
    gui.root.mainloop()


def real_threads(monkeypatch):
    monkeypatch.setattr(app.threading, "Thread", REAL_THREAD)


def test_overlay_shows_then_closes_when_helper_answers(gui, monkeypatch):
    real_threads(monkeypatch)
    go, seen = threading.Event(), []
    monkeypatch.setattr(core, "helper_install", lambda s: (go.wait(5), (True, "ok"))[1])
    monkeypatch.setattr(core, "helper_dump", lambda s, d: ({"com.user.app": "My App"}, {}))
    gui.helper.clear()
    gui.helper_ok.clear()
    gui.helper_fail.clear()
    gui.show("apps")
    gui.load_icons("S")
    pump(gui)
    assert gui.wait_for == "S" and gui.wait_box.winfo_ismapped()
    go.set()
    spin(gui, 3000, lambda: gui.wait_for is None)
    assert gui.wait_for is None and not gui.wait_box.winfo_ismapped()
    assert gui.tree.set("com.user.app", "name") == "My App"  # names arrived with the data


def test_helper_failure_is_asked_again_after_pause_or_refresh(gui, monkeypatch):
    real_threads(monkeypatch)
    calls = []
    monkeypatch.setattr(core, "helper_install", lambda s: (True, ""))
    monkeypatch.setattr(core, "helper_dump", lambda s, d: calls.append(s))  # None: gave nothing
    gui.helper.clear()
    gui.helper_ok.clear()
    gui.helper_fail.clear()
    gui.load_icons("S")
    spin(gui, 3000, lambda: "S" not in gui.helper_busy)
    gui.load_icons("S")  # right after the failure: not again (no loop on every refresh)
    spin(gui, 300, lambda: False)
    assert len(calls) == 1
    gui.load_icons("S", force=True)  # "Refresh data"
    spin(gui, 3000, lambda: len(calls) == 2 and "S" not in gui.helper_busy)
    assert len(calls) == 2
    monkeypatch.setattr(app, "ICON_RETRY", 0)  # the pause is over
    gui.load_icons("S")
    spin(gui, 3000, lambda: len(calls) == 3)
    assert len(calls) == 3


def test_overlay_time_limit_and_skip_button(gui, monkeypatch):
    real_threads(monkeypatch)
    go = threading.Event()
    monkeypatch.setattr(app, "ICON_WAIT", 0.8)
    monkeypatch.setattr(core, "helper_install", lambda s: (go.wait(5), (False, "missing"))[1])
    gui.helper.clear()
    gui.helper_ok.clear()
    gui.helper_fail.clear()
    gui.show("apps")
    gui.load_icons("S")
    gui.root.update()
    assert gui.wait_box.winfo_ismapped()
    # the overlay times out and logs it; core.log reaches loglines via self.later(), so wait for the line too
    spin(gui, 3000, lambda: gui.wait_for is None and any(app.t("wait.timeout", n=0.8) in l for l in gui.loglines))
    assert gui.wait_for is None and not gui.wait_box.winfo_ismapped()
    assert any(app.t("wait.timeout", n=0.8) in l for l in gui.loglines)
    monkeypatch.setattr(app, "ICON_WAIT", 60)  # skip button
    gui.helper.clear()
    gui.helper_ok.clear()
    gui.helper_fail.clear()
    gui.helper_busy.clear()  # the first run is still waiting for go: this test starts a new one
    gui.load_icons("S")
    gui.root.update()
    assert gui.wait_box.winfo_ismapped()
    skip = next(w for w in walk(gui.wait_box) if w.winfo_class() == "TButton")
    assert skip.cget("text") == app.t("wait.skip")
    skip.invoke()
    assert gui.wait_for is None and not gui.wait_box.winfo_ismapped()
    go.set()
    pump(gui)


def test_overlay_texts_both_languages():
    for lang in (0, 1):
        assert "..." in app.i18n.T["wait.text"][lang] and app.i18n.T["wait.skip"][lang]
    assert "Ikonkalarsiz" in app.i18n.T["wait.skip"][1] and "iltimos kutib turing" in app.i18n.T["wait.text"][1]


def used(kb):
    return (True, f"Filesystem     1K-blocks     Used Available Use% Mounted on\n/dev/x 128000000 {kb} 1 1% /data")


def test_clear_all_caches_report(gui):
    t = gui.t
    df = "-s S shell df -k /data"
    seq = [used(60_000_000), used(59_000_000)]
    gui.t["table"][df] = (True, "")
    calls = iter(seq)
    app.core.run, orig = (lambda args, adb=None, timeout=120: (t["calls"].append(args),
                          next(calls) if args[-3:] == ["df", "-k", "/data"] else (True, "Success"))[1]), app.core.run
    try:
        t["answers"][:] = [True]
        gui.clear_cache()
        pump(gui)
    finally:
        app.core.run = orig
    assert ["-s", "S", "shell", "pm", "trim-caches", "999G"] in t["calls"]
    text = t["infos"][-1][1]
    assert text == app.t("cache.report", x="1024.0 МБ".replace("1024.0", "1024.0"), y="61.4 ГБ", z="60.4 ГБ") or "1024.0" in text
    assert "61.4" in text and "60.4" in text and "МБ" in text
    assert not any("clear" in c for a in t["calls"] for c in a if c == "clear")  # no `pm clear`


def test_clear_all_caches_nothing_freed_is_zero_mb(gui, monkeypatch):
    seq = iter([used(60_000_000), used(60_000_000)])
    r = lambda args, adb=None, timeout=120: next(seq) if args[-3:] == ["df", "-k", "/data"] else (True, "Success")
    monkeypatch.setattr(core, "run", r)
    assert core.clear_all_caches("S")[2:] == (0, 61_440_000_000, 61_440_000_000)
    seq = iter([used(60_000_000), used(61_000_000)])  # the disk filled up meanwhile: never a negative number
    assert core.clear_all_caches("S")[2] == 0
    seq = iter([(True, ""), (True, "")])  # no df answer: no made-up numbers
    assert core.clear_all_caches("S")[2:] == (None, None, None)


def test_clear_all_caches_button_on_overview_and_failure(gui):
    t = gui.t
    gui.show("overview")
    btn = next(w for w in walk(gui.pages["overview"]) if w.winfo_class() == "TButton" and w.cget("text") == app.t("allcache.btn"))
    assert btn in gui.btns
    t["table"]["-s S shell pm trim-caches 999G"] = (False, "Error: nope")
    t["answers"][:] = [True]
    btn.invoke()
    pump(gui)
    assert t["infos"][-1][0] == "error"  # failure shown, no report


@pytest.mark.parametrize("lang", ["ru", "uz"])
def test_app_list_bigger_and_not_clipped(gui, lang):
    gui.cfg.update(lang=lang, font_size=app.LIMITS["font_size"][1])
    gui.apply_settings()
    gui.rebuild()
    gui.root.geometry("700x480")
    gui.show("apps")
    pump(gui)
    f = gui.fonts["tree"]
    assert app.ICON == 48 and f.cget("size") > gui.fonts["bold"].cget("size") - 7
    assert int(gui.style.lookup("Apps.Treeview", "rowheight")) >= app.ICON + 8
    assert gui.tree.winfo_height() > 60 and gui.tree.winfo_rootx() + gui.tree.winfo_width() <= gui.root.winfo_rootx() + gui.root.winfo_width()
    need = {"size": app.t("mb", n=999.9), "state": max((app.t("st." + k) for k in ("enabled", "disabled", "removed")), key=f.measure)}
    assert "state" not in gui.tree["displaycolumns"] and "ver" not in gui.tree["displaycolumns"]  # added only through "Columns"
    for col, text in need.items():
        assert gui.tree.column(col, "width") >= f.measure(text) + 8, col
    assert gui.tree.column("name", "width") >= 60 and gui.tree.column("pkg", "width") >= 60  # still room to read
    sb = next(w for w in walk(gui.tree.master) if w.winfo_class() == "TScrollbar")  # tester: it was pushed out of the window
    right = gui.root.winfo_rootx() + gui.root.winfo_width()
    assert sb.winfo_ismapped() and sb.winfo_rootx() + sb.winfo_width() <= right
    shown = [c for c in gui.tree["displaycolumns"]]
    assert "name" in shown and "pkg" in shown and "size" in shown
    assert gui.tree.winfo_width() >= sum(gui.tree.column(c, "width") for c in shown) + gui.tree.column("#0", "width") - 2


def test_picture_not_found_shows_silhouette_and_name(gui):
    gui.ov["device.sub"].config(text="Pixel 7")
    gui.pics["S"] = ("none", None)
    gui.show_picture("S")
    assert str(gui.ov["pic"].cget("compound")) == "top" and gui.ov["pic"].cget("image")
    assert app.t("img.none") in gui.ov["pic"].cget("text") and "Pixel 7" in gui.ov["pic"].cget("text")
    gui.pics["S"] = ("offline", None)
    gui.show_picture("S")
    assert not gui.ov["pic"].cget("image") and gui.ov["pic"].cget("text") == app.t("img.offline")


def test_autodetect_keeps_unauthorized_selection(gui):
    two = (True, "List of devices attached\r\nS device product:p model:M transport_id:1\r\nU unauthorized transport_id:2\r\n")
    gui.t["table"]["devices -l"] = two
    gui.refresh()
    pump(gui)
    gui.dev.current(1)  # a phone that is not authorized yet: serial() is None
    gui.t["table"]["devices -l"] = (True, two[1].replace("U unauthorized", "U device"))
    gui.poll()
    pump(gui)
    assert gui.dev.current() == 1 and gui.dev_state() == "device"  # the selection must not jump to the first phone


def test_recent_empty_state_hides_after_first_action(gui):
    assert gui.recent_empty.winfo_manager() == "place"
    gui.add_recent("2026-12-09 21:06:03  Разблокировать экран: OK")
    assert gui.recent_empty.winfo_manager() == ""


def test_suspects_window_deletes_for_good(gui):
    t = gui.t
    t["table"]["-s S shell pm list packages -3 -i"] = (True, "package:com.user.app  installer=null")
    gui.suspects()
    pump(gui)
    tree = next(w for w in walk(gui.panel._body) if w.winfo_class() == "Treeview")
    assert tree.get_children() == ("com.user.app",) and "не из магазина" in tree.set("com.user.app", "why")
    tree.event_generate("<Button-1>", x=5, y=tree.bbox("com.user.app")[1] + 3)
    pump(gui)
    assert tree.set("com.user.app", "chk") == "☑"


UNUSED_CMD = ("-s S shell for p in $(pm list packages -3 | cut -d: -f2); do "
              "echo \"$p $(am get-standby-bucket $p 2>/dev/null)\"; done")


def test_unused_window_lists_unused(gui):
    t = gui.t
    t["table"][UNUSED_CMD] = (True, "com.user.app 50\ncom.busy.app 20\n")  # 50=never, 20=active
    gui.unused_window()
    pump(gui)
    tree = next(w for w in walk(gui.panel._body) if w.winfo_class() == "Treeview")
    assert tree.get_children() == ("com.user.app",) and "ни разу" in tree.set("com.user.app", "why")
    tree.event_generate("<Button-1>", x=5, y=tree.bbox("com.user.app")[1] + 3)
    pump(gui)
    assert tree.set("com.user.app", "chk") == "☑"


def test_unused_window_unsupported_closes_with_message(gui):
    t = gui.t
    t["table"][UNUSED_CMD] = (True, "com.user.app \ncom.other \n")  # no bucket number: Android 8 or older
    gui.unused_window()
    pump(gui)
    assert gui.panel is None and "Android 9" in t["infos"][-1][1]


def test_helper_cache_from_last_session_shown_and_kept_on_failure(gui, monkeypatch, tmp_path):
    """Icons came and went: each start waited for the helper, and a failed run left the list without icons."""
    real_threads(monkeypatch)
    monkeypatch.setattr(core, "data_dir", lambda: str(tmp_path))
    dest = os.path.join(core.cache_dir("icons"), "S")
    os.makedirs(dest)
    with open(os.path.join(dest, "index.json"), "w") as f:
        f.write('{"version": 1, "apps": {"com.user.app": "Saved"}}')
    go = threading.Event()
    monkeypatch.setattr(core, "helper_install", lambda s: (True, ""))
    monkeypatch.setattr(core, "helper_dump", lambda s, d: go.wait(5) and None)  # gives nothing
    gui.helper.clear()
    gui.helper_ok.clear()
    gui.helper_fail.clear()
    gui.helper_ok.clear()
    gui.helper_fail.clear()
    gui.load_icons("S")
    assert gui.helper["S"][0] == {"com.user.app": "Saved"}  # at once, before the helper answers
    go.set()
    spin(gui, 3000, lambda: "S" not in gui.helper_busy)
    assert gui.helper["S"][0] == {"com.user.app": "Saved"}  # failure keeps it
    assert "S" not in gui.helper_ok  # and the helper is asked again later


def test_unreadable_icon_is_read_again_later(gui, tmp_path):
    p = str(tmp_path / "a.png")
    assert gui.image(p, 48) is None
    tk.PhotoImage(width=4, height=4).write(p, format="png")
    assert gui.image(p, 48) is not None  # a missing file is not remembered as "no image"


def test_new_windows_open_and_work(gui, monkeypatch):
    """Every new page and window is built and filled with a fake phone; any Tk or code error fails here."""
    t = gui.t
    errors = []
    gui.root.report_callback_exception = lambda *a: errors.append(a)
    t["table"]["-s S shell pm list packages -3"] = (True, "package:com.user.app\n")
    gui.show("diag")
    gui.run_check()
    pump(gui)
    assert gui.chk.get_children()
    gui.run_network()
    gui.run_sensors()
    gui.read_speed()
    gui.apply_animation("0.5")
    gui.toggle_monitor()
    pump(gui)
    assert gui.mon_on
    gui.toggle_monitor()
    assert not gui.mon_on and gui.mon_job is None
    gui.run_report()
    gui.storage_window()
    gui.permissions_window()
    gui.permissions_window("com.user.app")
    gui.history_window()
    gui.guide()
    pytest.importorskip("segno")
    monkeypatch.setattr(app.tools, "qr_pair", lambda *a, **k: (False, "x"))
    gui.qr_window()
    pump(gui)
    assert not errors and gui.panel is not None  # each opens in the one side panel (drawer), replacing the last


def test_full_uninstall_keeps_apk_copy_and_history(gui, monkeypatch):
    t = gui.t
    monkeypatch.setattr(app.tools, "apk_copy", lambda s, p: (False, [], "no space"))
    gui.tree.selection_set("com.user.app")
    t["answers"][:] = [True]
    gui.do("uninstall")
    pump(gui)
    assert not any("uninstall" in c for c in t["calls"]) and t["infos"][-1][0] == "error"  # no copy: not deleted
    monkeypatch.setattr(app.tools, "apk_copy", lambda s, p: (True, ["x.apk"], ""))
    gui.tree.selection_set("com.user.app")
    t["answers"][:] = [True]
    gui.do("uninstall")
    pump(gui)
    assert ["-s", "S", "shell", "pm", "uninstall", "com.user.app"] in t["calls"]
    assert [(e["action"], e["pkg"], e["apk"]) for e in app.tools.history()] == [("full", "com.user.app", ["x.apk"])]


def test_picture_falls_back_to_the_phone_screen(gui, monkeypatch):
    def shot(serial, dest):
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        img = app.tk.PhotoImage(width=108, height=240)
        img.put("#ff0000", to=(0, 0, 108, 240))
        img.write(dest, format="png")
        return True, ""
    monkeypatch.setattr(core, "device_image", lambda s: ("none", None))
    monkeypatch.setattr(core, "screen_png", shot)
    gui.pics.clear()
    gui.load_picture("S")
    pump(gui)
    assert gui.pics["S"][0] == "live" and gui.ov["pic"].cget("image") and gui.ov["pic"].cget("text") == "Экран телефона"
    gui.refresh_screen()
    pump(gui)
    assert gui.ov["pic"].cget("image")


@pytest.mark.parametrize("lang", ["ru", "uz"])
def test_diag_and_files_fit_at_min_size(gui, lang):
    gui.cfg.update(lang=lang, font_size=app.LIMITS["font_size"][1])
    gui.apply_settings()
    gui.rebuild()
    gui.root.geometry("700x480")
    for page, tabs in (("diag", 3), ("files", 1), ("devices", 1), ("journal", 1), ("apps", 1), ("tools", 4)):
        gui.show(page)
        for i in range(tabs):
            nb = {"diag": gui.diag_nb, "tools": gui.tools_nb}.get(page)
            if nb:
                nb.select(i)
            pump(gui)
            for b in gui.btns:
                if b.winfo_viewable():
                    bottom = b.winfo_rooty() + b.winfo_height() - gui.root.winfo_rooty()
                    right = b.winfo_rootx() + b.winfo_width() - gui.root.winfo_rootx()
                    assert b.winfo_width() >= b.winfo_reqwidth() and bottom <= 480 and right <= 700, (page, i, b.cget("text"))
