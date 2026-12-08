"""GUI smoke tests with a fake adb. Skipped when there is no display (Linux: run under xvfb-run)."""
import json
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
tk = pytest.importorskip("tkinter")
import adbcore as core  # noqa: E402
import app  # noqa: E402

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
    monkeypatch.setattr(core, "check_update", lambda current=None: None)
    monkeypatch.setattr(core, "base_dir", lambda: str(tmp_path))
    monkeypatch.setattr(app, "SETTINGS", str(tmp_path / "settings.json"))
    monkeypatch.setattr(app.threading, "Thread", SyncThread)
    answers = []
    monkeypatch.setattr(app.messagebox, "askyesno", lambda t, m, **k: asks.append(t) or answers.pop(0))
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


def pump(a):
    for _ in range(5):
        a.root.after(30)
        a.root.update()


def test_smoke_list_search_uninstall_theme(gui):
    t = gui.t
    assert gui.serial() == "S" and gui.status.cget("text") == "Подключено."
    assert gui.dev.get() == "Pixel 7 • S" and gui.state_lbl.cget("text") == "● Подключено"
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


def test_confirm_wording(gui, monkeypatch):
    seen = ask_log(monkeypatch, False)
    gui.tree.selection_set("com.user.app")
    gui.do("uninstall")
    gui.do("disable")
    (t1, m1, _), (t2, m2, _) = seen
    assert "для пользователя" not in m1 + m2
    assert m1.startswith("Удалить выбранные приложения (1)?") and "«Восстановить»" in m1 and "«Включить»" not in m1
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
    t["table"]["-s S shell pm uninstall -k --user 0 com.user.app"] = (True, "Failure [DELETE_FAILED_USER_RESTRICTED]")
    gui.tree.selection_set("com.user.app")
    gui.do("uninstall")
    pump(gui)
    kind, title, msg = t["infos"][-1]
    assert kind == "error" and "DELETE_FAILED_USER_RESTRICTED" in msg and "Не удалось: 1." in msg
    assert "ОШИБКА: Failure [DELETE_FAILED_USER_RESTRICTED]" in gui.logbox.get("1.0", "end")
    # phone unplugged: error dialog, then the device list is refreshed
    t["table"]["-s S shell pm uninstall -k --user 0 com.user.app"] = (False, "adb: device 'S' not found")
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
    assert gui.state_lbl.cget("text") == "● Нет разрешения"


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
    monkeypatch.setattr(app.filedialog, "askopenfilenames", lambda **k: ("/x/Мои файлы/base.apk", "/x/split_a.apk"))
    ask_log(monkeypatch, True)
    gui.install()
    pump(gui)
    assert ["-s", "S", "install-multiple", "-r", "/x/Мои файлы/base.apk", "/x/split_a.apk"] in gui.t["calls"]
    ask_log(monkeypatch, False)
    gui.install()
    pump(gui)
    assert ["-s", "S", "install", "-r", "/x/split_a.apk"] in gui.t["calls"]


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
    cols = sum(gui.tree.column(c, "width") for c in gui.tree["columns"])
    assert cols <= gui.tree.winfo_width(), "last column («Состояние») cut off"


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


def test_tools_info_and_size(gui):
    t = gui.t
    t["table"]["-s S shell getprop"] = (True, "[ro.product.model]: [Pixel 7]\n")
    t["table"]["-s S shell wm size"] = (True, "Physical size: 1080x2400")
    gui.show("tools")
    gui.load_info()  # the overview (start page) already loaded it with the default table
    pump(gui)
    assert "Модель: Pixel 7" in gui.info.cget("text") and gui.size.get() == "1080x2400"
    gui.set_size("abc")
    assert t["infos"][-1][0] == "Размер экрана" and ["-s", "S", "shell", "wm", "size", "abc"] not in t["calls"]
    t["answers"][:] = [False, True]
    gui.set_size("720x1280")  # "no": nothing runs
    gui.set_size("720x1280")
    pump(gui)
    assert t["calls"].count(["-s", "S", "shell", "wm", "size", "720x1280"]) == 1
    assert "Размер экрана 720x1280: OK" in gui.logbox.get("1.0", "end")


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


def test_size_accepts_cyrillic_x(gui):
    t = gui.t
    t["answers"][:] = [True]
    gui.set_size("720Х1280")  # Russian layout
    pump(gui)
    assert ["-s", "S", "shell", "wm", "size", "720x1280"] in t["calls"]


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
    monkeypatch.setattr(app, "MAX_LINES", 10)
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
        assert gui.serial() == "S" and gui.state_lbl.cget("text") == "● Ulangan" and gui.addr.get() == "1.2.3.4"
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
    assert gui.dev.current() == 1 and gui.state_lbl.cget("text") == "● Нет разрешения"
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
    assert labels == ["Удалить", "Восстановить", "Отключить", "Включить", "Сохранить APK"]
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
    assert tabs == ["Основные", "Дополнительно", "Информация", "Терминал"]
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
    assert ["-s", "S", "shell", "pm", "trim-caches", "999G"] in t["calls"] and t["infos"][-1][1] == "Кэш очищен."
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
