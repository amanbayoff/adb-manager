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
    monkeypatch.setattr(app.messagebox, "showerror", lambda *a, **k: infos.append(a))
    a = app.App(root)
    a.t = dict(root=root, calls=calls, asks=asks, infos=infos, answers=answers, tmp=tmp_path)
    pump(a)
    yield a
    root.destroy()


def pump(a):
    for _ in range(5):
        a.root.after(30)
        a.root.update()


def test_smoke_list_search_uninstall_theme(gui):
    t = gui.t
    assert gui.serial() == "S" and gui.status.cget("text") == "Подключено"
    assert gui.tree.get_children() == ("com.user.app",)
    gui.kind.set("Все")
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
    assert len(t["asks"]) == 1
    assert ["-s", "S", "shell", "pm", "uninstall", "-k", "--user", "0", "com.vendor.bloat"] in t["calls"]
    log = (t["tmp"] / "adb-manager.log").read_text(encoding="utf-8")
    assert "Удаление com.vendor.bloat: OK" in log and "успешно 1 из 1" in gui.logbox.get("1.0", "end")

    # critical app: second warning; "no" there means nothing runs
    gui.q.set("")
    gui.tree.selection_set("com.android.systemui")
    t["asks"].clear()
    t["answers"][:] = [True, False]
    n = len(t["calls"])
    gui.do("disable")
    pump(gui)
    assert len(t["asks"]) == 2 and "ВНИМАНИЕ" in t["asks"][1] and len(t["calls"]) == n

    # restore never asks
    t["asks"].clear()
    gui.tree.selection_set("com.gone")
    gui.do("restore")
    pump(gui)
    assert not t["asks"] and ["-s", "S", "shell", "cmd", "package", "install-existing", "com.gone"] in t["calls"]

    gui.toggle_theme()
    assert json.load(open(app.SETTINGS))["theme"] == "dark"
    assert gui.logbox.cget("bg") == app.THEMES["dark"]["field"]
    assert gui.style.lookup("Treeview", "background") == app.THEMES["dark"]["field"]
    assert str(gui.btns[0].instate(["!disabled"]))


def test_theme_reaches_open_dropdown(gui):
    lb = gui.root.tk.eval(f"ttk::combobox::PopdownWindow {gui.kind}") + ".f.l"
    gui.toggle_theme()
    assert gui.root.tk.call(lb, "cget", "-background") == app.THEMES["dark"]["field"]


@pytest.mark.parametrize("content", ["{broken", "[]", '"dark"'])
def test_bad_settings_file(gui, content):
    with open(app.SETTINGS, "w", encoding="utf-8") as f:
        f.write(content)
    top = tk.Toplevel(gui.root)
    a = app.App(top)  # must not crash
    assert isinstance(a.cfg, dict) and a.style.lookup("Treeview", "background") == app.THEMES["light"]["field"]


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
    gui.kind.set("Все")
    gui.load()
    gui.kind.set("Пользовательские")  # user switched back before "Все" arrived
    pending.pop()()
    pump(gui)
    assert gui.tree.get_children() == ("com.user.app",)  # old list stays until the right one arrives


def test_action_without_device_explains(gui):
    gui.devs = []
    gui.dev.set("")
    gui.do("uninstall")
    assert "Нет подключённого устройства" in gui.t["infos"][-1][1]


def test_worker_error_logged_and_buttons_back(gui):
    def boom():
        raise RuntimeError("adb exploded")
    gui.task(boom, lambda r: pytest.fail("done must not run"))
    pump(gui)
    assert "Ошибка: adb exploded" in gui.logbox.get("1.0", "end")
    assert gui.btns[0].instate(["!disabled"])


def test_real_thread_under_mainloop(gui, monkeypatch):
    monkeypatch.setattr(app.threading, "Thread", __import__("threading").Thread)
    gui.root.after(10, gui.refresh)
    gui.root.after(1500, gui.root.quit)
    gui.root.mainloop()
    assert gui.tree.get_children() == ("com.user.app",) and gui.busy == 0
