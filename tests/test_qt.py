"""2.0 window tests (PySide6, offscreen) with a fake adb. Skipped where PySide6 is not installed."""
import json
import os
import sys
import threading

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")
from PySide6.QtCore import QPoint, Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication, QLabel  # noqa: E402

import adbcore as core  # noqa: E402
import i18n  # noqa: E402
import main_qt  # noqa: E402
from common import ACCENTS, DEFAULTS  # noqa: E402
from qtui import config, overview, theme, window  # noqa: E402

A, B = ("A", "device", "Galaxy A52"), ("192.168.1.5:5555", "device", "Pixel 7")


@pytest.fixture(scope="session")
def qapp():
    app = QApplication.instance() or QApplication([])
    app.setStyle("Fusion")
    return app


@pytest.fixture
def make(qapp, monkeypatch, tmp_path):
    wins = []
    monkeypatch.setattr(core, "data_dir", lambda: str(tmp_path))
    monkeypatch.setattr(core, "find_adb", lambda base=None: "/fake/adb")
    monkeypatch.setattr(core, "devices", lambda: [A])
    monkeypatch.setattr(core, "run", lambda *a, **k: (True, ""))
    monkeypatch.setattr(window, "POLL", 0)

    def new(**cfg):
        if cfg:
            (tmp_path / "settings.json").write_text(json.dumps(cfg))
        w = window.Window()
        wins.append(w)
        w.resize(1180, 760)
        w.show()
        qapp.processEvents()
        return w
    yield new
    for w in wins:
        w.close()
        w.deleteLater()
    qapp.processEvents()
    i18n.LANG = "ru"


