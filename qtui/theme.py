"""Windows 11 (Fluent) colors, style sheet and icons."""
import functools
import os

from PySide6.QtCore import QByteArray, QRectF, Qt
from PySide6.QtGui import QColor, QFontDatabase, QGuiApplication, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

from common import ACCENTS, res

LIGHT = dict(mica="#eef2f8", layer="#f9fafc", card="#ffffff", card2="#f6f7f9", border="#e3e6ea", stroke="#d1d5db",
             fg="#1a1a1a", dim="#5f6368", hover="#e4e8ef", sel="#e2e8f1",
             ok="#0f7b0f", okbg="#dff6dd", warn="#8a5a00", warnbg="#fff4ce", hard="#b3470a", hardbg="#ffe8d9",
             err="#c42b1c", errbg="#fde7e9", onerr="#ffffff", smoke="rgba(0,0,0,77)", flyout="#fbfcfd", track="#dcdfe4")
DARK = dict(mica="#1c1f26", layer="#262a31", card="#2f333b", card2="#2a2e35", border="#3a3f48", stroke="#474d57",
            fg="#ffffff", dim="#b4b9c2", hover="#2d323b", sel="#303641",
            ok="#6ccb5f", okbg="#24382a", warn="#fce100", warnbg="#433519", hard="#ffa564", hardbg="#48301f",
            err="#ff99a4", errbg="#442726", onerr="#3b0d0c", smoke="rgba(0,0,0,115)", flyout="#2c3038", track="#474d57")
WINBLUE = ("#0067c0", "#4cc2ff")  # the default accent: Windows 11's own blue, light and dark theme
C = {}  # colors in use; filled by use()


def accent(color, dark):
    """(accent, text on it) for a theme. Dark theme: a lighter tint, as Windows does."""
    if color == ACCENTS[0]:
        c = QColor(WINBLUE[dark])
    else:
        c = QColor(color)
        if dark:
            c = QColor(*(int(v + (255 - v) * 0.35) for v in (c.red(), c.green(), c.blue())))
    while True:  # a color in the middle takes neither text well: darken until one is readable
        white, black = contrast(c.name(), "#ffffff"), contrast(c.name(), "#1a1a1a")
        if max(white, black) >= 4.5:
            return c.name(), "#ffffff" if white >= black else "#1a1a1a"
        c = c.darker(104)


