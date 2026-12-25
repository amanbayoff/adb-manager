"""Camera page: the phone as a webcam and microphone of this PC (camera.py does the work)."""
import time

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QIcon, QImage, QPixmap, QTransform
from PySide6.QtWidgets import QGridLayout, QHBoxLayout

import adbcore as core
import camera
from i18n import t
from qtui import theme
from qtui.devices import field
from qtui.pages import Page
from qtui.widgets import Combo, Slider, Switch, add, box, button, flow_row, label, scroll, setting

W, H = 480, 270


class Cam:
    """The camera of the window: outlives the page, which is rebuilt with every language or theme."""
    def __init__(self, win):
        self.win = win
        self.pc = None  # camera.state(): what is installed; None: not looked yet
        self.host = self.stream = self.token = None  # token: the attempt that runs now; older ones are ignored
        self.phase, self.usb, self.torch, self.on = "off", False, False, True  # phase: off, start, retry, live
        self.camera = self.mic = self.trouble = ""  # last news of the host and trouble of the phone
        self.video, self.phone_mic, self.preview = {}, "", False
        self.zoom, self.light, self.lock = 1, 0, False
        self.more = False  # the picture settings are unfolded

    def page(self):
        return self.win.pages.get("camera")

    def paint(self):
        p = self.page()
        if p:
            p.paint()

    # --- Windows side ---
    def look(self, then=None):
        """What is installed; the camera appears in Windows as long as the program is open."""
        def got(r):
            self.pc = dict(supported=False, camera=0, mic=0, ours=False, error=str(r)) if isinstance(r, Exception) else r
            if self.pc["camera"] == 2 and self.pc["supported"]:
                self.start_host()
            self.paint()
            if then:
                then()
        self.win.run(camera.state, got)

    def start_host(self):
        if self.host:
            return
        win = self.win
        try:
            host = self.host = camera.Host(lambda s: win.later(self.news, s), lambda w, h, d: win.later(self.picture, w, h, d),
                                           lambda: win.later(self.host_gone, host))
        except OSError as e:
            self.camera = "error " + str(e)
            return
        self.send_setup()

    def stop_host(self):
        if self.host:
            self.host.close()
        self.host, self.camera, self.mic = None, "", ""

    def host_gone(self, host):
        if host is self.host:
            self.host, self.camera = None, "error adbm-cam.exe"
            core.log("camera: adbm-cam.exe ended")
            self.stop()
            self.paint()

    def send_setup(self):
        if self.host:
            self.host.setup(self.win.cfg["cam_mirror"], self.preview, t("cam.off" if self.on else "cam.paused"))

    def news(self, line):
        core.log("camera: " + line)
        key, _, value = line.partition("=")
        if key in ("camera", "mic"):
            setattr(self, key, value)
        elif key == "video":
            self.trouble = value
        self.paint()

    def picture(self, w, h, data):
        p = self.page()
        if p and self.phase in ("live", "retry") and len(data) == w * h * 3:
            p.show_picture(QPixmap.fromImage(QImage(data, w, h, w * 3, QImage.Format.Format_RGB888)))

    def set_preview(self, on):
        if on != self.preview:
            self.preview = on
            self.send_setup()

    def usable(self, then):
        """then() if the camera is ready here; else tells what is missing."""
        win = self.win
        if self.pc is None:
            return self.look(lambda: self.usable(then))
        if self.pc["error"]:
            return win.error(t("nav.camera"), self.pc["error"])
        if not self.pc["supported"]:
            return win.info(t("nav.camera"), t("cam.win11"))
        if self.pc["camera"] != 2:
            return self.ask_setup()
        if self.camera == "denied":  # perhaps allowed meanwhile: the next click will tell
            self.stop_host()
            self.start_host()
            return win.error(t("nav.camera"), t("cam.denied"))
        self.start_host()
        if self.host:
            then()
        else:
            win.error(t("nav.camera"), t("cam.pc.error", e=self.camera[6:]))

    def ask_setup(self):
        """What will be installed and why, before Windows asks for the administrator."""
        win = self.win
        p = win.panel(t("cam.setup.title"))
        need_mic = self.pc["mic"] == 0
        mic = Switch(need_mic, lambda on: None, t("cam.setup.mic"))
        go = button(t("do.install"), "arrow_download", "acc", lambda: (p.dismiss(), self.setup(need_mic and mic.isChecked())))
        add(p.body, label(t("cam.setup.text"), wrap=True), 6, setting("camera", t("cam.setup.camera"), t("cam.setup.camera.sub"), label("")))
        if need_mic:
            add(p.body, setting("mic", t("cam.setup.mic"), t("cam.setup.mic.sub"), mic), cable_note())
        add(p.body, label(t("cam.setup.uac"), "dim", wrap=True), 6, flow_row(go, button(t("cancel"), click=p.dismiss)), None)

    def setup(self, mic):
        self.change(lambda: camera.setup(mic), t("cam.setup.done"), t("cam.setup.busy"))

    def ask_remove(self):
        self.win.ask(t("cam.remove"), t("cam.remove.ask" if self.pc["ours"] else "cam.remove.ask_camera" if self.pc["mic"] else "cam.remove.ask_only"), t("cam.remove.btn"),
                     lambda: self.change(camera.remove, t("cam.removed"), t("cam.remove.busy")), danger=True)

    def change(self, work, good, busy):
        """Install or remove: the camera must not be in use meanwhile."""
        win = self.win
        self.stop()

        def go():
            self.stop_host()
            return work()

        def done(r):
            ok, text = camera.outcome(*r)
            core.log(f"camera: {busy} {r[0]} {r[1]}")
            self.look()
            (win.info if ok else win.error)(t("nav.camera"), "\n\n".join(x for x in (good if ok else "", text) if x))
        win.task(go, done, busy=busy)

    # --- phone side ---
    def wishes(self):
        c = self.win.cfg
        return dict(cam=c["cam_facing"], h=c["cam_quality"], on=self.on, mic=c["cam_mic"], torch=self.torch, mirror=c["cam_mirror"],
                    zoom=self.zoom, light=self.light, lock=self.lock)

    def followed(self, said):
        """Somebody used the buttons on the phone (or it confirms ours): the same here."""
        if self.stream:
            self.stream.follow(said)
        for key in ("on", "torch", "zoom", "light", "lock"):
            setattr(self, key, said.get(key, getattr(self, key)))
        for key, name in (("cam", "cam_facing"), ("h", "cam_quality"), ("mic", "cam_mic"), ("mirror", "cam_mirror")):
            if key in said and said[key] != self.win.cfg[name]:
                self.win.put(name, said[key])
        self.send_setup()

    def pause(self):
        """The picture off or on; the sound and the connection stay."""
        self.on = not self.on
        self.changed()
        self.paint()

    def changed(self):
        """A control was moved: at once, also while the picture runs."""
        if self.stream:
            self.stream.set(**self.wishes())
        self.send_setup()

    def start_adb(self):
        s = self.win.need()
        if s:
            self.usable(lambda: self.check_helper(s))

    def check_helper(self, s):
        win = self.win

        def done(ver):
            if ver >= core.HELPER_VER:
                return self.begin(camera.Usb(s), s)
            win.ask(t("nav.camera"), t("cam.helper.old" if ver else "cam.helper.new"), t("do.install"), lambda: self.begin(camera.Usb(s), s))

        def work():
            try:
                return camera.check_phone(s)
            except camera.CamError as e:
                win.later(win.error, t("nav.camera"), str(e))
                raise
        win.task(work, done)

    def picture_set(self, **k):
        """Zoom, light or focus was moved."""
        for key, value in k.items():
            setattr(self, key, value)
        if self.stream:
            self.stream.set(**k)

    def fresh(self):
        self.on, self.torch, self.zoom, self.light, self.lock = True, False, 1, 0, False

    # phones that let this PC in without a code
    def phones(self):
        return camera.phones(self.win.cfg["cam_phones"])

    def keep_phone(self, phone):
        self.win.put("cam_phones", [phone] + [p for p in self.phones() if p["id"] != phone["id"]][:9])

    def forget(self, phone):
        self.win.put("cam_phones", [p for p in self.phones() if p["id"] != phone["id"]])
        self.paint()

    def trusted(self, said):
        """"Remember" was pressed on the phone."""
        got = camera.agree(said.get("half")) if isinstance(said, dict) and isinstance(self.stream.link, camera.Wifi) else None
        if not got:
            return
        half, key = got
        link = self.stream.link
        self.stream.trust(half)
        link.keys = [key]
        name = " ".join(str(said.get("name", "")).split())[:40] or link.ip
        self.keep_phone(dict(id=str(said.get("id", ""))[:40], name=name, ip=link.ip, key=key.hex()))
        core.log(t("cam.remembered", n=name))

    def start_wifi(self, ip, code):
        ip, code = ip.strip(), "".join(code.split())
        known = sorted(self.phones(), key=lambda p: p["ip"] != ip) if not code else []  # its address may be new: all keys are tried
        if not camera.IP_RE.fullmatch(ip) or not (known or code.isdigit() and len(code) == 6):
            return self.win.info(t("cam.wifi"), t("cam.wifi.bad"))
        self.win.put("cam_ip", ip)
        self.usable(lambda: self.begin(camera.Wifi(ip, code, [bytes.fromhex(p["key"]) for p in known])))

    def begin(self, link, serial=None):
        """serial: over adb, the helper on that phone is prepared first."""
        if self.phase != "off":
            return
        win, token = self.win, object()
        self.token, self.phase, self.usb, self.trouble, self.video, self.phone_mic = token, "start", bool(serial), "", {}, ""
        core.log("camera: " + (serial or link.ip))
        self.paint()
        gone = lambda: self.token is not token  # noqa: E731

        def work():
            if serial:
                camera.prepare(serial)
            return camera.first(link, 60 if serial else 0, gone)

        def done(r):
            if gone():
                if not isinstance(r, Exception):
                    r.close()
                return
            if isinstance(r, Exception):
                self.token, self.phase = None, "off"
                core.log(f"camera: {r}")
                self.paint()
                return win.error(t("nav.camera"), str(r))
            if not self.host:
                r.close()
                self.token, self.phase = None, "off"
                return self.paint()
            for p in self.phones():
                if getattr(link, "key", None) == bytes.fromhex(p["key"]) and p["ip"] != link.ip:
                    self.keep_phone(dict(p, ip=link.ip))
            self.stream = camera.Stream(r, link, self.host, self.wishes(), lambda k, v: win.later(self.event, token, k, v))
        win.run(work, done)

    def event(self, token, kind, value):
        if token is not self.token:
            return
        if kind == "status":
            self.trouble = str(value["error"]) if "error" in value else "" if "video" in value else self.trouble
            if isinstance(value.get("video"), dict):
                self.video = value["video"]
            self.phone_mic = str(value.get("mic", self.phone_mic))
            if "trust" in value and self.stream:
                self.trusted(value["trust"])
            if "set" in value:
                self.followed(camera.chosen(value["set"]))
        elif kind == "end":
            self.token, self.stream, self.phase = None, None, "off"
            self.fresh()
            if value:
                self.win.error(t("nav.camera"), value)
        else:
            self.phase = kind
        self.paint()

    def stop(self):
        if self.stream:
            self.stream.stop(close_phone=self.usb)
        self.token, self.stream, self.phase = None, None, "off"
        self.fresh()
        self.send_setup()
        self.paint()

    def close(self):
        """The window closes: the camera disappears from Windows."""
        if self.stream:
            self.stream.stop(close_phone=self.usb)
            time.sleep(0.1)  # the last words to the phone
        self.token = self.stream = None
        self.stop_host()

    def status(self):
        """(text, color name) of the status line."""
        if self.phase == "live":
            if not self.on:
                return t("cam.paused"), "warn"
            if self.trouble:
                return t("cam.busy") if self.trouble == "busy" else t("cam.trouble", e=self.trouble), "err"
            return (t("cam.live") + (f" · {self.video['w']}×{self.video['h']}" if self.video.get("w") else ""), "ok") if self.video else (t("cam.start"), "dim")
        return {"off": (t("cam.off"), "dim"), "start": (t("cam.start"), "dim"), "retry": (t("cam.retry"), "warn")}[self.phase]

    def mic_status(self):
        """(text, color name) of the microphone line."""
        if not self.win.cfg["cam_mic"]:
            return t("cam.mic.off"), "dim"
        if self.pc and self.pc["mic"] == 0:
            return t("cam.mic.none"), "warn"
        if self.pc and self.pc["mic"] == 1 and not self.mic.startswith("ok"):
            return t("cam.mic.reboot"), "warn"
        if self.phase == "live" and self.phone_mic in ("denied", "error"):
            return t("cam.mic." + self.phone_mic), "err"
        if self.mic.startswith("error"):
            return t("cam.mic.pc", e=self.mic[6:]), "err"
        return t("cam.mic.ok"), "dim"


