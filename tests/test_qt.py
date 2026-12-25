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
from qtui import config, theme, window  # noqa: E402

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
    assert len([a for a in w.menu.actions() if not a.isSeparator()]) == 4
    w.menu.close()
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
    assert wait(lambda: w.dev_error == "boom", 3000)
    assert not w.polling and w.devs == []


def test_no_adb(make, monkeypatch):
    w = make()
    monkeypatch.setattr(core, "find_adb", lambda base=None: None)
    core.ADB = None
    w.poll()
    assert i18n.t("adb.missing") in w.pick.toolTip()


def test_dialog_only_yes_acts(make, qapp):
    w, hits = make(), []
    d = w.ask("Q", "text", "Yes", lambda: hits.append(1), danger=True)
    assert d.focusWidget() is d.no  # Enter on a dangerous question must not confirm
    QTest.keyClick(d.no, Qt.Key.Key_Escape)
    assert w.overlay is None and not hits
    d = w.ask("Q", "text", "Yes", lambda: hits.append(1), danger=True)
    QTest.keyClick(d.no, Qt.Key.Key_Return)
    assert w.overlay is None and not hits
    d = w.ask("Q", "text", "Yes", lambda: hits.append(1))
    QTest.mouseClick(d.yes, Qt.MouseButton.LeftButton)
    assert hits == [1] and w.overlay is None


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
