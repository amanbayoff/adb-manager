"""Rounded look for tkinter: cards, nav pills and ttk buttons (standard library only)."""
import math
import tkinter as tk
from tkinter import ttk

R = 10  # px: card and pill corner radius
BR = 7  # px: button corner radius


def blend(a, b, k):
    """Color between a (k=0) and b (k=1)."""
    x, y = int(a[1:], 16), int(b[1:], 16)
    return "#" + "".join(f"{round((x >> s & 255) * (1 - k) + (y >> s & 255) * k):02x}" for s in (16, 8, 0))


def corners(frame, r=R, pad=(0, 0, 0, 0)):
    """Four small canvases over the frame's corners; paint() draws what lies outside the arc.
    pad: the ttk padding of the frame (place() counts from inside it)."""
    cvs = [tk.Canvas(frame, width=r, height=r, highlightthickness=0, bd=0) for _ in range(4)]
    left, top, right, bottom = pad
    for cv, (rx, ry) in zip(cvs, ((0, 0), (1, 0), (0, 1), (1, 1))):
        cv.place(relx=rx, rely=ry, x=-r * rx - (right if rx else left), y=-r * ry - (bottom if ry else top))
    frame.bind("<Configure>", lambda e: [tk.Misc.tkraise(cv) for cv in cvs], add="+")
    frame.corner_cvs = cvs
    return cvs


def paint(cvs, bg, fill, line, r=R):
    """bg: color behind the frame; fill, line: the frame's own."""
    for i, cv in enumerate(cvs):
        ox, oy = (-r if i % 2 else 0), (-r if i > 1 else 0)
        cv.configure(bg=bg)
        cv.delete("all")
        cv.create_oval(ox + .5, oy + .5, ox + 2 * r - .5, oy + 2 * r - .5, fill=fill, outline=line)


class Card(ttk.Frame):
    """Card.TFrame with rounded corners. colors = (page background, card, border): set by the theme."""
    colors = ("#ffffff", "#ffffff", "#cccccc")

    def __init__(self, parent, **kw):
        kw.setdefault("style", "Card.TFrame")
        super().__init__(parent, **kw)
        p = kw.get("padding", 0)
        p = tuple(p) if isinstance(p, (tuple, list)) else (p,)
        p = {1: p * 4, 2: p * 2, 4: p}[len(p)]
        paint(corners(self, pad=tuple(int(x) for x in p)), *Card.colors)


def round_image(w, h, r, fill, line, bg):
    """w x h rounded rectangle with a 1 px border, anti-aliased corners; the middle stretches (ttk border=r)."""
    img = tk.PhotoImage(width=w, height=h)
    rows = []
    for y in range(h):
        row = []
        for x in range(w):
            dx = max(r - x - .5, 0, x + .5 - (w - r))
            dy = max(r - y - .5, 0, y + .5 - (h - r))
            d = math.hypot(dx, dy)
            outer = min(max(r - d + .5, 0), 1)
            inner = min(max(r - 1 - d + .5, 0), 1)
            row.append(blend(blend(bg, line, outer), fill, inner))
        rows.append("{" + " ".join(row) + "}")
    img.put(" ".join(rows))
    return img


_n = [0]  # element names are per Tcl interpreter: never reuse one


def round_button(style, name, bg, states, keep):
    """Give ttk style `name` (e.g. "TButton") rounded images. states: (fill, line) for normal, active, disabled.
    A theme change builds new elements (ttk cannot redefine one)."""
    _n[0] += 1
    size = 2 * BR + 2
    imgs = [round_image(size, size, BR, f, l, bg) for f, l in states]
    keep.extend(imgs)
    el = f"Round.{name}.{_n[0]}"
    style.element_create(el, "image", imgs[0], ("disabled", imgs[2]), ("pressed", imgs[1]), ("active", imgs[1]),
                         border=BR, padding=0, sticky="nsew")
    style.layout(name, [(el, {"sticky": "nswe", "children": [
        ("Button.padding", {"sticky": "nswe", "children": [("Button.label", {"sticky": "nswe"})]})]})])


def draw_robot(cv, x, y, size, color, face):
    """Android-like robot drawn on canvas cv in a size x size box at (x, y)."""
    s = size / 100

    def p(*xy):
        return [x + v * s if i % 2 == 0 else y + v * s for i, v in enumerate(xy)]
    cv.create_arc(*p(22, 22, 78, 78), start=0, extent=180, fill=color, outline=color)
    for ex in (38, 57):
        cv.create_oval(*p(ex, 35, ex + 5, 40), fill=face, outline=face)
    for a, b, c, d in ((33, 25, 27, 14), (67, 25, 73, 14), (14, 58, 14, 76), (86, 58, 86, 76), (38, 82, 38, 94), (62, 82, 62, 94)):
        cv.create_line(*p(a, b, c, d), fill=color, width=max(2, 8 * s), capstyle="round")
    cv.create_polygon(*p(22, 54, 78, 54, 78, 80, 70, 87, 30, 87, 22, 80), fill=color, outline=color, smooth=True)


def monitor(parent, w, h, bg, color, face):
    """Computer screen with the robot on it: picture for the screen mirroring page."""
    cv = tk.Canvas(parent, width=w, height=h, bg=bg, highlightthickness=0, bd=0)
    sh = h - 26
    cv.create_polygon(4, 4, w - 4, 4, w - 4, sh, 4, sh, smooth=False, fill=blend(bg, color, .08), outline=color, width=3)
    cv.create_line(w / 2, sh, w / 2, h - 8, fill=color, width=4)
    cv.create_line(w / 2 - 28, h - 6, w / 2 + 28, h - 6, fill=color, width=5, capstyle="round")
    r = min(w, sh) * .55
    draw_robot(cv, (w - r) / 2, (sh - r) / 2 + 2, r, color, bg)
    return cv