def wait(cond, ms):
    for _ in range(ms // 10):
        if cond():
            return True
        QTest.qWait(10)
    return cond()


def press(w, i=-1):
    """Button i of the message on screen; the last one is the main one."""
    assert w.dialog, "no message"
    QTest.mouseClick(w.dialog.buttons[i], Qt.MouseButton.LeftButton)


def saved(tmp_path):
    return json.loads((tmp_path / "settings.json").read_text())


def texts(w):
    QApplication.processEvents()
    return [x.text() for x in w.findChildren(QLabel) if x.isVisible()]


def test_every_page_opens_in_both_languages_and_themes(make, qapp):
    for lang in i18n.LANGS:
        for mode in ("light", "dark"):
            w = make(lang=lang, theme=mode)
            for key, _ in window.NAV:
                QTest.mouseClick(w.nav[key], Qt.MouseButton.LeftButton)
                assert w.page == key and w.nav[key].isChecked()
                assert sum(n.isChecked() for n in w.nav.values()) == 1
                assert t_in(w, "nav." + key)
            assert not w.grab().isNull()


def t_in(w, key):
    return i18n.t(key) in texts(w)


def test_settings_work_at_once_and_are_saved(make, qapp, tmp_path):
    w = make(theme="light", lang="ru", wifi=["1.2.3.4"])
    w.show_page("settings")
    p = w.pages["settings"]
    p.lang.setCurrentIndex(p.lang.findData("uz"))
    qapp.processEvents()
    assert w.page == "settings" and t_in(w, "nav.settings") and i18n.LANG == "uz"
    p = w.pages["settings"]
    p.theme.setCurrentIndex(p.theme.findData("dark"))
    qapp.processEvents()
    assert theme.C["mica"] == theme.DARK["mica"]
    QTest.mouseClick(w.pages["settings"].swatches[ACCENTS[3]], Qt.MouseButton.LeftButton)
    qapp.processEvents()
    assert w.pages["settings"].swatches[ACCENTS[3]].isChecked()
    c = saved(tmp_path)
    assert (c["lang"], c["theme"], c["accent"]) == ("uz", "dark", ACCENTS[3])
    assert c["wifi"] == ["1.2.3.4"]  # keys of 1.x that this window does not know stay


def test_broken_settings_fall_back(make, tmp_path):
    for text in ("[]", "{", '{"theme": 5, "lang": "xx", "accent": "red", "alpha": 0, "font_size": 99}'):
        (tmp_path / "settings.json").write_text(text)
        c = config.load()
        assert c["theme"] == DEFAULTS["theme"] and c["lang"] == DEFAULTS["lang"] and c["accent"] == DEFAULTS["accent"]
        assert c["alpha"] >= 50 and c["font_size"] <= 10
    (tmp_path / "settings.json").write_text('{"dark": true}')
    assert config.load()["theme"] == "dark"


def test_phone_choice(make):
    w = make()
    w.set_devices([])
    assert w.serial is None and i18n.t("guide.btn") in w.pick.toolTip()
    w.set_devices([("X", "unauthorized", ""), A])
    assert w.serial == "A"  # the ready one, not the first
    w.set_devices([A, B])
    w.choose(B[0])
    w.set_devices([B, A])
    assert w.serial == B[0] and "Wi" in w.pick_state.text()
    w.device_menu()
    assert len([a for a in w.popup.actions() if not a.isSeparator()]) == 4
    w.popup.close()
    w.set_devices([A])  # the chosen phone is gone
    assert w.serial == "A"
    w.set_devices([], "adb broke")
    assert "adb broke" in w.pick.toolTip()


def test_poll_runs_in_a_thread_and_survives_errors(make, qapp, monkeypatch):
    w = make()
    seen = []
    monkeypatch.setattr(core, "devices", lambda: seen.append(threading.current_thread()) or [A])
    w.poll()
    assert wait(lambda: w.devs == [A], 3000)
    assert seen[0] is not threading.main_thread() and not w.polling

    def bad():
        raise RuntimeError("boom")
    monkeypatch.setattr(core, "devices", bad)
    w.poll()
    assert wait(lambda: "boom" in w.dev_error, 3000)
    assert not w.polling and w.devs == []


def test_no_adb(make, monkeypatch):
    w = make()
    monkeypatch.setattr(core, "find_adb", lambda base=None: None)
    core.ADB = None
    w.poll()
    assert i18n.t("adb.missing") in w.pick.toolTip()


def test_dialog_only_yes_acts(make, qapp):
    w, hits = make(), []

    def ask(danger):
        w.ask("Q", "text", "Yes", lambda: hits.append(1), danger=danger)
        return w.dialog.buttons
    no, _ = ask(True)
    assert no.hasFocus() or w.dialog.focusWidget() is no  # Enter on a dangerous question must not confirm
    QTest.keyClick(no, Qt.Key.Key_Escape)
    assert w.dialog is None and not hits
    no, _ = ask(True)
    QTest.keyClick(no, Qt.Key.Key_Return)
    assert w.dialog is None and not hits
    _, yes = ask(False)
    QTest.mouseClick(yes, Qt.MouseButton.LeftButton)
    assert hits == [1] and w.dialog is None


def test_messages_wait_for_each_other(make, qapp):
    w = make()
    w.info("One", "x")
    w.info("Two", "\n".join(str(i) for i in range(200)))
    assert w.dialog.title == "One"
    press(w)
    assert wait(lambda: w.dialog and w.dialog.title == "Two", 1000)
    qapp.processEvents()
    assert w.dialog.f.height() <= w.height()  # a long text scrolls, the button stays reachable
    press(w)
    qapp.processEvents()
    assert w.dialog is None


def test_panel_one_at_a_time(make, qapp):
    w, closed = make(), []
    p = w.panel("One", closed=lambda: closed.append(1))
    w.guide()
    assert closed == [1] and w.overlay is not p and t_in(w, "guide.1")
    w.resize(800, 560)
    qapp.processEvents()
    assert w.overlay.size() == w.size() and w.overlay.f.geometry().right() <= w.width()
    QTest.mouseClick(w.overlay, Qt.MouseButton.LeftButton, pos=QPoint(5, 5))  # click beside the panel
    assert w.overlay is None


def test_narrow_window_shows_icons_only(make, qapp):
    w = make()
    assert w.nav_box.width() == 248
    w.resize(800, 560)
    qapp.processEvents()
    assert w.nav_box.width() == 56 and not w.pick_text.isVisible()
    assert w.nav["apps"].toolTip() == i18n.t("nav.apps")


def test_search_opens_page(make, qapp):
    w = make()
    w.search.setText(i18n.t("nav.files")[:3].lower())
    QTest.keyClick(w.search, Qt.Key.Key_Return)
    qapp.processEvents()
    assert w.page == "files" and w.search.text() == ""


def test_colors_are_readable():
    for dark in (False, True):
        for a in ACCENTS:
            theme.use(dark, a)
            assert theme.contrast(theme.C["acc"], theme.C["onacc"]) >= 4.5, (dark, a)
        for k in ("ok", "warn", "hard", "err"):
            assert theme.contrast(theme.C[k], theme.C[k + "bg"]) >= 4.5, (dark, k)
        assert theme.contrast(theme.C["dim"], theme.C["mica"]) >= 4.5


def test_all_icons_exist():
    src = "".join(open(os.path.join(os.path.dirname(main_qt.__file__), "qtui", f), encoding="utf-8").read() for f in ("window.py", "pages.py", "widgets.py"))
    names = {ic for _, ic in window.NAV}
    import re
    names |= set(re.findall(r'(?:icon|pix|setting)\("(\w+)"', src)) | set(re.findall(r'button\([^\n]*?, "(\w+)"', src))
    for n in names:
        assert os.path.isfile(os.path.join(os.path.dirname(main_qt.__file__), "qtui", "icons", n + ".svg")), n


def test_title_bar_place(make, qapp):
    """Our title row starts at the very top; on Windows it lies in the native title bar, clear of the three buttons."""
    w = make()
    QTest.qWait(200)
    assert w.main.geometry() == w.rect()
    bar = w.search.parentWidget()
    assert bar.mapTo(w, QPoint(0, 0)) == QPoint(0, 0)
    assert w.search.geometry().bottom() < bar.height() and w.search.y() >= 0
    if QApplication.platformName() == "windows":
        assert w.windowHandle().safeAreaMargins().top() > 0  # the client area really reaches into the title bar
        assert w.search.geometry().right() <= w.width() - 140
        assert abs(w.frameGeometry().top() - w.geometry().top()) < 10  # a second, native title bar would be about 30 px; the frame is 1-2
        assert theme.font_family().startswith("Segoe UI")


# --- the phone: actions, overview, devices ---
@pytest.fixture
def adb(monkeypatch):
    """Every adb call of the window, newest last; answer.append((substring, (ok, text))) sets answers."""
    calls, answer = [], []

    def run(args, **k):
        calls.append(" ".join(args))
        return next((a for part, a in reversed(answer) if part in calls[-1]), (True, ""))
    run.calls, run.answer = calls, answer
    return run


def idle(w):
    assert wait(lambda: not w.busy, 5000)


def test_phone_actions_menu(make, monkeypatch, adb):
    w = make()
    monkeypatch.setattr(core, "run", adb)
    w.set_devices([A])
    w.power_menu(w.pages["overview"].power)
    acts = {a.text(): a for a in w.popup.actions() if a.isEnabled() and not a.isSeparator()}
    assert list(acts) == [i18n.t(k) for k in ("pw.on", "pw.off", "reboot.normal", "reboot.recovery", "reboot.bootloader",
                                              "reboot.fastboot", "pw.shutdown")]
    acts[i18n.t("pw.on")].trigger()
    idle(w)
    acts[i18n.t("pw.off")].trigger()
    idle(w)
    assert [c.split()[-1] for c in adb.calls if "keyevent" in c] == ["224", "223"]
    for key, cmd in (("reboot.normal", "-s A reboot"), ("reboot.fastboot", "-s A reboot fastboot"), ("pw.shutdown", "-s A shell reboot -p")):
        acts[i18n.t(key)].trigger()
        press(w, 0)  # «Cancel»
        assert cmd not in adb.calls and not w.busy
        acts[i18n.t(key)].trigger()
        press(w)
        idle(w)
        assert adb.calls.count(cmd) == 1
    w.popup.close()


def test_power_off_result(monkeypatch):
    monkeypatch.setattr(core, "run", lambda *a, **k: (False, ""))  # the link broke because the phone went off
    assert core.power_off("A") == (True, "")
    monkeypatch.setattr(core, "run", lambda *a, **k: (False, "error: device offline"))
    assert core.power_off("A")[0] is False


def test_no_phone_no_action(make, monkeypatch, adb):
    monkeypatch.setattr(core, "device_image", lambda s: ("none", None))  # no screen capture in the background
    monkeypatch.setattr(core, "screen_png", lambda *a: None)
    w = make()
    w.poll()
    assert wait(lambda: w.devs == [A], 3000)
    w.set_devices([("A", "unauthorized", "")])
    monkeypatch.setattr(core, "run", adb)
    for fn in (lambda: w.power_menu(w.pick), w.screenshot, w.clear_cache, w.install, w.shutdown, w.dump_log):
        fn()
        assert w.dialog.text == i18n.t("hint.unauthorized")
        press(w)
    assert not adb.calls


def test_failed_action_is_shown(make, monkeypatch, adb):
    w = make()
    w.set_devices([A])
    monkeypatch.setattr(core, "run", adb)
    adb.answer.append(("keyevent", (False, "error: device 'A' not found")))
    w.press("pw.on", core.WAKE)
    idle(w)
    assert w.dialog.text == i18n.t("phone.gone")
    row = next(r for r in map(overview.recent, reversed(w.loglines)) if r)
    assert row[1:] == (i18n.t("pw.on"), False)
    assert i18n.t("pw.on") in texts(w) and i18n.t("st.err") in texts(w)


def test_buttons_are_off_during_a_task(make):
    w, go = make(), threading.Event()
    w.set_devices([A])
    p = w.pages["overview"]
    w.task(go.wait, busy="x")
    assert not p.power.isEnabled() and p.again.isEnabled() and "x" in w.status.text()
    w.set("lang", "uz")  # the rebuild waits for the task
    QTest.qWait(50)
    assert w.pages["overview"] is p
    go.set()
    idle(w)
    assert wait(lambda: w.pages["overview"] is not p, 2000)
    assert w.pages["overview"].power.isEnabled() and w.status.text() == ""


def test_overview_shows_the_phone(make, monkeypatch, tmp_path):
    from PySide6.QtGui import QImage
    values = dict(model="Samsung Galaxy A52", android="14", sdk="34", serial="R58", rom="UP1A")
    monkeypatch.setattr(core, "device_info", lambda s: [(k, values.get(k, "—")) for k, _ in core.PROPS])
    monkeypatch.setattr(core, "battery", lambda s: 82)
    monkeypatch.setattr(core, "storage", lambda s: (96e9, 128e9))
    monkeypatch.setattr(core, "device_image", lambda s: ("none", None))
    shots = []

    def shot(s, dest):
        pm = QImage(108, 240, QImage.Format.Format_RGB32)
        pm.fill(Qt.GlobalColor.red)
        shots.append(dest)
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        return pm.save(dest), ""
    monkeypatch.setattr(core, "screen_png", shot)
    w = make()
    w.set_devices([A])
    assert wait(lambda: "82 %" in texts(w) and w.pics.get("A", ("",))[0] == "live", 3000)
    p = w.pages["overview"]
    assert {"Samsung Galaxy A52", "14", "SDK 34", "R58", "USB"} <= set(texts(w))
    assert p.card["storage"][3].value() == 75 and w.pick.toolTip().startswith("Samsung Galaxy A52")
    from qtui.widgets import Phone
    QTest.mouseClick(p.pic.findChildren(Phone)[-1], Qt.MouseButton.LeftButton)
    assert wait(lambda: len(shots) == 2, 2000)
    w.resize(800, 560)
    QTest.qWait(30)
    assert p.wide is False and p.cards.getItemPosition(p.cards.indexOf(p.card["battery"][0]))[:2] == (1, 0)
    w.set_devices([])
    assert "82 %" not in texts(w) and w.pics == {}


def test_recent_actions():
    log = "2026-01-02 10:24:05  "
    assert overview.recent(log + "Install x: OK") == ("10:24", "Install x", True)
    assert overview.recent(log + "Install x: " + i18n.t("fail", e="no space")) == ("10:24", "Install x", False)
    assert overview.recent(log + "Started") is None


def test_install_split_question(make, monkeypatch):
    w, got = make(), []
    w.set_devices([A])
    monkeypatch.setattr(core, "install_apk", lambda s, *f: got.append(f) or (True, ""))
    monkeypatch.setattr(w, "open_files", lambda *a: ["/x/a.apk", "/x/b.apk"])
    w.install()
    press(w, 0)
    assert not got and not w.busy
    w.install()
    press(w, 1)  # parts of one app
    idle(w)
    assert got == [("/x/a.apk", "/x/b.apk")]
    press(w)
    monkeypatch.setattr(window.tools, "install_file", lambda s, f: got.append(f) or (f.endswith("a.apk"), "INSTALL_FAILED"))
    w.install()
    press(w, 2)
    idle(w)
    assert got[1:] == ["/x/a.apk", "/x/b.apk"] and "✓ a.apk" in w.dialog.text and "✗ b.apk" in w.dialog.text


def test_devices_page(make, monkeypatch, tmp_path):
    w, got = make(history=["10.0.0.9"]), []
    monkeypatch.setattr(core, "connect", lambda a: got.append(a) or (a != "bad", "no route"))
    monkeypatch.setattr(core, "go_wireless", lambda s: (True, "10.0.0.5:5555"))
    monkeypatch.setattr(core, "pair", lambda a, c: got.append((a, c)) or (True, ""))
    w.show_page("devices")
    w.set_devices([A, B])
    p = w.pages["devices"]
    QTest.mouseClick(p.rows[B[0]], Qt.MouseButton.LeftButton)
    assert w.serial == B[0]
    p.go_wireless()
    assert w.dialog.text == i18n.t("wifi.need_usb")
    press(w)
    w.choose("A")
    p.go_wireless()
    idle(w)
    press(w)
    p.addr.setEditText("10.0.0.7")
    p.connect_()
    idle(w)
    assert saved(tmp_path)["history"] == ["10.0.0.7", "10.0.0.5:5555", "10.0.0.9"]
    p.addr.setEditText("bad")
    p.connect_()
    idle(w)
    assert "no route" in w.dialog.text and "bad" not in saved(tmp_path)["history"]
    press(w)
    p.pair()
    from PySide6.QtWidgets import QLineEdit
    a, c = w.overlay.findChildren(QLineEdit)
    a.setText("10.0.0.7:4000")
    c.setText("123456")
    QTest.keyClick(c, Qt.Key.Key_Return)
    idle(w)
    assert got[-1] == ("10.0.0.7:4000", "123456") and w.overlay is None


def test_qr_window_stops_waiting(make, monkeypatch):
    pytest.importorskip("segno")
    seen = []
    monkeypatch.setattr(window.tools, "qr_pair", lambda n, p, stop: wait_stop(stop, seen))
    w = make()
    w.show_page("devices")
    w.pages["devices"].qr()
    assert t_in(w, "qr.wait")
    w.overlay.dismiss()
    assert wait(lambda: seen == [True], 3000) and w.dialog is None


def wait_stop(stop, seen):
    import time
    for _ in range(200):
        if stop():
            break
        time.sleep(0.01)
    seen.append(stop())
    return False, ""


# --- apps ---
APPS = [("com.android.systemui", True, False, False), ("com.app.one", False, False, False), ("com.app.two", False, False, False),
        ("com.maker.ads", True, False, False), ("com.maker.off", True, True, False), ("com.maker.gone", True, False, True)]


@pytest.fixture
def apps(make, monkeypatch, adb):
    """Window on the Apps page; run records adb calls, w.kinds what lists were read."""
    kinds = []
    monkeypatch.setattr(core, "packages", lambda s, k: kinds.append((s, k)) or [
        dict(name=n, system=a, disabled=b, removed=c) for n, a, b, c in APPS])
    monkeypatch.setattr(core, "versions", lambda s: {"com.app.one": "1.2"})
    monkeypatch.setattr(core, "apk_size", lambda s, p: 5_000_000)
    monkeypatch.setattr(core, "app_icons", lambda s, d: (True, "", ({"com.app.one": "First app"}, {})))
    monkeypatch.setattr(core, "device_image", lambda s: ("none", None))
    monkeypatch.setattr("qtui.apps.DETAIL", 600)  # the screen of the Windows CI is only 1024 px wide
    w = make()
    monkeypatch.setattr(core, "run", adb)
    w.kinds = kinds
    w.set_devices([A])
    w.show_page("apps")
    idle(w)
    assert wait(lambda: not w.icons_busy, 3000)
    return w


def shown_apps(p):
    return [x["name"] for x in p.model.rows]


def test_apps_list_search_and_tabs(apps, qapp):
    w, p = apps, apps.pages["apps"]
    assert len(shown_apps(p)) == 6 and w.kinds == [("A", "user")] and w.app_label("com.app.one") == "First app"
    w.show_page("overview")
    w.show_page("apps")
    assert not w.busy and len(w.kinds) == 1  # not read again for nothing
    p.q.setText("first")
    assert shown_apps(p) == ["com.app.one"]
    p.q.setText("nothing like this")
    assert t_in(w, "apps.empty")
    p.q.clear()
    QTest.mouseClick(p.tabs.items["system"], Qt.MouseButton.LeftButton)
    idle(w)
    assert w.kinds[-1] == ("A", "system")
    w.search.setText("maker.ads")
    QTest.keyClick(w.search, Qt.Key.Key_Return)
    idle(w)
    assert w.kinds[-1] == ("A", "all") and shown_apps(p) == ["com.maker.ads"]
    w.set_devices([])
    assert not shown_apps(p) and t_in(w, "hint.none")


def test_apps_ticks_and_details(apps, qapp):
    w, p = apps, apps.pages["apps"]
    row = p.list.visualRect(p.model.index(1))
    QTest.mouseClick(p.list.viewport(), Qt.MouseButton.LeftButton, pos=QPoint(20, row.center().y()))
    assert p.marks == {"com.app.one"} and p.current is None and p.foot.isVisible()
    QTest.mouseClick(p.list.viewport(), Qt.MouseButton.LeftButton, pos=QPoint(200, row.center().y()))
    assert p.current == "com.app.one" and p.marks == {"com.app.one"}
    assert wait(lambda: any("1.2" in x and "5" in x for x in texts(p.detail)), 3000)
    QTest.mouseClick(p.list.viewport(), Qt.MouseButton.LeftButton, pos=QPoint(p.list.viewport().width() - 10, row.center().y()))
    off = {a.text() for a in w.popup.actions() if not a.isEnabled() and not a.isSeparator()}
    assert off == {i18n.t("act.restore"), i18n.t("act.enable")}
    w.popup.close()
    p.tick(["com.app.one", "com.app.two"])
    p.q.setText("two")
    assert p.marks == {"com.app.two"}  # an app out of sight is not acted on
    p.tick_all()
    assert not p.marks
    p.tick_all()
    assert p.marks == {"com.app.two"}
    w.set("theme", "dark")
    assert wait(lambda: w.pages["apps"] is not p, 2000)
    p = w.pages["apps"]
    assert p.marks == {"com.app.two"} and p.q.text() == "two" and shown_apps(p) == ["com.app.two"] and not w.busy


def test_uninstall_normal_and_system(apps, adb, monkeypatch):
    w, p, copied = apps, apps.pages["apps"], []
    monkeypatch.setattr(window.tools, "apk_copy", lambda s, pkg: copied.append(pkg) or (pkg != "com.app.two", ["x.apk"], "no space"))
    p.tick(["com.app.one", "com.app.two", "com.maker.ads", "com.maker.gone"])
    p.do("uninstall")
    assert i18n.t("undo.full") in w.dialog.text and i18n.t("undo.uninstall") in w.dialog.text and "gone" not in w.dialog.text
    press(w, 0)
    assert not any("pm uninstall" in c for c in adb.calls) and not copied
    p.do("uninstall")
    press(w)
    idle(w)
    un = [c for c in adb.calls if "pm uninstall" in c]
    assert un == ["-s A shell pm uninstall com.app.one", "-s A shell pm uninstall -k --user 0 com.maker.ads"]
    assert copied == ["com.app.one", "com.app.two"]  # no copy of the second: not deleted
    assert "com.app.two" in w.dialog.text
    assert [(e["action"], e["pkg"]) for e in window.tools.history()] == [("full", "com.app.one"), ("uninstall", "com.maker.ads")]
    assert len(w.kinds) == 2 and not p.marks


def test_quiet_mode_still_warns_on_critical(apps, adb):
    w, p = apps, apps.pages["apps"]
    w.cfg["quiet"] = True
    p.do("disable", ["com.maker.ads"])
    idle(w)
    assert w.dialog is None and any("disable-user" in c and "com.maker.ads" in c for c in adb.calls)
    p.do("disable", ["com.maker.ads", "com.android.systemui"])
    assert w.dialog.title == i18n.t("crit.title") and w.dialog.focusWidget() is w.dialog.buttons[0]
    assert w.dialog.text.index("systemui") < w.dialog.text.index("com.maker.ads")
    press(w, 0)
    assert not any("systemui" in c for c in adb.calls)


def test_wizard(apps, adb, monkeypatch):
    import debloat
    w, p = apps, apps.pages["apps"]
    monkeypatch.setattr(debloat, "update", lambda: True)
    monkeypatch.setattr(debloat, "db", {"com.maker.ads": {"about": "Shows <b>ads</b>", "risk": "safe", "needs": set(), "needed": set()}})
    row = lambda pkg, risk, why="", users=(): {"pkg": pkg, "risk": risk, "why": why, "users": users}  # noqa: E731
    monkeypatch.setattr(debloat, "scan", lambda s: [
        row("com.maker.ads", "safe"), row("com.maker.two", "safe"), row("com.maker.mail", "care", "icon", ["com.app.one"]),
        row("com.maker.deep", "expert"), row("com.android.systemui", "never")])
    p.wizard()
    idle(w)
    o = w.overlay
    names = lambda: [o.table.id(i) for i in o.table.rows()]  # noqa: E731
    assert names() == ["com.maker.ads", "com.maker.two"] and o.table.ids() == []  # nothing is ticked by itself
    assert "(2)" in o.tabs.items["safe"].text() and "1" in o.state.text()
    o.pick.click()
    assert set(o.table.ids()) == {"com.maker.ads", "com.maker.two"}
    row1 = o.table.rows()[0]
    QTest.mouseClick(o.table.viewport(), Qt.MouseButton.LeftButton, pos=o.table.visualItemRect(row1).center())
    assert o.about.text() == "Shows <b>ads</b>" and o.about.textFormat() == Qt.TextFormat.PlainText and o.tr.isVisible()
    assert o.table.ids() == ["com.maker.two"]
    o.tabs.pick("care")
    assert names() == ["com.maker.mail"] and o.table.ids() == [] and not o.pick.isVisible()  # ticks out of sight are dropped
    o.table.setCurrentItem(o.table.rows()[0])
    assert i18n.t("deb.why.icon") in o.why.text() and w.app_label("com.app.one") in o.why.text()
    o.tabs.pick("expert")
    o.table.check(["com.maker.deep"])
    o.go.click()
    assert i18n.t("deb.warn.expert") in w.dialog.text and w.dialog.focusWidget() is w.dialog.buttons[0]
    press(w, 0)
    o.tabs.pick("safe")
    o.table.check(["com.maker.ads"])
    o.go.click()
    press(w)
    idle(w)
    assert [c.split()[-1] for c in adb.calls if "disable-user" in c] == ["com.maker.ads"]
    assert [(e["action"], e["pkg"]) for e in window.tools.history()] == [("wizard", "com.maker.ads")]
    assert i18n.t("deb.back") in w.dialog.text


def facts(**k):
    return dict(dict(app=100_000_000, data=50_000_000, cache=20_000_000, first=1_700_000_000, updated=1_700_000_000, used=1_700_000_000, source=""), **k)


def test_app_facts_and_order(apps, qapp, tmp_path):
    w, p = apps, apps.pages["apps"]
    names = lambda: shown_apps(p)[:3]  # noqa: E731
    w.facts["A"] = {"com.app.one": facts(), "com.app.two": facts(app=900_000_000, cache=1, used=0, source="com.android.vending"),
                    "com.maker.ads": facts(app=None, data=None, cache=None, used=None)}
    for order, want in (("size", ["com.app.two", "com.app.one"]), ("cache", ["com.app.one", "com.app.two"]), ("used", ["com.app.two", "com.app.one"])):
        p.order.setCurrentIndex(p.order.findData(order))
        assert names()[:2] == want, order
    assert saved(tmp_path)["app_sort"] == "used"
    p.show_app("com.app.two")
    text = "\n".join(texts(w))
    assert "Google Play" in text and i18n.t("info.used", d=i18n.t("info.never")) in text and ("14.11.2023" in text or "15.11.2023" in text)
    p.show_app("com.maker.ads")
    assert wait(lambda: i18n.t("info.source", d=i18n.t("info.factory")) in "\n".join(texts(w)), 1000)
    assert not w.grab().isNull()


def test_list_follows_the_phone(apps, monkeypatch):
    w, p = apps, apps.pages["apps"]
    state, icons = ["package:a.b", set()], []
    monkeypatch.setattr(core, "apps_state", lambda s: tuple(state))
    monkeypatch.setattr(w, "load_icons", lambda s, force=False: icons.append(force))

    def look():
        p.looked = -100
        p.watch()
        assert wait(lambda: not p.looking, 2000)
        idle(w)
    n = len(w.kinds)
    look()
    look()
    assert len(w.kinds) == n and p.strip.isHidden()
    state[0] = "package:a.b\npackage:c.d"
    look()
    assert wait(lambda: len(w.kinds) == n + 1, 2000) and icons == [True]  # installed: its name and icon are asked too
    state[0] = "package:a.b"
    look()
    assert wait(lambda: len(w.kinds) == n + 2, 2000) and icons == [True]
    state[1] = {"com.app.two", "com.maker.ads"}
    look()
    assert p.strip.isVisible() and i18n.t("marked.text", n=2) in texts(w) and not p.marks
    p.show_ticked()
    idle(w)
    assert p.kind == "all" and p.marks == {"com.app.two", "com.maker.ads"}  # only ticked; deleting is asked as always
    p.hide_ticked()
    look()
    assert p.strip.isHidden()


def test_unused_by_real_time(apps, adb, monkeypatch):
    import time
    w, p, day = apps, apps.pages["apps"], 86400
    now = time.time()
    monkeypatch.setattr(core, "fresh_info", lambda s, d: {"com.app.one": facts(used=now - 50 * day), "com.app.two": facts(used=0),
                                                          "com.not.mine": facts(used=0)})
    monkeypatch.setattr(core, "packages", lambda s, k: [dict(name=n, system=False, disabled=False, removed=False) for n in ("com.app.one", "com.app.two")])
    p.unused()
    idle(w)
    o = w.overlay
    rows = lambda: [o.table.id(i) for i in o.table.rows()]  # noqa: E731
    assert rows() == ["com.app.two"] and not o.table.ids()
    o.tabs.pick(1)
    assert rows() == ["com.app.two", "com.app.one"]


def test_take_a_permission_from_all(apps, monkeypatch):
    w, p = apps, apps.pages["apps"]
    cam, fine, back = ("android.permission." + x for x in ("CAMERA", "ACCESS_FINE_LOCATION", "ACCESS_BACKGROUND_LOCATION"))
    monkeypatch.setattr(window.tools, "permissions", lambda s, every: {
        "com.app.one": {cam: True}, "com.app.two": {cam: False, fine: True, back: True}, "com.maker.ads": {cam: True}})
    monkeypatch.setattr(core, "_pm", lambda s, *a: {"com.app.one", "com.app.two"})
    sent = []
    monkeypatch.setattr(window.tools, "set_permission", lambda *a: sent.append(a) or (True, ""))
    p.holders()
    idle(w)
    o = w.overlay
    rows = lambda: [o.table.id(i) for i in o.table.rows()]  # noqa: E731
    assert rows() == ["com.app.one", "com.maker.ads"] and o.table.ids() == ["com.app.one"]  # the system one is not ticked
    o.table.check(["com.app.one", "com.maker.ads"])
    QTest.mouseClick(o.go, Qt.MouseButton.LeftButton)
    assert not sent and "com.maker.ads" in w.dialog.text
    press(w, 0)
    o.table.check(["com.app.one"])
    QTest.mouseClick(o.go, Qt.MouseButton.LeftButton)
    idle(w)
    assert sent == [("A", "com.app.one", cam, False)] and rows() == ["com.maker.ads"]
    press(w)
    combo = o.top_lay.itemAt(0).widget()
    combo.setCurrentIndex(combo.findData("location"))
    QTest.mouseClick(o.go, Qt.MouseButton.LeftButton)
    idle(w)
    assert [a[2] for a in sent[1:]] == [fine, back]
    press(w)
    assert [(e["action"], e["perms"]) for e in window.tools.history()] == [("revoke", [cam]), ("revoke", [fine, back])]
    o.dismiss()
    w.show_page("journal")
    w.pages["journal"].history()
    assert i18n.t("hist.revoke", what=i18n.t("perm.location")) in [i.text(2) for i in w.overlay.table.rows()]


def test_usage_access_is_asked_once(apps, monkeypatch, tmp_path):
    w, state, given = apps, [None], []
    monkeypatch.setattr(window.tools, "usage_access", lambda s: state[0])
    monkeypatch.setattr(window.tools, "usage_grant", lambda s: given.append(s) or (True, ""))

    def visit(fresh=False):
        if fresh:  # as after a restart
            w.pages["apps"].usage_seen.clear()
        w.show_page("overview")
        w.show_page("apps")
        wait(lambda: w.dialog, 200)
        idle(w)
    visit(True)
    assert not w.dialog  # no helper on the phone: nothing to ask
    state[0] = False
    visit()
    assert w.dialog.text == i18n.t("usage.ask")
    press(w, 0)
    visit(True)
    assert not given and not w.dialog and saved(tmp_path)["usage"] == {"A": False}
    w.put("usage", {})
    visit(True)
    press(w)
    assert wait(lambda: given == ["A"], 2000) and saved(tmp_path)["usage"] == {"A": True}
    idle(w)
    visit(True)  # the helper was installed anew: given again with no question
    assert wait(lambda: given == ["A", "A"], 2000) and not w.dialog


def test_suspects_unused_and_permissions(apps, adb, monkeypatch):
    w, p = apps, apps.pages["apps"]
    monkeypatch.setattr(core, "suspicious", lambda s: [("com.app.two", [])])
    monkeypatch.setattr(core, "unused_apps", lambda s: None)
    monkeypatch.setattr(window.tools, "apk_copy", lambda s, pkg: (True, [], ""))
    p.suspects()
    idle(w)
    assert w.overlay.table.ids() == []  # nothing is ticked for the user
    w.overlay.table.check(["com.app.two"])
    QTest.mouseClick(w.overlay.go, Qt.MouseButton.LeftButton)
    press(w)
    idle(w)
    assert "-s A shell pm uninstall com.app.two" in adb.calls
    p.unused()
    idle(w)
    assert w.overlay is None and w.dialog.text == i18n.t("unused.unsupported")
    press(w)
    cam, mic = "android.permission.CAMERA", "android.permission.RECORD_AUDIO"
    monkeypatch.setattr(window.tools, "permissions", lambda s: {"com.app.one": {cam: True, mic: False}, "com.app.two": {cam: False}})
    sent = []
    monkeypatch.setattr(window.tools, "set_permission", lambda *a: sent.append(a) or (True, ""))
    monkeypatch.setattr(window.tools, "history_add", lambda s, a, x, **k: sent.append((a, x, k["perms"])))
    p.permissions("com.app.one")
    idle(w)
    o = w.overlay
    assert {o.table.id(i) for i in o.table.rows()} == {("com.app.one", cam), ("com.app.one", mic)}
    o.table.check([("com.app.one", cam)])
    QTest.mouseClick(o.go, Qt.MouseButton.LeftButton)
    idle(w)
    assert sent == [("A", "com.app.one", cam, False), ("revoke", "com.app.one", [cam])] and i18n.t("perm.on") not in [i.text(3) for i in o.table.rows()]


def test_presets(apps, adb, monkeypatch, tmp_path):
    w, p, f = apps, apps.pages["apps"], tmp_path / "p.json"
    monkeypatch.setattr(core, "make_preset", lambda s: {"version": 1, "disabled": ["com.maker.off"], "uninstalled": []})
    monkeypatch.setattr(w, "save_file", lambda *a: str(f))
    monkeypatch.setattr(w, "open_file", lambda *a: str(f))
    p.save_preset()
    idle(w)
    press(w)
    got = []
    monkeypatch.setattr(core, "apply_preset", lambda s, d, *a: got.append(d) or {"ok": d["disabled"], "missing": [], "critical": [], "failed": []})
    p.load_preset()
    assert "com.maker.off" in w.dialog.text and not got
    press(w)
    idle(w)
    assert got[0]["disabled"] == ["com.maker.off"]
    press(w)
    f.write_text("{}")
    p.load_preset()
    assert w.dialog.text and not w.busy and len(got) == 1


def test_processes(apps, adb, monkeypatch):
    w, p = apps, apps.pages["apps"]
    monkeypatch.setattr(core, "home_and_ime", lambda s: set())
    monkeypatch.setattr(core, "processes", lambda s: [
        dict(name="com.app.one:push", pid=1, rss=100, user="u0", pkg="com.app.one", own=True),
        dict(name="com.android.systemui", pid=2, rss=300, user="system", pkg="com.android.systemui", own=False),
        dict(name="netd", pid=3, rss=200, user="root", pkg=None, own=False)])
    p.tabs.pick("procs")
    idle(w)
    v = p.procs
    assert [v.table.id(i) for i in v.table.rows()] == [None, 1, None, 2, 3] and "First app:push" in v.table.rows()[1].text(1)
    v.table.toggle(v.table.rows()[0])  # a group title
    assert v.table.ids() == [] and not v.stop.isEnabled()
    v.table.check([2, 3])
    assert not v.stop.isEnabled()  # critical and native ones are never stopped
    v.table.check([1, 2])
    v.stop_picked()
    assert "systemui" in w.dialog.text  # told that it is skipped
    press(w)
    idle(w)
    assert [c for c in adb.calls if "force-stop" in c] == ["-s A shell am force-stop com.app.one"]


def test_late_answer_of_another_phone_is_dropped(make, monkeypatch):
    go = threading.Event()

    def packages(s, k):
        if s == "A":
            go.wait(5)
        return [dict(name="on." + s.split(".")[0], system=False, disabled=False, removed=False)]
    monkeypatch.setattr(core, "packages", packages)
    monkeypatch.setattr(core, "versions", lambda s: {})
    monkeypatch.setattr(core, "app_icons", lambda s, d: (True, "", ({}, {})))
    w = make()
    w.set_devices([A, B])
    w.show_page("apps")
    w.choose(B[0])
    p = w.pages["apps"]
    assert wait(lambda: shown_apps(p) == ["on.192"], 3000)
    go.set()
    idle(w)
    assert shown_apps(p) == ["on.192"]


# --- files, tools, journal, diagnostics, settings ---
DIRS = {"/sdcard": [dict(name="DCIM", dir=True, size=0, date=""), dict(name="a.txt", dir=False, size=5, date=""),
                    dict(name="b.txt", dir=False, size=7, date="")],
        "/sdcard/DCIM": [dict(name="x.jpg", dir=False, size=9, date="")]}


def ls(s, path):
    if path not in DIRS:
        raise RuntimeError("No such file")
    return DIRS[path]


@pytest.fixture
def page(make, monkeypatch, adb):
    """page(key) -> (window with phone A, its page), adb calls recorded."""
    monkeypatch.setattr(core, "ls", ls)
    monkeypatch.setattr(core, "device_image", lambda s: ("none", None))

    def new(key, **cfg):
        w = make(**cfg)
        monkeypatch.setattr(core, "run", adb)
        w.set_devices([A])
        w.show_page(key)
        idle(w)
        return w, w.pages[key]
    return new


def names(p):
    return [p.table.id(i) for i in p.table.rows()]


def pick(table, *ids):
    table.clearSelection()
    for i in table.rows():
        i.setSelected(table.id(i) in ids)


def test_files_walk(page):
    w, p = page("files")
    assert names(p) == ["DCIM", "a.txt", "b.txt"]
    p.table.setFocus()
    p.table.setCurrentItem(p.table.rows()[0])
    QTest.keyClick(p.table, Qt.Key.Key_Return)
    idle(w)
    assert p.at == "/sdcard/DCIM" and names(p) == ["x.jpg"]
    p.path.setText("nowhere")
    QTest.keyClick(p.path, Qt.Key.Key_Return)
    idle(w)
    assert p.at == p.path.text() == "/sdcard/DCIM" and "nowhere" in w.status.text()
    QTest.mouseClick(p.up, Qt.MouseButton.LeftButton)
    idle(w)
    p.q.setText("b.")
    assert names(p) == ["b.txt"]
    p.q.clear()
    p.tree.topLevelItem(0).setExpanded(True)
    assert wait(lambda: p.tree.topLevelItem(0).childCount() == 1, 3000)
    p.tree.itemClicked.emit(p.tree.topLevelItem(0).child(0), 0)
    idle(w)
    assert p.at == "/sdcard/DCIM"


def test_files_delete_and_copy(page, monkeypatch, tmp_path):
    w, p = page("files")
    done = []
    monkeypatch.setattr(core, "rm", lambda s, x: done.append(("rm", x)) or (True, ""))
    monkeypatch.setattr(core, "push", lambda s, x, d: done.append(("push", x, d)) or (True, ""))
    monkeypatch.setattr(core, "pull", lambda s, x, d: done.append(("pull", x, d)) or (True, ""))
    assert not p.rm.isEnabled()
    pick(p.table, "DCIM", "a.txt")
    assert p.rm.isEnabled()
    p.delete()
    assert "DCIM" in w.dialog.text and w.dialog.focusWidget() is w.dialog.buttons[0]
    press(w, 0)
    assert not done
    p.delete()
    press(w)
    idle(w)
    assert done == [("rm", "/sdcard/DCIM"), ("rm", "/sdcard/a.txt")]
    done.clear()
    monkeypatch.setattr(w, "open_files", lambda *a: ["/pc/a.txt", "/pc/new.txt"])
    p.upload()
    assert "a.txt" in w.dialog.text and "new.txt" not in w.dialog.text  # only what would be overwritten
    press(w)
    idle(w)
    assert done == [("push", "/pc/a.txt", "/sdcard"), ("push", "/pc/new.txt", "/sdcard")]
    done.clear()
    monkeypatch.setattr(w, "pick_folder", lambda *a: str(tmp_path))
    pick(p.table, "b.txt")
    p.download()
    idle(w)
    assert done == [("pull", "/sdcard/b.txt", str(tmp_path))]


def test_storage_panel(page, monkeypatch):
    w, p = page("files")
    done = []
    monkeypatch.setattr(core, "rm", lambda s, x: done.append(x) or (True, ""))
    monkeypatch.setattr(window.tools, "app_sizes", lambda s: [("com.app.one", 3e9)])
    monkeypatch.setattr(window.tools, "folder_sizes", lambda s: [("/sdcard/DCIM", 2e9)])
    monkeypatch.setattr(window.tools, "big_files", lambda s: [("/sdcard/v.mp4", 9e8), ("/sdcard/w.mp4", 8e8)])
    p.storage()
    idle(w)
    o = w.overlay
    assert not o.rm.isVisible() and not o.rm.isEnabled()
    o.lists["files"].check(["/sdcard/w.mp4"])
    o.rm.click()
    press(w)
    idle(w)
    assert done == ["/sdcard/w.mp4"] and [o.lists["files"].id(i) for i in o.lists["files"].rows()] == ["/sdcard/v.mp4"]


def test_media_copy_stops_when_the_phone_is_gone(page, monkeypatch, tmp_path):
    w, p = page("files")
    monkeypatch.setattr(w, "pick_folder", lambda *a: str(tmp_path))
    monkeypatch.setattr(window.tools, "media_list", lambda s: [(f"/sdcard/DCIM/{i}.jpg", 5) for i in range(9)])
    tried = []
    monkeypatch.setattr(window.tools, "media_copy", lambda s, x, d: tried.append(x) or (len(tried) < 3, "device offline"))
    p.media()
    idle(w)
    assert len(tried) == 3 and "2.jpg" in w.dialog.text


def test_terminal(page, monkeypatch, adb, tmp_path):
    w, p = page("tools")
    p.open("terminal")
    c = p.console
    adb.answer.append(("getprop x", (True, "hello")))

    def run(cmd):
        c.cmd.setText(cmd)
        QTest.keyClick(c.cmd, Qt.Key.Key_Return)
        if not w.dialog:
            idle(w)
    run("getprop x")
    assert c.out.toPlainText().endswith("$ getprop x\nhello")
    run("rm -rf /sdcard/x")
    press(w, 0)
    assert not any("rm -rf" in x for x in adb.calls)
    run("rm -rf /sdcard/x")
    press(w)
    idle(w)
    assert "-s A shell rm -rf /sdcard/x" in adb.calls
    run("adb pair 1.2.3.4:5 987654")
    assert any("pair" in x and "987654" in x for x in adb.calls) and not any("987654" in x for x in w.loglines)
    c.add_quick()
    assert saved(tmp_path)["quick"][-1] == "adb pair 1.2.3.4:5 987654"
    c.find_q.setText("HELLO")
    c.find()
    assert c.out.textCursor().selectedText() == "hello"
    c.copy()
    assert QApplication.clipboard().text() == "hello"


def test_logcat(page, monkeypatch):
    import subprocess
    code = "import time\nfor i in range(3): print('line', i, flush=True)\ntime.sleep(30)"
    procs = []
    monkeypatch.setattr(core, "logcat", lambda s, a="": procs.append(subprocess.Popen(
        [sys.executable, "-c", code], stdout=subprocess.PIPE, text=True)) or procs[-1])
    w, _ = page("journal")
    w.pages["journal"].logcat()
    c = w.pages["tools"].console
    assert w.page == "tools" and wait(lambda: "line 2" in c.out.toPlainText(), 5000)
    assert i18n.t("stop") in c.go.text()
    w.set("theme", "dark")  # a rebuild stops the stream and keeps the text
    assert wait(lambda: w.pages.get("tools") and w.pages["tools"].console is not c, 3000)
    assert procs[0].wait(5) is not None and "line 2" in w.pages["tools"].console.out.toPlainText()
    c = w.pages["tools"].console
    assert c.modes.current == "logcat" and i18n.t("start") in c.go.text()
    c.run_cmd()
    w.close()
    assert procs[1].wait(5) is not None


def test_factory_reset_lock(page, monkeypatch):
    w, p = page("tools")
    found, opened = [["a@b.c"]], []
    monkeypatch.setattr(core, "google_accounts", lambda s: found[-1])
    monkeypatch.setattr(core, "open_reset", lambda s: opened.append(s) or (True, "reset"))
    from common import RESET_WORD
    p.factory_reset()
    idle(w)
    o = p.reset
    o.word.setText(RESET_WORD)
    assert "a@b.c" in o.state.text() and not o.go.isEnabled()
    for answer, on in ((None, False), ([], True)):
        found.append(answer)
        next(b for b in o.findChildren(type(o.go)) if i18n.t("frp.recheck") in b.text()).click()
        assert not o.go.isEnabled()
        idle(w)
        assert o.go.isEnabled() is on
    o.word.setText("x")
    assert not o.go.isEnabled()
    o.word.setText(RESET_WORD.lower())
    o.go.click()
    idle(w)
    assert opened == ["A"] and i18n.t("freset.where") in w.dialog.text


def test_recording(page, monkeypatch):
    class Proc:
        def kill(self):
            pass
    w, p = page("tools")
    ended = []
    monkeypatch.setattr(core, "record_start", lambda s: Proc())
    monkeypatch.setattr(core, "record_stop", lambda s, proc, dest: ended.append((s, dest)) or (True, ""))
    monkeypatch.setattr(w, "save_file", lambda *a: "")
    p.record()
    assert w.rec and i18n.t("rec.stop") in p.rec.text()
    p.record()  # cancelled in the save dialog: the video on the phone is still removed
    idle(w)
    assert ended == [("A", None)] and not w.rec and i18n.t("rec.start") in p.rec.text()


def test_dns_and_text(page, monkeypatch, adb):
    w, p = page("tools")
    p.dns("dns.adguard.com")
    idle(w)
    assert any("private_dns_specifier" in c for c in adb.calls) and "dns.adguard.com" in w.dialog.text
    press(w)
    p.text.setText("https://example.com/a?b=1&c=2")
    p.send_text()
    idle(w)
    assert any("android.intent.action.VIEW" in c for c in adb.calls) and p.text.text() == ""


def test_history_undo(page, monkeypatch):
    w, p = page("journal")
    window.tools.history_add("A", "disable", "com.app.one")
    window.tools.history_add("B", "disable", "com.app.two")
    undone = []
    monkeypatch.setattr(window.tools, "undo", lambda s, e: undone.append(e["pkg"]) or (True, ""))
    p.history()
    o = w.overlay
    assert [o.table.id(i) for i in o.table.rows()] == [1, 0]
    o.table.check([1])
    o.go.click()
    assert w.dialog.text == i18n.t("hist.cannot")  # another phone's entry
    press(w)
    o.table.check([0, 1])
    o.go.click()
    press(w)
    idle(w)
    assert undone == ["com.app.one"] and [e["pkg"] for e in window.tools.history()] == ["com.app.two"]


def test_diagnostics_page(page, monkeypatch, tmp_path):
    w, p = page("diag")
    monkeypatch.setattr(window.tools, "sample", lambda s: dict(cpu=(100, 50), mem=(4e9, 8e9), level=82, temp=31.5))
    monkeypatch.setattr(window.tools, "frames", lambda s: None)
    monkeypatch.setattr(window.tools, "speed_get", lambda s: dict(anim="1.0", density=420, physical=420))
    monkeypatch.setattr(window.tools, "report", lambda s: "all fine")
    p.check(lambda s: [("chk.root", "none", "ok"), ("chk.patch", "old", "warn")], "chk.run")
    idle(w)
    assert [i.text(1) for i in p.table.rows()] == ["none", "old"]
    p.tabs.pick("monitor")
    p.toggle()
    assert wait(lambda: "31.5" in p.live["temp"][0].text(), 3000) and list(p.live["mem"][1].values) == [50] and "82 %" in p.power.text()
    monkeypatch.setattr(window.tools, "sample", lambda s: dict(cpu=(200, 125), mem=None, level=None, temp=None))
    monkeypatch.setattr(window.tools, "frames", lambda s: ("com.x", 160, 12.0))
    p.timer.stop()
    p.prev["frames"] = ("com.x", 100, 10.0)
    p.measure()
    assert wait(lambda: p.live["cpu"][0].text() == "25 %", 3000) and p.live["fps"][0].text().startswith("30 ")
    assert p.live["mem"][0].text() == "—" and list(p.live["mem"][1].values) == [50, None]
    p.live["cpu"][1].grab()
    p.tabs.pick("speed")
    assert not p.on
    idle(w)
    assert p.density.text() == "420"
    p.density.setText("9000")
    p.set_density()
    idle(w)
    assert w.dialog.text and i18n.t("speed.range") in w.dialog.text
    press(w)
    monkeypatch.setattr(w, "save_file", lambda *a: str(tmp_path / "r.txt"))
    p.run_report()
    idle(w)
    w.overlay.findChildren(type(p.report))[-1].click()
    assert (tmp_path / "r.txt").read_text() == "all fine"


def test_mirror_page(page, monkeypatch, tmp_path):
    monkeypatch.setattr(core, "find_tool", lambda n, base=None: None)
    w, p = page("mirror")
    assert not p.go.isEnabled() and t_in(w, "mirror.missing")
    monkeypatch.setattr(core, "find_tool", lambda n, base=None: "/x/" + n)
    p.shown()
    monkeypatch.setattr(core, "scrcpy", lambda s, cfg: "broken" if cfg["scrcpy_off"] else None)
    p.start()
    idle(w)
    assert w.dialog is None
    from qtui.widgets import Switch
    QTest.mouseClick(p.findChildren(Switch)[0], Qt.MouseButton.LeftButton)
    assert saved(tmp_path)["scrcpy_off"] is True
    p.start()
    idle(w)
    assert w.dialog.text == "broken"


def test_settings_switches_reset_and_cache(make, monkeypatch, tmp_path):
    w = make(theme="dark", lang="uz", history=["1.2.3.4"], quiet=False)
    w.show_page("settings")
    p = w.pages["settings"]
    w.show_page("settings")
    QTest.mouseClick(p.switches["quiet"], Qt.MouseButton.LeftButton)
    assert saved(tmp_path)["quiet"] is True and w.pages["settings"] is p  # no rebuild for a plain switch
    p.clear_history()
    assert saved(tmp_path)["history"] == []
    p.reset()
    press(w, 0)
    assert w.cfg["quiet"]
    p.reset()
    press(w)
    assert wait(lambda: w.pages["settings"] is not p, 2000)
    c = saved(tmp_path)
    assert not c["quiet"] and c["theme"] == DEFAULTS["theme"] and c["lang"] == "uz"
    p = w.pages["settings"]
    monkeypatch.setattr(core, "clear_own_cache", lambda: 5_000_000)
    p.clear_own()
    press(w)
    idle(w)
    assert "5" in w.dialog.text


def test_updates(make, monkeypatch):
    from qtui import updates
    answers = ["latest", ("9.0.0", "https://github.com/x/adb-manager.exe")]
    monkeypatch.setattr(core, "check_update", lambda: answers.pop(0))
    w = make()
    w.check_update()
    idle(w)
    assert core.VERSION in w.dialog.text
    press(w)
    w.check_update()
    idle(w)
    assert "9.0.0" in w.dialog.text
    monkeypatch.setattr(updates, "frozen", lambda: True)
    started, closed = [], []
    monkeypatch.setattr(updates.updater, "update", lambda url, exe, cache, step: step(1, 2) or (1e6, 5e6))
    monkeypatch.setattr(updates.subprocess, "Popen", lambda cmd, **k: started.append(k["env"]["PYINSTALLER_RESET_ENVIRONMENT"]))
    monkeypatch.setattr(w, "close", lambda: closed.append(1))
    press(w)
    idle(w)
    assert started == ["1"] and closed == [1]

    def broken(*a):
        raise OSError("cut")
    monkeypatch.setattr(updates.updater, "update", broken)
    w.offer_update(("9.0.0", "https://github.com/x/adb-manager.exe"))
    press(w)
    idle(w)
    assert len(started) == 1 and "cut" in w.status.text()
    monkeypatch.undo()


def test_first_start_and_whats_new(make, monkeypatch, tmp_path):
    from qtui import updates
    monkeypatch.setattr(core, "check_update", lambda: "offline")
    monkeypatch.setitem(updates.updater.WHATS_NEW, core.VERSION, {"ru": "news", "uz": "yangi"})
    w = make()
    w.startup()
    assert w.dialog is None and saved(tmp_path)["seen_version"] == core.VERSION  # a new user is not told what changed
    w = make(seen_version="1.0.0")
    w.startup()
    assert w.dialog.text == "news"
    w = make(seen_version=core.VERSION, auto_update=False)
    w.startup()
    assert w.dialog is None


def test_dropped_files(make, monkeypatch, tmp_path):
    w, got = make(), []
    w.set_devices([A])
    monkeypatch.setattr(w, "install_paths", lambda s, g: got.append(g))
    w.dropped([str(tmp_path / "photo.jpg")])
    assert w.dialog.text == i18n.t("drop.bad")
    press(w)
    apk = tmp_path / "a.APK"
    apk.write_bytes(b"x")
    w.dropped([str(apk), str(tmp_path)])
    press(w)
    assert got == [[[str(apk)]]]


def test_another_phone_stops_logcat_and_clears_results(page, monkeypatch):
    class Proc:
        stdout, killed = ["one\n"], 0

        def kill(self):
            self.killed = 1
    proc, b = Proc(), ("B", "device", "Y")
    monkeypatch.setattr(core, "logcat", lambda s, a="": proc)
    monkeypatch.setattr(window.tools, "speed_get", lambda s: dict(anim="1.0", density=420 if s == "A" else 300, physical=300))
    w, p = page("diag")
    w.set_devices([A, b])
    w.show_page("tools")
    c = w.pages["tools"].console
    monkeypatch.setattr(c, "pump", lambda: None)
    c.timer.timeout.disconnect()  # the stream stays "running"
    c.start()
    p.fill([("chk.root", "none", "ok")])
    w.show_page("diag")
    p.tabs.pick("speed")
    idle(w)
    assert p.density.text() == "420" and c.proc
    w.choose("B")
    idle(w)
    assert proc.killed and c.proc is None and not p.rows and p.density.text() == "300"


# --- one app in a window ---
def test_app_in_a_window(apps, monkeypatch, tmp_path):
    import debloat

    class Proc:
        code = None

        def poll(self):
            return self.code
    w, p, started = apps, apps.pages["apps"], []
    answers = [(None, Proc()), (None, Proc()), ("ERROR: not supported", None)]
    monkeypatch.setattr(core, "scrcpy_app", lambda s, pkg, name, cfg, scale, sound: started.append((s, pkg, name, sound)) or answers.pop(0))
    monkeypatch.setattr(debloat, "with_icon", lambda s: {"com.app.one", "com.app.two", "com.off"})
    monkeypatch.setattr(core, "_pm", lambda s, *f: {"com.app.one", "com.app.two", "com.maker.ads"})
    p.show_app("com.app.one")
    next(b for b in p.detail.findChildren(type(p.wiz)) if i18n.t("appwin.open") in b.text()).click()
    idle(w)
    assert started == [("A", "com.app.one", "First app", True)] and len(w.appwins) == 1
    w.pick_app()
    idle(w)
    o = w.overlay
    names = lambda: [o.table.id(i) for i in o.table.rows()]  # noqa: E731
    assert names() == ["com.app.one", "com.app.two"]  # only apps that are on and have an icon
    o.q.setText("two")
    assert names() == ["com.app.two"]
    QTest.mouseClick(o.table.viewport(), Qt.MouseButton.LeftButton, pos=o.table.visualItemRect(o.table.rows()[0]).center())
    idle(w)
    assert started[-1][1] == "com.app.two" and started[-1][3] is False and o.gone  # the second window is silent
    assert saved(tmp_path)["recent_apps"] == ["com.app.two", "com.app.one"]
    for _, proc in w.appwins:
        proc.code = 0
    w.open_app("com.maker.ads")
    idle(w)
    assert started[-1][3] is True and "not supported" in w.dialog.text
    assert "com.maker.ads" not in saved(tmp_path)["recent_apps"]


def test_debloat_icons_arrive_without_losing_ticks(apps, monkeypatch):
    import debloat
    w, p = apps, apps.pages["apps"]
    monkeypatch.setattr(debloat, "update", lambda: True)
    monkeypatch.setattr(debloat, "scan", lambda s: [{"pkg": x, "risk": "safe", "why": "", "users": []} for x in ("com.m.a", "com.m.b")])
    p.wizard()
    idle(w)
    o = w.overlay
    assert all(not i.icon(1).isNull() for i in o.table.rows())
    o.table.check(["com.m.b"])
    w.labels["A"] = ({"com.m.b": "A new name"}, {})
    w.icons_changed()
    assert o.table.ids() == ["com.m.b"] and "A new name" in [i.text(1) for i in o.table.rows()]


def test_overview_never_overflows(make, monkeypatch):
    from PySide6.QtWidgets import QScrollArea
    monkeypatch.setattr(core, "device_info", lambda s: list(zip(
        (k for k, _ in core.PROPS), ("Samsung Galaxy S24 Ultra 5G", "samsung", "R58R12ABCDE", "sm7125", "arm64-v8a", "14", "34", "UP1A.231005.007.A525FXXU6FXF1"))))
    monkeypatch.setattr(core, "device_image", lambda s: ("none", None))
    for lang in ("ru", "uz"):
        w = make(lang=lang)
        w.set_devices([A])
        idle(w)
        for width in (760, 900, 1090, 1180, 1500):
            w.resize(width, 760)
            QTest.qWait(30)
            area = w.pages["overview"].findChild(QScrollArea)
            assert area.widget().width() <= area.viewport().width(), (lang, width)


# --- phone transfer ---
def test_save_contacts_to_the_pc(page, monkeypatch, tmp_path):
    from qtui import transfer as page_
    w, p = page("transfer")
    p.tabs.pick("save")
    p.saves["sms"].setChecked(False)
    monkeypatch.setattr(w, "pick_folder", lambda *a: str(tmp_path))
    got = []
    monkeypatch.setattr(page_.phonedata, "save", lambda s, folder, kinds, step: got.append((folder, kinds)) or ({"contacts": 5}, [("calls", "denied")]))
    p.save()
    idle(w)
    assert got[0][1] == ["contacts", "calls"] and got[0][0].startswith(str(tmp_path))
    assert "5" in w.dialog.text and "denied" in w.dialog.text and i18n.t("pd.private") in w.dialog.text


def test_move_to_another_phone(page, monkeypatch, tmp_path):
    from qtui import transfer as page_
    w, p = page("transfer")
    assert not p.go.isEnabled()  # one phone
    b = ("B", "device", "Y")
    w.set_devices([A, b])
    assert p.go.isEnabled() and (p.src.currentData(), p.dst.currentData()) == ("A", "B")
    file = ("/sdcard/DCIM/x.jpg", "/sdcard/DCIM/x.jpg", 5)
    plan = {"skip": {"apps": 1, "photos": 0}, "size": 5, "free": 10**12, "apps": ["com.a"], "photos": [file]}
    monkeypatch.setattr(page_.transfer, "plan", lambda s, d, k: dict(plan))
    monkeypatch.setattr(w, "pick_folder", lambda *a: "")  # no place for the SMS: they are left out
    monkeypatch.setattr(page_.phonedata, "save", lambda s, f, k, step=None: ({"contacts": 2}, []))
    sent = []
    monkeypatch.setattr(page_.phonedata, "import_contacts", lambda s, f: sent.append(("contacts", s)) or (True, "x"))
    monkeypatch.setattr(page_.transfer, "move_files", lambda s, d, todo, step, stop: sent.append((s, d, len(todo))) or [("/sdcard/DCIM/x.jpg", "bad")])

    def apps(s, d, pkgs, step, stop):
        raise page_.transfer.Stop("cable")
    monkeypatch.setattr(page_.transfer, "move_apps", apps)
    p.start()
    idle(w)
    assert i18n.t("tr.photos") + ": 1" in w.dialog.text and not sent
    press(w)
    idle(w)
    assert sent == [("contacts", "B"), ("A", "B", 1)]
    assert "cable" in w.dialog.text and "x.jpg: bad" in w.dialog.text and i18n.t("tr.again") in w.dialog.text and p.halt.isHidden()
    press(w)
    plan["free"] = 10
    p.start()
    idle(w)
    assert w.dialog.title and i18n.t("tr.keep") not in w.dialog.text and len(sent) == 2  # no room: not started


# --- scenarios and several phones ---
def test_make_and_run_a_scenario(page, monkeypatch, tmp_path):
    from qtui import scenarios
    w, p = page("tools")
    p.tabs.pick("scenarios")
    w.edit_scenario()
    o = w.overlay
    o.save()
    assert w.dialog.text == i18n.t("sc.empty")
    press(w)
    o.name.setText("Test")
    for do, value in (("wait", "2"), ("home", ""), ("open", "com.x.y"), ("reboot", "")):
        o.kind.setCurrentIndex(o.kind.findData(do))
        o.arg.setText(value)
        o.app.setEditText(value)
        o.add_step()
    o.kind.setCurrentIndex(o.kind.findData("wait"))
    o.arg.setText("abc")
    o.add_step()
    press(w)
    o.up()
    assert [s[0] for s in o.steps] == ["wait", "home", "reboot", "open"]
    o.save()
    assert saved(tmp_path)["scenarios"] == [{"name": "Test", "steps": [["wait", "2"], ["home", ""], ["reboot", ""], ["open", "com.x.y"]]}]
    assert "Test" in texts(p.scenarios)
    b = ("B", "device", "Y")
    w.set_devices([A, b])
    ran = []
    monkeypatch.setattr(scenarios.scenario, "run_all", lambda phones, steps, folder, step, stop: ran.append((phones, len(steps))) or {"A": [], "B": [("x", "device offline")]})
    w.fleet(0)
    assert w.overlay.table.ids() == ["A"]
    w.overlay.table.check(["A", "B"])
    w.overlay.go.click()
    assert i18n.t("sc.risk") in w.dialog.text and w.dialog.focusWidget() is w.dialog.buttons[0]  # it restarts the phones
    press(w)
    idle(w)
    assert ran == [(["A", "B"], 4)] and "✓" in w.dialog.text and "✗" in w.dialog.text and w.overlay is None
    press(w)
    w.delete_scenario(0)
    press(w)
    assert saved(tmp_path)["scenarios"] == []


def test_install_on_several_phones(page, monkeypatch, tmp_path):
    from qtui import scenarios
    w, p = page("devices")
    assert p.many.isHidden()
    w.set_devices([A, ("B", "device", "Y"), ("C", "offline", "")])
    assert not p.many.isHidden()
    apk = tmp_path / "a.apk"
    apk.write_bytes(b"")
    monkeypatch.setattr(w, "open_files", lambda *a: [str(apk)])
    ran = []
    monkeypatch.setattr(scenarios.scenario, "run_all", lambda phones, steps, *a: ran.append((phones, steps)) or {s: [] for s in phones})
    p.many.click()
    w.overlay.go.click()
    press(w)
    idle(w)
    assert ran == [(["A", "B"], [["install", str(apk)]])]


def test_licences_are_shown(page):
    from PySide6.QtWidgets import QPlainTextEdit
    w, p = page("settings")
    p.licenses()
    text = w.overlay.findChild(QPlainTextEdit).toPlainText()
    assert all(x in text for x in ("GNU LESSER GENERAL PUBLIC LICENSE", "GNU GENERAL PUBLIC LICENSE", "Lars Heuer", "Microsoft"))


def test_window_buttons_follow_the_theme(page):
    w, _ = page("overview")
    seen = []
    for name in ("dark", "light", "system"):
        w.cfg["theme"] = name
        w.apply()
        seen.append(theme.frame.now)
    S = window.Qt.ColorScheme
    assert seen == [S.Dark, S.Light, S.Unknown]


# --- components panel ---
def part(id_, state, now="5.0.1", new="5.1"):
    return dict(id=id_, state=state, now=now, new=new, url="", sum="")


def test_components_panel(make, qapp, monkeypatch, tmp_path):
    from qtui import updates
    c, got = updates.components, []
    found = [part("scrcpy", "new"), part("adb", "untested", "37.0.3", "38.0.0"), part("uad", "missing", "", "2026-12-01"), part("helper", "app", "3", "")]
    monkeypatch.setattr(c, "check", lambda ids=c.IDS: [dict(x) for x in found])
    monkeypatch.setattr(c, "install_all", lambda items, step=None: (got.extend(x["id"] for x in items), step("scrcpy", 5, 10),
                                                                    {"scrcpy": "", "uad": "no net"})[2])
    w = make()
    w.show_page("settings")
    assert not w.nav["settings"].dot and not w.pages["settings"].parts_new.isVisibleTo(w)
    p = w.parts()
    assert wait(lambda: p.items, 2000)
    assert w.nav["settings"].dot and w.pages["settings"].parts_new.isVisibleTo(w) and saved(tmp_path)["comp_new"] is True
    assert p.marks == {"scrcpy"}  # neither the untested one nor the list nobody asked for
    assert p.boxes["adb"].isEnabled() and not p.boxes["helper"].isEnabled()
    assert not w.grab().isNull()
    QTest.mouseClick(p.boxes["scrcpy"], Qt.MouseButton.LeftButton)
    assert not p.go.isEnabled()
    for k in ("scrcpy", "uad"):
        QTest.mouseClick(p.boxes[k], Qt.MouseButton.LeftButton)
    found[0]["state"] = "latest"
    QTest.mouseClick(p.go, Qt.MouseButton.LeftButton)
    assert wait(lambda: w.dialog, 2000)
    assert got == ["scrcpy", "uad"] and "5.1" in w.dialog.text and "no net" in w.dialog.text
    press(w)
    assert wait(lambda: not w.nav["settings"].dot, 2000) and saved(tmp_path)["comp_checked"] > 0


def test_components_closed_while_working(make, monkeypatch):
    from qtui import updates
    c, gate = updates.components, threading.Event()
    monkeypatch.setattr(c, "check", lambda ids=c.IDS: [part("scrcpy", "new")])
    monkeypatch.setattr(c, "install_all", lambda items, step=None: (gate.wait(5), step("scrcpy", 1, 2), {"scrcpy": ""})[2])
    w = make()
    p = w.parts()
    assert wait(lambda: p.items, 2000)
    QTest.mouseClick(p.go, Qt.MouseButton.LeftButton)
    p.dismiss()
    gate.set()
    assert wait(lambda: w.dialog, 2000)


def test_no_answer_is_not_remembered(make, tmp_path):
    w = make(comp_new=True)
    assert w.nav["settings"].dot
    w.parts_seen([part("scrcpy", "error"), part("adb", "latest")])
    assert w.nav["settings"].dot and not w.cfg["comp_checked"]


# --- what users of other programs complain about ---
def test_android_17_turns_system_apps_off(apps, adb, monkeypatch):
    w, p = apps, apps.pages["apps"]
    monkeypatch.setattr(core, "hide", lambda s, x: (True, "", "disable"))
    p.do("uninstall", ["com.maker.ads"], {"com.maker.ads"})
    press(w)
    idle(w)
    assert i18n.t("hide.off", n=1) in w.dialog.text and "com.maker.ads" in w.dialog.text
    assert [(e["action"], e["pkg"]) for e in window.tools.history()] == [("disable", "com.maker.ads")]


def test_blocked_mouse_is_explained_once(page, monkeypatch):
    w, p = page("mirror")
    opened = []
    monkeypatch.setattr(core, "find_tool", lambda n, base=None: "/x/" + n)
    monkeypatch.setattr(core, "scrcpy", lambda s, cfg: None)
    monkeypatch.setattr(core, "input_blocked", lambda s: True)
    monkeypatch.setattr(core, "open_settings", lambda s, x: (opened.append(x), (True, ""))[1])
    p.start()
    assert wait(lambda: w.dialog, 2000) and w.dialog.text == i18n.t("input.text")
    press(w)
    assert wait(lambda: opened == ["APPLICATION_DEVELOPMENT_SETTINGS"], 2000)
    idle(w)
    p.start()
    idle(w)
    QTest.qWait(100)
    assert not w.dialog
    p.layouts()
    assert wait(lambda: opened[-1] == "HARD_KEYBOARD_SETTINGS", 2000)
    p.set_uhid(True)
    assert w.dialog.text == i18n.t("scrset.uhid.steps") and w.cfg["scrcpy_uhid"]


def test_known_wifi_phones(make, monkeypatch, tmp_path):
    looks = []
    monkeypatch.setattr(window.tools, "wifi_look", lambda names, serials, seen: (looks.append(names), (["adb-X"], []))[1])
    w = make()
    w.set_devices([A])
    w.find_known()
    assert not looks and not w.finding  # only a cable was ever used: the network is not searched
    w.set_devices([B])
    w.find_known()
    assert wait(lambda: not w.finding, 2000) and saved(tmp_path)["wifi_names"] == ["adb-X"]
    w.show_page("devices")
    p = w.pages["devices"]
    p.disconnect_()
    idle(w)
    n = len(looks)
    w.find_known()
    assert len(looks) == n  # disconnected by the user: stays so
    monkeypatch.setattr(core, "connect", lambda a: (a.endswith(":42000"), "refused"))
    monkeypatch.setattr(window.tools, "moved", lambda a: "10.0.0.5:42000")
    w.cfg["history"] = ["10.0.0.5:41000", "10.0.0.9"]
    p.addr.setEditText("10.0.0.5:41000")
    p.connect_()
    idle(w)
    assert saved(tmp_path)["history"] == ["10.0.0.5:42000", "10.0.0.9"] and not w.wifi_off


def test_app_shortcut(apps, adb, monkeypatch):
    from qtui import appwin
    w, made = apps, []
    w.app_shortcut("com.app.one")
    assert w.dialog.text == i18n.t("short.exe")
    press(w)
    monkeypatch.setattr(appwin.shortcut, "available", lambda: True)
    monkeypatch.setattr(appwin.shortcut, "create", lambda s, pkg, name, png, size: (made.append((s, pkg, png[:4], size)), name)[1])
    w.app_shortcut("com.app.one")
    idle(w)
    assert made == [("A", "com.app.one", b"\x89PNG", 256)] and w.dialog


# --- camera page ---
PC = dict(supported=True, camera=2, mic=2, ours=True, error="")


class FakeHost:
    def __init__(self, news, preview, gone):
        self.news, self.preview, self.gone, self.setups, self.closed = news, preview, gone, [], False
        news("camera=ok ADB Manager (Windows Virtual Camera)")

    def setup(self, *a):
        self.setups.append(a)

    def close(self):
        self.closed = True


class FakeStream:
    def __init__(self, sock, link, host, wishes, on_event):
        self.link, self.sets, self.event, self.stopped = link, [wishes], on_event, None
        on_event("live", None)

    def set(self, **w):
        self.sets.append(w)

    def follow(self, said):
        self.followed = said

    def stop(self, close_phone=False):
        self.stopped = close_phone


@pytest.fixture
def cam(make, monkeypatch):
    import camera
    pc = dict(PC)
    monkeypatch.setattr(camera, "state", lambda: dict(pc))
    monkeypatch.setattr(camera, "Host", FakeHost)
    monkeypatch.setattr(camera, "Stream", FakeStream)
    monkeypatch.setattr(camera, "prepare", lambda s: None)
    monkeypatch.setattr(camera, "first", lambda link, *a: "socket")
    monkeypatch.setattr(camera, "check_phone", lambda s: core.HELPER_VER)

    def new(this=(), **k):
        pc.update(this)
        w = make(**k)
        w.show_page("camera")
        assert wait(lambda: w.cam.pc is not None, 2000)
        w.pc = pc
        return w
    return new


def test_camera_runs_over_usb_and_changes_live(cam, tmp_path):
    w = cam(cam_facing="back", cam_mic=False)
    p, c = w.pages["camera"], w.cam
    assert c.host and "ADB Manager (Windows Virtual Camera)" in p.drivers.text() and p.halt.isHidden() and p.install.isHidden()
    w.serial, w.devs = "A", [A]
    QTest.mouseClick(p.usb, Qt.MouseButton.LeftButton)
    assert wait(lambda: c.phase == "live", 2000)
    st = c.stream
    assert st.sets == [dict(cam="back", h=720, on=True, mic=False, torch=False, mirror=False, zoom=1, light=0, lock=False)] and p.usb.isHidden() and not p.halt.isHidden()
    assert not p.torch.isEnabled()
    st.event("status", {"video": {"cam": "back", "w": 1280, "h": 720, "has_torch": True}})
    assert wait(lambda: p.torch.isEnabled(), 2000) and "1280×720" in p.state.text()
    p.quality.setCurrentIndex(1)
    p.facing.setCurrentIndex(0)
    QTest.mouseClick(p.mic, Qt.MouseButton.LeftButton)
    QTest.mouseClick(p.torch, Qt.MouseButton.LeftButton)
    assert st.sets[-1] == dict(cam="front", h=1080, on=True, mic=True, torch=True, mirror=False, zoom=1, light=0, lock=False)
    QTest.mouseClick(p.mirror, Qt.MouseButton.LeftButton)
    assert c.host.setups[-1][0] is True
    s = saved(tmp_path)
    assert (s["cam_facing"], s["cam_quality"], s["cam_mic"], s["cam_mirror"]) == ("front", 1080, True, True)
    st.event("status", {"error": "busy"})
    assert wait(lambda: p.state.text() == i18n.t("cam.busy"), 2000)
    w.apply()  # another theme: the page is new, the picture goes on
    p = w.pages["camera"]
    assert c.phase == "live" and not p.halt.isHidden()
    c.picture(480, 270, bytes(480 * 270 * 3))
    assert not p.view.pixmap().isNull()
    QTest.mouseClick(p.halt, Qt.MouseButton.LeftButton)
    assert st.stopped is True and c.phase == "off" and p.state.text() == i18n.t("cam.off")
    st.event("end", "late")  # of a stopped stream: no message
    QTest.qWait(50)
    assert not w.dialog


def test_camera_buttons_of_the_phone_are_seen_here(cam, tmp_path):
    w = cam(cam_facing="back", cam_mic=True)
    p, c = w.pages["camera"], w.cam
    w.serial, w.devs = "A", [A]
    c.start_adb()
    assert wait(lambda: c.phase == "live", 2000)
    st, n = c.stream, len(c.stream.sets)
    st.event("status", {"set": dict(cam="front", h=1080, on=False, mic=False, torch=False, mirror=True)})
    assert wait(lambda: p.state.text() == i18n.t("cam.paused"), 2000)
    assert (p.facing.currentData(), p.quality.currentData(), p.mic.isChecked(), p.mirror.isChecked()) == ("front", 1080, False, True)
    assert c.host.setups[-1][0] is True and c.host.setups[-1][2] == i18n.t("cam.paused")
    assert len(st.sets) == n and st.followed["cam"] == "front"  # the phone is not told its own words
    s = saved(tmp_path)
    assert (s["cam_facing"], s["cam_quality"], s["cam_mic"], s["cam_mirror"]) == ("front", 1080, False, True)
    QTest.mouseClick(p.pause, Qt.MouseButton.LeftButton)
    assert st.sets[-1]["on"] is True and p.pause.text().strip() == i18n.t("cam.pause")
    st.event("status", {"set": dict(on=False)})
    assert wait(lambda: not c.on, 2000)
    c.stop()
    assert c.on and p.pause.isHidden() and c.host.setups[-1][2] == i18n.t("cam.off")  # the next start shows the picture


@pytest.mark.parametrize("lang", ["ru", "uz"])
def test_camera_page_fits_a_narrow_window(cam, lang):
    w = cam(lang=lang)
    w.resize(w.minimumWidth(), 700)
    p = w.pages["camera"]
    w.cam.phase, w.cam.video, w.cam.more = "live", dict(w=1920, h=1080, has_torch=True, zooms=[1, 10], lights=[-9, 9, 0.3]), True
    w.cam.keep_phone(dict(id="1", name="Samsung Galaxy S24 Ultra", ip="192.168.100.100", key="0" * 64))
    for on in (True, False):  # every button of the running camera is there
        w.cam.on = on
        w.cam.paint()
        QTest.qWait(50)
        assert p.area.widget().minimumSizeHint().width() <= p.area.viewport().width()


def test_camera_preview_only_while_the_page_is_open(cam):
    w = cam()
    assert w.cam.host.setups[-1][1] is True
    w.show_page("overview")
    assert w.cam.host.setups[-1][1] is False
    host = w.cam.host
    w.close()
    assert host.closed


def test_camera_over_wifi(cam, tmp_path):
    w = cam()
    p = w.pages["camera"]
    p.ip.setText("192.168.1")
    p.code.setText("123456")
    QTest.mouseClick(p.wifi, Qt.MouseButton.LeftButton)
    assert w.dialog and w.cam.phase == "off"
    press(w)
    QTest.qWait(50)
    p.ip.setText(" 192.168.1.7 ")
    p.code.setText("123 456")
    QTest.mouseClick(p.wifi, Qt.MouseButton.LeftButton)
    assert wait(lambda: w.cam.phase == "live", 2000)
    assert (w.cam.stream.link.ip, w.cam.stream.link.code) == ("192.168.1.7", "123456") and saved(tmp_path)["cam_ip"] == "192.168.1.7"
    st = w.cam.stream
    w.cam.stop()
    assert st.stopped is False  # the helper on the phone waits on: its code stays good


def test_camera_picture_settings_both_ways(cam):
    w = cam()
    p, c = w.pages["camera"], w.cam
    w.serial, w.devs = "A", [A]
    c.start_adb()
    assert wait(lambda: c.phase == "live", 2000) and p.more.isHidden()
    QTest.mouseClick(p.fold, Qt.MouseButton.LeftButton)
    assert not p.more.isHidden() and not p.zoom.isEnabled() and not p.lock.isEnabled()  # an old helper tells no limits
    st = c.stream
    st.event("status", {"video": {"cam": "back", "zooms": [0.5, 20], "lights": [-12, 12, 0.5], "can_lock": True}})
    assert wait(lambda: p.zoom.isEnabled() and p.lock.isEnabled(), 2000) and (p.zoom.minimum(), p.zoom.maximum(), p.zoom.value()) == (5, 100, 10)
    p.zoom.setValue(25)
    p.light.setValue(-3)
    QTest.mouseClick(p.lock, Qt.MouseButton.LeftButton)
    assert st.sets[-3:] == [dict(zoom=2.5), dict(light=-3), dict(lock=True)] and (p.zoom_text.text(), p.light_text.text()) == ("2.5×", "-1.5")
    st.event("status", {"set": dict(zoom=2.4, light=-3, lock=True)})  # a late echo does not pull the slider back
    QTest.qWait(50)
    assert p.zoom.value() == 25
    st.event("status", {"set": dict(zoom=4, light=2, lock=False)})  # moved on the phone
    assert wait(lambda: (p.zoom.value(), p.light.value(), p.lock.isChecked()) == (40, 2, False), 2000)
    c.stop()
    assert (c.zoom, c.light, c.lock) == (1, 0, False) and not p.zoom.isEnabled()


def test_camera_phone_that_remembers_this_pc(cam, tmp_path):
    import camera
    w = cam()
    p, c = w.pages["camera"], w.cam
    c.start_wifi("192.168.1.7", "123456")
    assert wait(lambda: c.phase == "live", 2000) and p.known.isHidden()
    st, sent = c.stream, []
    st.trust = sent.append
    st.event("status", {"trust": {"half": "zz", "id": "a1", "name": "Pixel"}})
    st.event("status", {"trust": {"half": "4", "id": "a1", "name": "Pixel"}})  # 2 ** 2
    assert wait(lambda: sent, 2000) and len(sent) == 1
    saved_ = saved(tmp_path)["cam_phones"]
    assert [(x["id"], x["name"], x["ip"]) for x in saved_] == [("a1", "Pixel", "192.168.1.7")] and not p.known.isHidden()
    key = camera.hashlib.sha256(f"{pow(int(sent[0], 16), 2, camera.P):0512x}".encode()).digest()
    assert key.hex() == saved_[0]["key"] and st.link.keys == [key]
    c.stop()
    p.code.setText("")
    p.ip.setText("192.168.1.9")  # the phone has a new address
    p.wifi.click()
    assert wait(lambda: c.phase == "live", 2000) and c.stream.link.keys == [key] and c.stream.link.code == ""
    c.stop()
    c.forget(saved_[0])
    assert saved(tmp_path)["cam_phones"] == [] and p.known.isHidden()
    p.wifi.click()
    assert w.dialog  # again only with a code


def test_camera_old_helper_is_announced(cam, monkeypatch):
    import camera
    started = []
    monkeypatch.setattr(camera, "check_phone", lambda s: 3)
    monkeypatch.setattr(camera, "prepare", started.append)
    w = cam()
    w.serial, w.devs = "A", [A]
    w.cam.start_adb()
    assert wait(lambda: w.dialog, 2000) and i18n.t("cam.helper.old") in texts(w) and not started
    press(w)
    assert wait(lambda: started == ["A"], 2000)


def test_camera_failure_is_told(cam, monkeypatch):
    import camera
    w = cam()
    w.serial, w.devs = "A", [A]

    def broken(link, *a):
        raise camera.CamError("wait")
    monkeypatch.setattr(camera, "first", broken)
    w.cam.start_adb()
    assert wait(lambda: w.dialog, 2000) and i18n.t("cam.err.wait") in texts(w) and w.cam.phase == "off"


def test_camera_install_asks_first(cam, monkeypatch):
    import camera
    calls = []
    monkeypatch.setattr(camera, "setup", lambda mic: calls.append(mic) or (3010, ""))
    w = cam(dict(camera=0, mic=0, ours=False))
    p = w.pages["camera"]
    assert not w.cam.host and not p.install.isHidden() and p.remove.isHidden()
    w.serial, w.devs = "A", [A]
    w.cam.start_adb()  # not installed: the same explanation
    assert w.overlay and not calls and any("donationware" in x and "vb-cable.com" in x for x in texts(w))
    go = next(b for b in w.overlay.findChildren(window.QPushButton) if b.text().strip() == i18n.t("do.install"))
    w.pc.update(camera=2, mic=1, ours=True)
    QTest.mouseClick(go, Qt.MouseButton.LeftButton)
    assert wait(lambda: w.dialog and w.cam.host, 2000) and calls == [True]
    assert any(i18n.t("cam.reboot") in x for x in texts(w)) and not p.remove.isHidden()


def test_camera_needs_windows_11(cam):
    w = cam(dict(supported=False))
    w.serial, w.devs = "A", [A]
    w.cam.start_adb()
    assert w.dialog and i18n.t("cam.win11") in texts(w) and not w.cam.host
