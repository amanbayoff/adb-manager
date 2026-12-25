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
    assert not any("uninstall" in c for c in adb.calls) and not copied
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
    w, p = apps, apps.pages["apps"]
    monkeypatch.setattr(core, "debloat", lambda s, n: [("com.maker.ads", 1), ("com.app.one", n)])
    p.wizard()
    idle(w)
    o = w.overlay
    assert set(o.table.ids()) == {"com.maker.ads", "com.app.one"}
    o.table.toggle(o.table.rows()[1])
    QTest.mouseClick(o.go, Qt.MouseButton.LeftButton)
    assert "com.maker.ads" in w.dialog.text and "com.app.one" not in w.dialog.text
    press(w)
    idle(w)
    assert [c.split()[-1] for c in adb.calls if "disable-user" in c] == ["com.maker.ads"]
    press(w)
    from qtui.widgets import Tabs
    o.findChild(Tabs).pick(4)
    idle(w)
    assert o.table.ids() == [] and not o.go.isEnabled()  # «Maximum»: the user picks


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
    p.permissions("com.app.one")
    idle(w)
    o = w.overlay
    assert {o.table.id(i) for i in o.table.rows()} == {("com.app.one", cam), ("com.app.one", mic)}
    o.table.check([("com.app.one", cam)])
    QTest.mouseClick(o.go, Qt.MouseButton.LeftButton)
    idle(w)
    assert sent == [("A", "com.app.one", cam, False)] and i18n.t("perm.on") not in [i.text(3) for i in o.table.rows()]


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