def cable_note():
    """VB-Audio's condition for passing VB-CABLE on: its origin and that it is donationware, where the user sees it."""
    w = label(f'VB-CABLE is a donationware, all participations are welcome.<br><a href="{camera.CABLE_URL}" style="color:{theme.C["acc"]}">www.vb-cable.com</a> (VB-Audio)', "dim", wrap=True)
    w.setTextFormat(Qt.TextFormat.RichText)
    w.setOpenExternalLinks(True)
    return w


class CameraPage(Page):
    def build(self):
        win, cam = self.win, self.win.cam
        self.set_sub(t("cam.sub"))
        inner, v = box(m=(0, 0, 8, 0), gap=8)

        f, h = box(QHBoxLayout, "card", (20, 18, 20, 18), 20)
        self.view = label("")
        self.view.setFixedSize(W * 3 // 4, H * 3 // 4)
        self.view.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.view.setStyleSheet("background:#1c2028; color:#aab2c0; border-radius:8px;")
        self.view.setAccessibleName(t("cam.preview"))
        side, s = box(gap=8)
        self.state = label("", "b", wrap=True)
        self.usb = win.btn(t("cam.usb"), "usb", "acc", cam.start_adb)
        self.pause = button(t("cam.pause"), "video", click=cam.pause)
        self.halt = button(t("cam.stop"), "stop", click=cam.stop)
        add(s, self.state, label(t("cam.choose"), "dim", wrap=True), flow_row(self.usb, self.halt), flow_row(self.pause), None)
        add(h, self.view, side)
        h.setStretch(1, 1)
        v.addWidget(f)

        f, w = box(name="card", m=(20, 16, 20, 16), gap=8)
        self.ip = field("192.168.1.5", name=t("cam.ip"))
        self.ip.setText(win.cfg["cam_ip"])
        self.code = field("123456", lambda: cam.start_wifi(self.ip.text(), self.code.text()), t("cam.code"))
        self.wifi = win.btn(t("connect"), name="acc", click=lambda: cam.start_wifi(self.ip.text(), self.code.text()))
        row, h = box(QHBoxLayout, gap=8)
        add(h, self.ip, self.code, self.wifi, win.btn(t("qr.btn"), "phone_link_setup", click=self.qr))
        h.setStretch(0, 2)
        h.setStretch(1, 1)
        self.known, self.known_lay = box(gap=4)
        self.listed = None
        add(w, label(t("cam.wifi"), "b"), label(t("cam.wifi.help"), "dim", wrap=True), row, self.known)
        v.addWidget(f)

        self.facing = self.combo("cam_facing", (("front", t("cam.front")), ("back", t("cam.back"))), t("cam.which"))
        self.quality = self.combo("cam_quality", ((720, "720p"), (1080, "1080p")), t("cam.quality"))
        self.mic = Switch(win.cfg["cam_mic"], lambda on: self.put("cam_mic", on), t("cam.mic"))
        self.mirror = Switch(win.cfg["cam_mirror"], lambda on: self.put("cam_mirror", on), t("cam.mirror"))
        self.torch = Switch(cam.torch, self.set_torch, t("cam.torch"))
        self.mic_note = label("", "dim")
        add(v, 6, setting("camera", t("cam.which"), "", self.facing), setting("video", t("cam.quality"), t("cam.quality.sub"), self.quality),
            setting("mic", t("cam.mic"), t("cam.mic.sub"), flow_row(self.mic_note, self.mic)), setting("flip_horizontal", t("cam.mirror"), t("cam.mirror.sub"), self.mirror),
            setting("flashlight", t("cam.torch"), t("cam.torch.sub"), self.torch))

        self.fold = button("", "chevron_down", "flat", self.unfold)
        self.fold.setAccessibleName(t("cam.more"))
        self.more, g = box(QGridLayout, "card", (20, 14, 20, 14), 12)
        self.zoom = Slider(lambda n: self.slide(zoom=n / 10), t("cam.zoom"))
        self.light = Slider(lambda n: self.slide(light=n), t("cam.light"))
        self.lock = Switch(False, lambda on: cam.picture_set(lock=on), t("cam.lock"))
        self.zoom_text, self.light_text = label("", "dim"), label("", "dim")
        for i, (text, w, value) in enumerate(((t("cam.zoom"), self.zoom, self.zoom_text), (t("cam.light"), self.light, self.light_text), (t("cam.lock"), self.lock, None))):
            g.addWidget(label(text), i, 0)
            g.addWidget(w, i, 1)
            if value:
                value.setMinimumWidth(44)
                g.addWidget(value, i, 2)
        g.setColumnStretch(1, 1)
        self.settle = QTimer(self, singleShot=True, interval=700, timeout=self.paint)  # late echoes of a moving slider are not shown
        add(v, setting("wrench", t("cam.more"), t("cam.more.sub"), self.fold), self.more)

        self.drivers = label("", "dim", wrap=True)
        self.install = win.btn(t("do.install"), "arrow_download", click=cam.ask_setup)
        self.remove = win.btn(t("cam.remove.btn"), "delete", click=cam.ask_remove)
        f, w = box(name="card", m=(20, 16, 20, 16), gap=8)
        add(w, label(t("cam.drivers"), "b"), self.drivers, flow_row(self.install, self.remove), cable_note())
        add(v, 6, f, None)
        self.area = scroll(inner)
        self.lay.addWidget(self.area, 1)
        self.paint()

    def combo(self, key, items, name):
        c = Combo()
        for value, text in items:
            c.addItem(text, value)
        c.setCurrentIndex(max(0, c.findData(self.win.cfg[key])))
        c.setAccessibleName(name)
        c.currentIndexChanged.connect(lambda i: self.put(key, c.itemData(i)))
        return c

    def put(self, key, value):
        self.win.put(key, value)
        self.win.cam.changed()
        self.paint()

    def set_torch(self, on):
        self.win.cam.torch = on
        self.win.cam.changed()

    def unfold(self):
        self.win.cam.more = not self.win.cam.more
        self.paint()

    def slide(self, **k):
        self.settle.start()
        self.win.cam.picture_set(**k)
        self.words()

    def words(self):
        cam = self.win.cam
        step = (camera.limits(cam.video)[1] or (0, 0, 0))[2]
        self.zoom_text.setText(f"{cam.zoom:.1f}×")
        self.light_text.setText(f"{cam.light * step:+.1f}" if cam.light else "0")

    def paint_picture(self):
        """Only what the running camera can."""
        cam = self.win.cam
        self.more.setVisible(cam.more)
        self.fold.setIcon(QIcon(theme.pix("chevron_down", "fg", 16).transformed(QTransform().rotate(180 if cam.more else 0))))
        live = cam.phase == "live" and cam.on
        zooms, lights = camera.limits(cam.video) if live else (None, None)
        if not (self.settle.isActive() or self.zoom.isSliderDown() or self.light.isSliderDown()):
            for w, r, value in ((self.zoom, zooms and (round(zooms[0] * 10), round(min(zooms[1], 10) * 10)), round(cam.zoom * 10)),
                                (self.light, lights and lights[:2], cam.light)):
                w.blockSignals(True)
                w.setEnabled(bool(r))
                w.setRange(*(r or (0, 0)))
                w.setValue(value)
                w.blockSignals(False)
            self.words()
        lock = live and cam.video.get("can_lock") is True
        self.lock.setEnabled(lock)
        self.lock.setChecked(lock and cam.lock)

    def paint_known(self):
        cam = self.win.cam
        phones, free = cam.phones(), cam.phase == "off"
        self.known.setVisible(bool(phones))
        if self.listed == (phones, free):
            return
        self.listed = phones, free
        while self.known_lay.count():
            self.known_lay.takeAt(0).widget().deleteLater()
        if phones:
            self.known_lay.addWidget(label(t("cam.known"), "dim"))
        for p in phones:
            row, h = box(QHBoxLayout, gap=8)
            go = button(t("connect"), click=lambda p=p: cam.start_wifi(p["ip"], ""))
            go.setEnabled(free)
            add(h, label(f"{p['name']} · {p['ip']}", wrap=True), go, button(t("cam.forget"), name="flat", click=lambda p=p: cam.forget(p)))
            h.setStretch(0, 1)
            self.known_lay.addWidget(row)

    def shown(self):
        if self.win.cam.pc is None:
            self.win.cam.look()

    def showEvent(self, e):
        super().showEvent(e)
        self.win.cam.set_preview(True)

    def hideEvent(self, e):
        super().hideEvent(e)
        self.win.cam.set_preview(False)

    def qr(self):
        """Pairs over Wi-Fi debugging; after that the first button works without a cable."""
        self.win.show_page("devices")
        self.win.pages["devices"].qr()

    def show_picture(self, pm):
        r = self.devicePixelRatio()
        pm = pm.scaled(self.view.size() * r, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
        pm.setDevicePixelRatio(r)
        self.view.setPixmap(pm)

    @staticmethod
    def tint(w, text, name):
        w.setText(text)
        w.setObjectName(name)
        w.style().polish(w)

    def paint(self):
        cam, win = self.win.cam, self.win
        self.tint(self.state, *cam.status())
        self.tint(self.mic_note, *cam.mic_status())
        on = cam.phase != "off"
        self.usb.setVisible(not on)
        self.halt.setVisible(on)
        self.pause.setVisible(cam.phase == "live")
        self.pause.setText("  " + t("cam.pause" if cam.on else "cam.resume"))
        for c, key in ((self.facing, "cam_facing"), (self.quality, "cam_quality")):  # may be changed on the phone
            c.blockSignals(True)
            c.setCurrentIndex(max(0, c.findData(win.cfg[key])))
            c.blockSignals(False)
        self.mic.setChecked(win.cfg["cam_mic"])
        self.mirror.setChecked(win.cfg["cam_mirror"])
        win.enable(self.wifi, not on)
        if cam.phase in ("off", "start"):
            self.view.setText(t("cam.preview"))
        lamp = cam.phase == "live" and bool(cam.video.get("has_torch"))
        self.torch.setEnabled(lamp)
        self.torch.setChecked(lamp and cam.torch)
        self.paint_picture()
        self.paint_known()
        pc = cam.pc
        if pc is None:
            text = t("cam.pc.look")
        elif pc["error"] or not pc["supported"]:
            text = pc["error"] or t("cam.win11")
        else:
            seen = cam.camera[3:] if cam.camera.startswith("ok") else ""
            trouble = t("cam.denied") if cam.camera == "denied" else t("cam.pc.error", e=cam.camera[6:]) if cam.camera.startswith("error") else ""
            text = "\n".join((trouble or t(("cam.pc.camera0", "cam.pc.camera1", "cam.pc.camera2")[pc["camera"]], name=seen or "ADB Manager (Windows Virtual Camera)"),
                              t(("cam.pc.mic0", "cam.pc.mic1", "cam.pc.mic2")[pc["mic"]])))
        self.drivers.setText(text)
        ready = bool(pc and pc["supported"] and not pc["error"])
        self.install.setVisible(ready and (pc["camera"] != 2 or pc["mic"] == 0))
        self.remove.setVisible(bool(ready and (pc["camera"] or pc["ours"])))