def contrast(a, b):
    """WCAG contrast ratio of two colors."""
    def lum(c):
        c = QColor(c)
        r, g, b = (v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4 for v in (c.redF(), c.greenF(), c.blueF()))
        return 0.2126 * r + 0.7152 * g + 0.0722 * b
    hi, lo = sorted((lum(a), lum(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def use(dark, color):
    C.clear()
    C.update(DARK if dark else LIGHT)
    C["acc"], C["onacc"] = accent(color, dark)


def frame(name):
    """The window buttons and the title are drawn by Qt in the colours of this scheme."""
    S = Qt.ColorScheme
    want = {"dark": S.Dark, "light": S.Light}.get(name, S.Unknown)
    if frame.now != want:
        frame.now = want
        QGuiApplication.styleHints().setColorScheme(want)


frame.now = Qt.ColorScheme.Unknown


def system_dark():
    return QGuiApplication.styleHints().colorScheme() == Qt.ColorScheme.Dark


def font_family():
    have = QFontDatabase.families()
    return next((f for f in ("Segoe UI Variable Text", "Segoe UI", "Open Sans") if f in have), QGuiApplication.font().family())


def qss(size):
    """size: the 8-10 pt font setting."""
    px = size + 4
    return """
    * {{ font-family: "{font}"; font-size: {px}px; color: {fg}; }}
    QLabel, QScrollArea, #clear {{ background: transparent; border: 0; }}
    #win {{ background: {mica}; }}
    #layer {{ background: {layer}; border: 1px solid {border}; border-right: 0; border-bottom: 0; border-top-left-radius: 8px; }}
    #card {{ background: {card}; border: 1px solid {border}; border-radius: 8px; }}
    #flyout, QMenu {{ background: {flyout}; border: 1px solid {stroke}; border-radius: 8px; }}
    #panel {{ background: {flyout}; border-left: 1px solid {stroke}; }}
    #smoke {{ background: {smoke}; }}
    #line {{ background: {border}; border: 0; }}
    #title {{ font-size: {h1}px; font-weight: 600; }}
    #h2 {{ font-size: {h2}px; font-weight: 600; }}
    #b {{ font-weight: 600; }}
    #dim, #ok, #warn, #err {{ font-size: {small}px; }}
    #dim {{ color: {dim}; }} #ok {{ color: {ok}; }} #warn {{ color: {warn}; }} #err {{ color: {err}; }}
    QPushButton {{ background: {card}; border: 1px solid {stroke}; border-radius: 4px; padding: 6px 12px; }}
    QPushButton:hover {{ background: {hover}; }}
    QPushButton:pressed {{ color: {dim}; }}
    QPushButton:focus {{ border: 1px solid {fg}; }}
    QPushButton:disabled {{ color: {dim}; background: {card2}; border-color: {border}; }}
    QPushButton#acc {{ background: {acc}; color: {onacc}; border: 1px solid {acc}; font-weight: 600; }}
    QPushButton#acc:focus, QPushButton#danger:focus {{ border: 1px solid {fg}; }}
    QPushButton#danger {{ background: {err}; color: {onerr}; border: 1px solid {err}; font-weight: 600; }}
    QPushButton#flat {{ background: transparent; border: 1px solid transparent; }}
    QPushButton#flat:hover {{ background: {hover}; }}
    QPushButton#flat:focus {{ border: 1px solid {fg}; }}
    QLineEdit {{ background: {card}; border: 1px solid {border}; border-bottom: 1px solid {dim}; border-radius: 4px; padding: 6px 10px;
                 selection-background-color: {acc}; selection-color: {onacc}; }}
    QLineEdit:focus {{ border-bottom: 2px solid {acc}; padding-bottom: 5px; }}
    QComboBox {{ background: {card}; border: 1px solid {stroke}; border-radius: 4px; padding: 6px 12px; min-width: 150px; }}
    QComboBox:hover {{ background: {hover}; }}
    QComboBox:focus {{ border: 1px solid {fg}; }}
    QComboBox::drop-down {{ border: 0; width: 28px; }}
    QAbstractItemView {{ background: {flyout}; border: 1px solid {stroke}; outline: 0; selection-background-color: {sel}; selection-color: {fg}; }}
    QAbstractItemView::item {{ min-height: 30px; padding-left: 8px; }}
    QTreeWidget, QPlainTextEdit, QListWidget {{ background: {card}; border: 1px solid {border}; border-radius: 8px; padding: 4px; outline: 0;
        selection-background-color: {sel}; selection-color: {fg}; }}
    QPlainTextEdit {{ selection-background-color: {acc}; selection-color: {onacc}; }}
    QTreeWidget::item {{ min-height: 32px; border: 0; border-bottom: 1px solid {card2}; }}
    QTreeWidget::item:hover {{ background: {card2}; }}
    QTreeWidget::item:selected {{ background: {sel}; color: {fg}; }}
    QHeaderView, QHeaderView::section {{ background: {card}; color: {dim}; border: 0; }}
    QHeaderView::section {{ border-bottom: 1px solid {border}; padding: 6px 4px 6px 11px; font-size: {small}px; }}
    QListView#apps {{ background: transparent; border: 0; }}
    QSlider {{ min-height: 24px; }}
    QSlider::groove:horizontal {{ background: {track}; height: 4px; border-radius: 2px; }}
    QSlider::sub-page:horizontal {{ background: {acc}; border-radius: 2px; }}
    QSlider::handle:horizontal {{ background: {acc}; border: 3px solid {card}; width: 14px; height: 14px; margin: -8px 0; border-radius: 10px; }}
    QSlider::handle:horizontal:focus {{ border-color: {fg}; }}
    QSlider::sub-page:horizontal:disabled, QSlider::handle:horizontal:disabled {{ background: {dim}; }}
    QProgressBar {{ background: {track}; border: 0; border-radius: 2px; }}
    QProgressBar::chunk {{ background: {acc}; border-radius: 2px; }}
    QPushButton#acc:disabled {{ background: {card2}; border-color: {border}; color: {dim}; }}
    QPushButton#danger:disabled {{ background: {card2}; border-color: {border}; color: {dim}; }}
    QPushButton#tile {{ text-align: left; padding: 10px 12px; }}
    QMenu::item:default {{ color: {err}; }}
    QMenu::item:disabled {{ color: {dim}; }}
    QMenu::separator {{ height: 1px; background: {border}; margin: 4px 6px; }}
    QMenu {{ padding: 4px; }}
    QMenu::item {{ padding: 7px 24px 7px 10px; border-radius: 4px; }}
    QMenu::item:selected {{ background: {hover}; }}
    QToolTip {{ background: {flyout}; color: {fg}; border: 1px solid {stroke}; padding: 4px; }}
    QScrollBar:vertical {{ background: transparent; width: 10px; margin: 0; }}
    QScrollBar::handle:vertical {{ background: {stroke}; border-radius: 3px; min-height: 30px; margin: 2px; }}
    QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; height: 0; }}
    """.format(font=font_family(), px=px, h1=px * 2, h2=px + 5, small=px - 1, **C)


@functools.lru_cache(maxsize=None)
def _pix(name, color, size, ratio):
    with open(res(os.path.join("qtui", "icons", name + ".svg")), encoding="utf-8") as f:
        svg = f.read().replace("<svg ", f'<svg fill="{color}" ', 1)
    p = QPixmap(round(size * ratio), round(size * ratio))
    p.setDevicePixelRatio(ratio)
    p.fill(Qt.GlobalColor.transparent)
    q = QPainter(p)
    QSvgRenderer(QByteArray(svg.encode())).render(q, QRectF(0, 0, size, size))
    q.end()
    return p


def pix(name, color="fg", size=20):
    """Icon qtui/icons/<name>.svg in a theme color (a key of C)."""
    return _pix(name, C[color], size, QGuiApplication.primaryScreen().devicePixelRatio())
