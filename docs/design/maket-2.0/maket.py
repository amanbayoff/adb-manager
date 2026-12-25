"""2.0 design mockup (PySide6): sample data only, no adb. Run: python maket.py [out_dir]  (no out_dir: opens a window)."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if len(sys.argv) > 1:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    os.environ.setdefault("QT_SCALE_FACTOR", "2")
from PySide6.QtCore import QByteArray, QPoint, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QFontDatabase, QIcon, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (QApplication, QCheckBox, QFrame, QGraphicsDropShadowEffect, QGridLayout, QHBoxLayout,
                               QLabel, QLineEdit, QProgressBar, QPushButton, QSizePolicy, QVBoxLayout, QWidget)

# Windows 11 (WinUI 3) color values
LIGHT = dict(mica="#eef2f8", layer="#f9fafc", card="#ffffff", card2="#f6f7f9", border="#e3e6ea", stroke="#d1d5db",
             fg="#1a1a1a", dim="#5f6368", acc="#0067c0", onacc="#ffffff", hover="#e4e8ef", sel="#e2e8f1",
             ok="#0f7b0f", okbg="#dff6dd", warn="#8a5a00", warnbg="#fff4ce", hard="#b3470a", hardbg="#ffe8d9",
             err="#c42b1c", errbg="#fde7e9", smoke="rgba(0,0,0,0.30)", flyout="#fbfcfd", track="#dcdfe4")
DARK = dict(mica="#1c1f26", layer="#262a31", card="#2f333b", card2="#2a2e35", border="#3a3f48", stroke="#474d57",
            fg="#ffffff", dim="#b4b9c2", acc="#4cc2ff", onacc="#00263d", hover="#2d323b", sel="#303641",
            ok="#6ccb5f", okbg="#24382a", warn="#fce100", warnbg="#433519", hard="#ffa564", hardbg="#48301f",
            err="#ff99a4", errbg="#442726", smoke="rgba(0,0,0,0.45)", flyout="#2c3038", track="#474d57")
C = dict(LIGHT)
FONT = "Segoe UI Variable Text"

NAV = [("home", "Обзор"), ("phone", "Устройства"), ("apps", "Приложения"), ("folder", "Файлы"),
       ("desktop", "Трансляция экрана"), ("phone_arrow_right", "Перенос телефона"), ("wrench", "Инструменты"),
       ("heart_pulse", "Диагностика"), ("document_text", "Журнал")]


def qss():
    return """
    * {{ font-family: "{font}"; font-size: 13px; color: {fg}; }}
    QLabel {{ background: transparent; }}
    #win {{ background: {mica}; }}
    #layer {{ background: {layer}; border: 1px solid {border}; border-right: 0; border-bottom: 0; border-top-left-radius: 8px; }}
    #card {{ background: {card}; border: 1px solid {border}; border-radius: 8px; }}
    #row {{ background: {card}; border: 1px solid {border}; border-radius: 6px; }}
    #rowsel {{ background: {sel}; border: 1px solid {acc}; border-radius: 6px; }}
    #sub {{ background: {card2}; border: 0; border-radius: 6px; }}
    #flyout {{ background: {flyout}; border: 1px solid {stroke}; border-radius: 8px; }}
    #smoke {{ background: {smoke}; }}
    #line {{ background: {border}; border: 0; }}
    #title {{ font-size: 26px; font-weight: 600; }}
    #h2 {{ font-size: 18px; font-weight: 600; }}
    #b {{ font-weight: 600; }}
    #dim {{ color: {dim}; font-size: 12px; }}
    #link {{ color: {acc}; }}
    QPushButton {{ background: {card}; border: 1px solid {stroke}; border-radius: 4px; padding: 6px 12px; }}
    QPushButton:hover {{ background: {hover}; }}
    QPushButton#acc {{ background: {acc}; color: {onacc}; border: 1px solid {acc}; font-weight: 600; }}
    QPushButton#danger {{ background: {err}; color: {onerr}; border: 1px solid {err}; font-weight: 600; }}
    QPushButton#flat, QPushButton#item, QPushButton#itemerr {{ background: transparent; border: 0; }}
    QPushButton#item, QPushButton#itemerr {{ text-align: left; padding: 7px 10px; }}
    QPushButton#item:hover, QPushButton#itemerr:hover, QPushButton#flat:hover {{ background: {hover}; }}
    QPushButton#itemerr {{ color: {err}; }}
    QLineEdit {{ background: {card}; border: 1px solid {border}; border-bottom: 1px solid {dim}; border-radius: 4px; padding: 6px 10px; }}
    QProgressBar {{ background: {track}; border: 0; border-radius: 2px; max-height: 4px; min-height: 4px; }}
    QProgressBar::chunk {{ background: {acc}; border-radius: 2px; }}
    """.format(font=FONT, onerr="#ffffff" if C["fg"] != "#ffffff" else "#3b0d0c", **C)


def pix(name, color=None, size=20):
    with open(os.path.join(HERE, "..", "..", "..", "qtui", "icons", name + ".svg"), encoding="utf-8") as f:
        svg = f.read().replace("<svg ", f'<svg fill="{color or C["fg"]}" ', 1)
    r = QApplication.primaryScreen().devicePixelRatio()
    p = QPixmap(int(size * r), int(size * r))
    p.setDevicePixelRatio(r)
    p.fill(Qt.transparent)
    q = QPainter(p)
    QSvgRenderer(QByteArray(svg.encode())).render(q, QRectF(0, 0, size, size))
    q.end()
    return p


def icon(name, color=None, size=20):
    w = QLabel()
    w.setPixmap(pix(name, color, size))
    w.setFixedSize(size, size)
    return w


def label(text, name="", wrap=False):
    w = QLabel(text)
    w.setObjectName(name)
    w.setWordWrap(wrap)
    return w


def button(text, ic=None, name="", color=None):
    b = QPushButton(("  " if ic and text else "") + text)
    b.setObjectName(name)
    if ic:
        b.setIcon(QIcon(pix(ic, color or (C["onacc"] if name == "acc" else C["err"] if name == "itemerr" else C["fg"]), 16)))
    b.setCursor(Qt.PointingHandCursor)
    return b


def box(kind=QVBoxLayout, name="", m=(0, 0, 0, 0), gap=0):
    f = QFrame()
    f.setObjectName(name)
    lay = kind(f)
    lay.setContentsMargins(*m)
    lay.setSpacing(gap)
    return f, lay


def add(lay, *items):
    """Widgets as they are, numbers as gaps, None as a stretch."""
    for x in items:
        if x is None:
            lay.addStretch(1)
        elif isinstance(x, int):
            lay.addSpacing(x)
        else:
            lay.addWidget(x)


def line():
    f = QFrame()
    f.setObjectName("line")
    f.setFixedHeight(1)
    return f


def badge(text, kind):
    w = label(text)
    w.setStyleSheet(f'background:{C[kind + "bg"]}; color:{C[kind]}; border-radius:10px; padding:3px 9px; font-size:12px; font-weight:600;')
    w.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
    return w


def tile(text, color, size=32):
    w = label(text)
    w.setAlignment(Qt.AlignCenter)
    w.setFixedSize(size, size)
    w.setStyleSheet(f"background:{color}; color:#ffffff; border-radius:{size // 4}px; font-weight:600; font-size:{size // 2 - 1}px;")
    return w


def bar(value):
    b = QProgressBar()
    b.setTextVisible(False)
    b.setValue(value)
    return b


def shadow(w):
    e = QGraphicsDropShadowEffect(w)
    e.setBlurRadius(32)
    e.setOffset(0, 8)
    e.setColor(QColor(0, 0, 0, 70))
    w.setGraphicsEffect(e)


class Check(QCheckBox):
    """Fluent check box, drawn by hand so it looks the same in every Qt style."""
    def __init__(self, on=False):
        super().__init__()
        self.setChecked(on)
        self.setFixedSize(20, 20)

    def hitButton(self, pos):
        return self.rect().contains(pos)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        on = self.isChecked()
        p.setPen(QPen(QColor(C["acc"] if on else C["dim"]), 1))
        p.setBrush(QColor(C["acc"] if on else C["card"]))
        p.drawRoundedRect(QRectF(1.5, 1.5, 17, 17), 4, 4)
        if on:
            p.drawPixmap(QPoint(3, 3), pix("checkmark", C["onacc"], 14))


class Phone(QWidget):
    """Phone silhouette with a soft wallpaper."""
    def __init__(self, w=92, h=184, a="#5b8def", b="#a06bd6"):
        super().__init__()
        self.setFixedSize(w, h)
        self.a, self.b = QColor(a), QColor(b)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        r = w * 0.15
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#15171c"))
        p.drawRoundedRect(QRectF(0, 0, w, h), r, r)
        clip = QPainterPath()
        clip.addRoundedRect(QRectF(4, 4, w - 8, h - 8), r - 4, r - 4)
        p.setClipPath(clip)
        p.fillRect(self.rect(), self.a)
        p.setBrush(self.b)
        p.drawEllipse(QRectF(-w * 0.4, h * 0.45, w * 1.5, h))
        p.setBrush(QColor(255, 255, 255, 45))
        p.drawEllipse(QRectF(w * 0.3, h * 0.62, w * 1.2, h * 0.7))
        p.setClipping(False)
        p.setBrush(QColor("#15171c"))
        p.drawEllipse(QRectF(w / 2 - 3, 9, 6, 6))


class Window(QWidget):
    def __init__(self, page, build):
        super().__init__()
        self.setObjectName("win")
        self.setAttribute(Qt.WA_StyledBackground)
        self.setWindowTitle("ADB Manager 2.0")
        self.setFixedSize(1180, 760)
        self.setStyleSheet(qss())
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(self.titlebar())
        body, lay = box(QHBoxLayout)
        root.addWidget(body, 1)
        lay.addWidget(self.nav(page))
        layer, inner = box(QVBoxLayout, "layer", (28, 20, 28, 20), 12)
        lay.addWidget(layer, 1)
        build(self, inner)

    def titlebar(self):
        f, lay = box(QHBoxLayout, "", (16, 0, 0, 0), 10)
        f.setFixedHeight(48)
        logo = QLabel()
        logo.setFixedSize(20, 20)
        pm = QPixmap(os.path.join(HERE, "..", "icon.png"))
        if not pm.isNull():
            pm = pm.scaled(40, 40, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            pm.setDevicePixelRatio(2)
            logo.setPixmap(pm)
        search = QLineEdit()
        search.setPlaceholderText("Поиск функций и приложений   (Ctrl + K)")
        search.setFixedWidth(360)
        search.setFocusPolicy(Qt.ClickFocus)
        add(lay, logo, label("ADB Manager"), None, search, None)
        for n in ("subtract", "maximize", "dismiss"):
            b = button("", n, "flat")
            b.setFixedSize(46, 48)
            b.setStyleSheet("border-radius:0;")
            lay.addWidget(b)
        lay.setSpacing(0)
        lay.insertSpacing(1, 10)
        return f

    def nav_item(self, ic, text, on):
        f, lay = box(QHBoxLayout, "", (0, 0, 10, 0), 12)
        f.setFixedHeight(38)
        f.setStyleSheet(f'QFrame {{ background:{C["sel"] if on else "transparent"}; border-radius:5px; }}')
        pill = QFrame()
        pill.setFixedSize(3, 18)
        pill.setStyleSheet(f'background:{C["acc"] if on else "transparent"}; border-radius:1px;')
        add(lay, pill, icon(ic, C["acc"] if on else None), label(text, "b" if on else ""), None)
        return f

    def nav(self, page):
        f, lay = box(QVBoxLayout, "", (6, 4, 6, 10), 3)
        f.setFixedWidth(232)
        pick, p = box(QHBoxLayout, "row", (10, 8, 10, 8), 10)
        t, tl = box(gap=0)
        add(tl, label("Galaxy A52", "b"), label("● Подключено · USB", "dim"))
        tl.itemAt(1).widget().setStyleSheet(f'color:{C["ok"]};')
        add(p, icon("phone", C["acc"]), t, None, icon("chevron_down", C["dim"], 16))
        add(lay, pick, 8)
        for ic, text in NAV:
            lay.addWidget(self.nav_item(ic, text, text == page))
        lay.addStretch(1)
        add(lay, line(), 4, self.nav_item("settings", "Настройки", page == "Настройки"))
        return f


def heading(lay, title, sub, *right):
    f, h = box(QHBoxLayout, gap=8)
    t, tl = box(gap=0)
    add(tl, label(title, "title"), label(sub, "dim"))
    add(h, t, None, *right)
    for w in right:
        h.setAlignment(w, Qt.AlignVCenter)
    lay.addWidget(f)


# --- pages ---
def overview(win, lay):
    win.power = button("Действия с телефоном", "power", "acc")
    heading(lay, "Обзор", "Состояние телефона и быстрые действия", button("Обновить", "arrow_sync"), win.power)
    row, h = box(QHBoxLayout, gap=12)
    for ic, color, name, value, sub, pct in (
            ("phone", "acc", "Телефон", "Galaxy A52", "SM-A525F", None), ("shield_checkmark", "ok", "Android", "14", "Обновление: июнь 2026", None),
            ("battery_7", "ok", "Батарея", "82 %", "31 °C · состояние хорошее", 82), ("storage", "warn", "Память", "96 из 128 ГБ", "Свободно 32 ГБ", 75)):
        c, v = box(name="card", m=(16, 12, 16, 14), gap=3)
        top, tl = box(QHBoxLayout, gap=8)
        add(tl, icon(ic, C[color], 18), label(name, "dim"), None)
        add(v, top, label(value, "h2"), label(sub, "dim"))
        if pct:
            add(v, 4, bar(pct))
        v.addStretch(1)
        h.addWidget(c, 1)
    lay.addWidget(row)

    mid, h = box(QHBoxLayout, gap=12)
    info, il = box(QHBoxLayout, "card", (20, 16, 20, 16), 24)
    t, g = box(QGridLayout, gap=9)
    g.addWidget(label("Сведения об устройстве", "b"), 0, 0, 1, 2)
    for r, (k, v) in enumerate((("Модель", "Samsung Galaxy A52"), ("Серийный номер", "R58R12ABCDE"), ("Прошивка", "One UI 6.1"),
                                ("Процессор", "Snapdragon 720G"), ("Подключение", "USB")), 1):
        g.addWidget(label(k, "dim"), r, 0)
        g.addWidget(label(v), r, 1)
    g.setColumnStretch(1, 1)
    add(il, Phone(), t)
    il.setStretch(1, 1)
    quick, q = box(QGridLayout, "card", (16, 16, 16, 16), 8)
    q.addWidget(label("Быстрые действия", "b"), 0, 0, 1, 2)
    for i, (ic, text) in enumerate((("arrow_download", "Установить APK"), ("screenshot", "Снимок экрана"), ("window_new", "Приложение в окне"),
                                    ("phone_arrow_right", "Перенос телефона"), ("delete", "Очистить кэш"), ("window_console", "Терминал"))):
        b = button(text, ic)
        b.setStyleSheet("text-align:left; padding:10px 12px;")
        q.addWidget(b, 1 + i // 2, i % 2)
    q.setRowStretch(4, 1)
    h.addWidget(info, 1)
    h.addWidget(quick, 1)
    lay.addWidget(mid)

    rec, v = box(name="card", m=(20, 12, 20, 10), gap=6)
    top, tl = box(QHBoxLayout)
    add(tl, label("Последние действия", "b"), None, label("Все", "link"))
    v.addWidget(top)
    for time, act, what in (("10:24", "Установка приложения", "telegram.apk"), ("10:22", "Снимок экрана", "Изображения\\ADB Manager"),
                            ("10:20", "Отключение приложения", "Facebook App Manager")):
        r, rl = box(QHBoxLayout, gap=12)
        a, b = label(time, "dim"), label(act)
        a.setFixedWidth(40)
        b.setFixedWidth(200)
        add(rl, a, b, label(what, "dim"), None, badge("Готово", "ok"))
        add(v, line(), r)
    lay.addWidget(rec)
    lay.addStretch(1)


RISK = {"ok": "Можно удалить", "warn": "С осторожностью", "hard": "Для опытных", "err": "Не удалять"}


def apps(win, lay):
    heading(lay, "Приложения", "Galaxy A52 · 412 приложений", button("Установить APK", "add", "acc"))
    tabs, t = box(QHBoxLayout, gap=22)
    for name, on in (("Мои", False), ("Системные", True), ("Отключённые", False), ("Удалённые", False), ("Все", False)):
        w, wl = box(gap=5)
        u = QFrame()
        u.setFixedSize(18, 3)
        u.setStyleSheet(f'background:{C["acc"] if on else "transparent"}; border-radius:1px;')
        wl.addWidget(label(name, "b" if on else ""))
        wl.addWidget(u, 0, Qt.AlignHCenter)
        t.addWidget(w)
    t.addStretch(1)
    s = QLineEdit()
    s.setPlaceholderText("Название или пакет")
    s.setFixedWidth(230)
    add(t, s)
    lay.addWidget(tabs)

    tip, h = box(QHBoxLayout, "card", (16, 10, 12, 10), 12)
    x, xl = box()
    add(xl, label("Найдено 23 приложения, которые обычно можно убрать", "b"),
        label("Рекомендации по базе известных приложений. Системные приложения можно вернуть.", "dim"))
    add(h, icon("lightbulb", C["acc"]), x, None, button("Выбрать безопасные", "checkmark"))
    lay.addWidget(tip)

    split, sp = box(QHBoxLayout, gap=12)
    lst, v = box(gap=4)
    rows = (("F", "#3b6fd4", "Facebook App Manager", "com.facebook.appmanager", "ok", 1), ("B", "#6c5ce7", "Bixby Voice", "com.samsung.android.bixby.agent", "ok", 1),
            ("G", "#2f9e6e", "Game Launcher", "com.samsung.android.game.gamehome", "ok", 0), ("П", "#d9822b", "Печать", "com.android.printspooler", "warn", 0),
            ("К", "#3a8fb7", "Калькулятор", "com.sec.android.app.popupcalculator", "warn", 0), ("N", "#7b8794", "NFC", "com.android.nfc", "hard", 0),
            ("И", "#c0392b", "Интерфейс системы", "com.android.systemui", "err", 0))
    for i, (ch, col, name, pkg, risk, on) in enumerate(rows):
        r, rl = box(QHBoxLayout, "rowsel" if i == 0 else "row", (12, 7, 8, 7), 12)
        n, nl = box()
        add(nl, label(name, "b"), label(pkg, "dim"))
        add(rl, Check(bool(on)), tile(ch, col), n, None, badge(RISK[risk], risk), button("", "more_horizontal", "flat"))
        v.addWidget(r)
    v.addStretch(1)
    sp.addWidget(lst, 1)

    d, v = box(name="card", m=(18, 16, 18, 16), gap=8)
    d.setFixedWidth(290)
    top, tl = box(QHBoxLayout, gap=12)
    n, nl = box()
    add(nl, label("Facebook App Manager", "b"), label("Версия 74.0 · 3,2 МБ", "dim"))
    add(tl, tile("F", "#3b6fd4", 44), n, None)
    add(v, top, badge(RISK["ok"], "ok"), 2, label("Что это?", "b"),
        label("Служба, которая сама обновляет приложения Facebook. Обычно предустановлена производителем.", wrap=True),
        2, label("Что будет, если убрать?", "b"),
        label("Телефон продолжит работать. Facebook, если вы им пользуетесь, будет обновляться через Play Маркет.", wrap=True), None,
        button("Отключить", "eye_off", "acc"), button("Удалить", "delete"), button("Открыть в окне", "window_new"))
    sp.addWidget(d)
    lay.addWidget(split, 1)

    foot, f = box(QHBoxLayout, "card", (16, 8, 8, 8), 8)
    add(f, label("Выбрано: 2", "b"), label("освободится около 60 МБ", "dim"), None, button("Снять выбор", name="flat"),
        button("Отключить", "eye_off"), button("Удалить", "delete"))
    lay.addWidget(foot)


def transfer(win, lay):
    heading(lay, "Перенос телефона", "Со старого телефона на новый, через компьютер")
    steps, s = box(QHBoxLayout, gap=10)
    for i, name in enumerate(("Телефоны", "Что перенести", "Копирование", "Готово")):
        done, now = i < 1, i == 1
        w = label("" if done else str(i + 1))
        w.setFixedSize(24, 24)
        w.setAlignment(Qt.AlignCenter)
        w.setStyleSheet(f'border-radius:12px; font-weight:600; font-size:12px; background:{C["acc"] if done or now else C["track"]};'
                        f'color:{C["onacc"] if done or now else C["dim"]};')
        if done:
            w.setPixmap(pix("checkmark", C["onacc"], 14))
        add(s, w, label(name, "b" if now else "dim"))
        if i < 3:
            s.addWidget(line(), 1)
    lay.addWidget(steps)

    ph, h = box(QHBoxLayout, "card", (24, 14, 24, 14), 16)
    for i, (role, name, sub, a, b) in enumerate((("Откуда", "Galaxy A52", "Android 14 · занято 96 ГБ", "#5b8def", "#a06bd6"),
                                                 ("Куда", "Galaxy S25 FE", "Android 16 · свободно 201 ГБ", "#2fa58c", "#3f7fd6"))):
        t, tl = box(gap=2)
        add(tl, None, label(role, "dim"), label(name, "h2"), label(sub, "dim"), None)
        if i:
            h.addStretch(1)
        add(h, Phone(44, 88, a, b), t)
        if not i:
            add(h, None, icon("arrow_right", C["acc"], 28))
    lay.addWidget(ph)

    for ic, name, sub, size, on in (("people", "Контакты", "348 контактов", "1 МБ", 1), ("image", "Фото и видео", "4 210 файлов", "38,4 ГБ", 1),
                                    ("apps", "Приложения", "64 приложения, без входа в аккаунты и сохранений игр", "9,7 ГБ", 1),
                                    ("folder", "Документы и загрузки", "512 файлов", "2,1 ГБ", 1),
                                    ("chat", "SMS и журнал звонков", "Только копия на компьютер", "6 МБ", 0)):
        r, rl = box(QHBoxLayout, "row", (16, 9, 16, 9), 14)
        n, nl = box()
        add(nl, label(name, "b"), label(sub, "dim"))
        add(rl, Check(bool(on)), icon(ic, C["acc"]), n, None, label(size, "dim"))
        lay.addWidget(r)
    note, nl = box(QHBoxLayout, "", (14, 9, 14, 9), 10)
    note.setStyleSheet(f'QFrame {{ background:{C["warnbg"]}; border-radius:6px; }}')
    add(nl, icon("info", C["warn"]), label("Пароли, банковские приложения и переписка WhatsApp так не переносятся: в них нужно войти заново.", wrap=True))
    nl.setStretch(1, 1)
    lay.addWidget(note)
    lay.addStretch(1)
    foot, f = box(QHBoxLayout, gap=8)
    add(f, label("Будет скопировано 50,2 ГБ", "b"), None, button("Назад"), button("Начать перенос", "phone_arrow_right", "acc"))
    lay.addWidget(foot)


# --- overlays ---
def menu(win):
    f, v = box(name="flyout", m=(5, 6, 5, 6), gap=1)
    f.setParent(win)
    f.setFixedWidth(260)

    def group(name):
        w = label(name, "dim")
        w.setContentsMargins(10, 5, 0, 3)
        v.addWidget(w)
    group("Экран")
    add(v, button("Включить экран", "eye", "item"), button("Выключить экран", "eye_off", "item"), line())
    group("Перезагрузка")
    add(v, button("Обычная", "arrow_clockwise", "item"), button("Recovery", "wrench", "item"), button("Bootloader", "window_console", "item"),
        button("Fastbootd", "usb", "item"), line(), button("Выключить телефон", "power", "itemerr"))
    shadow(f)
    f.adjustSize()
    p = win.power.mapTo(win, QPoint(win.power.width(), win.power.height() + 4))
    f.move(p.x() - f.width(), p.y())
    f.show()


def dialog(win):
    s = QFrame(win)
    s.setObjectName("smoke")
    s.setGeometry(win.rect())
    f, v = box(name="flyout", m=(24, 22, 24, 22), gap=10)
    f.setParent(s)
    f.setFixedWidth(440)
    row, h = box(QHBoxLayout, gap=8)
    no, yes = button("Отмена"), button("Выключить", name="danger")
    h.addWidget(no, 1)
    h.addWidget(yes, 1)
    add(v, label("Выключить телефон?", "h2"),
        label("Galaxy A52 будет выключен, связь с компьютером прервётся.\n\n"
              "Включить его с компьютера нельзя: только кнопкой питания на самом телефоне.", wrap=True), 10, row)
    shadow(f)
    f.adjustSize()
    f.move((s.width() - f.width()) // 2, (s.height() - f.height()) // 2)
    s.show()


SHOTS = [("1-obzor", "Обзор", overview, None, "both"), ("2-menyu", "Обзор", overview, menu, "light"), ("3-tasdiq", "Обзор", overview, dialog, "dark"),
         ("4-ilovalar", "Приложения", apps, None, "both"), ("5-kochirish", "Перенос телефона", transfer, None, "both")]


def main():
    global FONT
    app = QApplication(sys.argv)
    if FONT not in QFontDatabase.families():  # not Windows 11
        FONT = "Segoe UI"
        for path in filter(None, os.environ.get("MAKET_FONT", "").split(os.pathsep)):  # static fonts of one family
            fid = QFontDatabase.addApplicationFont(path)
            FONT = QFontDatabase.applicationFontFamilies(fid)[0]
    app.setFont(QFont(FONT))
    if len(sys.argv) < 2:
        w = Window("Обзор", overview)
        w.show()
        return app.exec()
    for name, page, build, over, modes in SHOTS:
        for mode, colors in (("light", LIGHT), ("dark", DARK)):
            if modes in ("both", mode):
                C.update(colors)
                w = Window(page, build)
                w.show()
                app.processEvents()
                if over:
                    over(w)
                    app.processEvents()
                w.grab().save(os.path.join(sys.argv[1], f"{name}-{mode}.png"))
                w.close()


if __name__ == "__main__":
    sys.exit(main())
