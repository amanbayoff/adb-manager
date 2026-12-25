"""The phone as a webcam and microphone of the PC. Phone side: android-helper/CamService; Windows side: native/ (adbm-cam.exe).
This module joins them: it starts the helper, connects to it and passes its packets on. No window code here."""
import hashlib
import hmac
import json
import os
import re
import secrets
import select
import shutil
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import time
import zipfile

import adbcore as core
from i18n import t

PORT = 47123  # CamService.PORT
MAGIC = b"ADBMCAM4"
HEAD = struct.Struct(">BBHIQ")  # type, flags, degrees, size, microseconds; the same in adbm-cam.exe
START, VIDEO, AUDIO, STATUS, PING, SETUP, IDLE, NEWS, PREVIEW = 1, 2, 3, 4, 5, 10, 11, 20, 21
SILENCE = 10  # s: the phone says something at least every 2 s
MAX_PACKET = 16 << 20
MIN_SDK = 31  # Android 12
CABLE_ZIP = "VBCABLE_Driver_Pack46.zip"  # as VB-Audio publishes it, unchanged
CABLE_SHA = "bc44e8974191a5a2427d6c979e2dab08dbb09925f3f435dfa2f0ba3e45b6eb90"
CABLE_URL = "https://www.vb-cable.com"
CANCELLED, REBOOT, CAMERA_FAILED, MIC_FAILED = 1223, 3010, 10, 11  # exit codes of adbm-cam.exe


class CamError(Exception):
    """str(e) is for the user; kind: code, busy, net, ..."""
    def __init__(self, kind, text=""):
        super().__init__(text or t("cam.err." + kind))
        self.kind = kind


# --- Windows side: adbm-cam.exe ---
def part(*names):
    """A file built into the exe, else in the source folder."""
    inside = getattr(sys, "_MEIPASS", None)
    return os.path.join(inside, *names) if inside else os.path.join(core.base_dir(), *names)


def exe(name="adbm-cam.exe"):
    p = part("cam", name)
    return p if os.path.isfile(p) else part("native", "out", "x64", name)


def call(*args, timeout=None):
    """(exit code, text) of one adbm-cam.exe command."""
    r = subprocess.run([exe(), *args], capture_output=True, stdin=subprocess.DEVNULL, timeout=timeout, creationflags=core.NO_WINDOW)
    return r.returncode, r.stdout.decode("utf-8", "replace").strip()


def state():
    """What this PC has: supported (Windows 11), camera (0 none, 1 old version, 2 ready), mic (0 none, 1 after a restart, 2 ready), ours
    (VB-CABLE was installed by us). error: the program part does not start here."""
    res = dict(supported=False, camera=0, mic=0, ours=False, error="")
    if not core.WIN or not os.path.isfile(exe()):
        res["error"] = t("cam.no_exe")
        return res
    try:
        code, out = call("state", timeout=60)
    except (OSError, subprocess.SubprocessError) as e:
        res["error"] = str(e)
        return res
    d = dict(x.split("=", 1) for x in out.split() if "=" in x)
    if code or "camera" not in d:  # Windows N without the Media Feature Pack cannot even load it
        res["error"] = t("cam.no_media", code=code & 0xFFFFFFFF)
        return res
    res.update(supported=d.get("supported") == "1", camera=0 if d["camera"] == "0" else 2 if d["camera"] == d.get("want") else 1,
               mic=int(d.get("mic", 0)), ours=d.get("ours") == "1")
    return res


def setup(mic):
    """Install the camera and, if mic, VB-CABLE; Windows asks for administrator rights once. (exit code, text)."""
    args, tmp = ["setup", "--camera", exe("vcam.dll")], None
    try:
        if mic:
            pack = part("third_party", "vbcable", CABLE_ZIP)
            with open(pack, "rb") as f:
                if hashlib.sha256(f.read()).hexdigest() != CABLE_SHA:
                    return MIC_FAILED, CABLE_ZIP + ": SHA-256"
            tmp = tempfile.mkdtemp(prefix="adbm-cable-")
            with zipfile.ZipFile(pack) as z:
                z.extractall(tmp)
            args += ["--mic", tmp]
        return call(*args)
    except (OSError, zipfile.BadZipFile) as e:
        return CAMERA_FAILED, str(e)
    finally:
        if tmp:
            shutil.rmtree(tmp, ignore_errors=True)


def remove():
    """Remove the camera, and VB-CABLE if we installed it."""
    try:
        return call("remove", "--camera", "--mic")
    except OSError as e:
        return CAMERA_FAILED, str(e)


def outcome(code, out):
    """(good, text for the user) of setup() or remove()."""
    if code == 0:
        return True, ""
    if code == REBOOT:
        return True, t("cam.reboot")
    if code == CANCELLED:
        return False, t("cam.cancelled")
    return False, t({CAMERA_FAILED: "cam.fail.camera", MIC_FAILED: "cam.fail.mic"}.get(code, "cam.fail.other"), code=code) + ("\n\n" + out if out else "")


class Host:
    """The running adbm-cam.exe: while it lives, Windows shows the camera."""
    def __init__(self, on_news, on_preview, on_exit, cmd=None):
        self.on_news, self.on_preview, self.on_exit = on_news, on_preview, on_exit
        self.p = subprocess.Popen(cmd or [exe(), "run"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, creationflags=core.NO_WINDOW)
        self.lock, self.closing = threading.Lock(), False
        threading.Thread(target=self._read, daemon=True).start()

    def _read(self):
        f = self.p.stdout
        while len(h := f.read(HEAD.size)) == HEAD.size:
            kind, _, w, n, x = HEAD.unpack(h)
            data = f.read(n)
            if len(data) != n:
                break
            if kind == NEWS:
                self.on_news(data.decode("utf-8", "replace"))
            elif kind == PREVIEW:
                self.on_preview(w, x, data)
        if not self.closing:
            self.on_exit()

    def send(self, kind, data=b"", flags=0, turn=0, pts=0):
        try:
            with self.lock:
                self.p.stdin.write(HEAD.pack(kind, flags, turn, len(data), pts) + data)
                self.p.stdin.flush()
            return True
        except (OSError, ValueError):  # it is gone
            return False

    def setup(self, mirror, preview, idle):
        return self.send(SETUP, idle.encode("utf-8"), flags=bool(mirror) | bool(preview) << 1)

    def close(self):
        """Its input ends: it takes the camera away and exits."""
        self.closing = True
        try:
            with self.lock:
                self.p.stdin.close()
        except OSError:
            pass
        try:
            self.p.wait(5)
        except subprocess.TimeoutExpired:
            self.p.kill()


# --- phone side ---
def read_exact(sock, n):
    data = bytearray()
    while len(data) < n:
        part_ = sock.recv(min(n - len(data), 1 << 18))
        if not part_:
            raise ConnectionError(t("cam.err.lost"))
        data += part_
    return bytes(data)


def connect(host, port, code, timeout=6):
    """Socket of the phone after the code (or the key of a phone that remembers this PC) was accepted. It is not sent itself."""
    try:
        s = socket.create_connection((host, port), timeout)
    except OSError as e:
        raise CamError("net") from e
    try:
        if read_exact(s, len(MAGIC)) != MAGIC:
            raise CamError("net")
        s.sendall(hmac.new(code if isinstance(code, bytes) else code.encode(), read_exact(s, 16), hashlib.sha256).digest())
        answer = read_exact(s, 1)[0]
        if answer != 1:
            raise CamError("busy" if answer == 2 else "code")
        s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        s.settimeout(SILENCE)
        return s
    except CamError:
        s.close()
        raise
    except OSError as e:
        s.close()
        raise CamError("net") from e


# Diffie-Hellman, group 14 of RFC 3526; the same in Trust.java
P = int("FFFFFFFFFFFFFFFFC90FDAA22168C234C4C6628B80DC1CD129024E088A67CC74020BBEA63B139B22514A08798E3404DD"
        "EF9519B3CD3A431B302B0A6DF25F14374FE1356D6D51C245E485B576625E7EC6F44C42E9A637ED6B0BFF5CB6F406B7EDEE386BFB5A899FA5"
        "AE9F24117C4B1FE649286651ECE45B3DC2007CB8A163BF0598DA48361C55D39A69163FA8FD24CF5F83655D23DCA3AD961C62F356208552BB"
        "9ED529077096966D670C354E4ABC9804F1746C08CA18217C32905E462E36CE3BE39E772C180E86039B2783A2EC07A28FB5C55DF06F4C52C9"
        "DE2BCBF6955817183995497CEA956AE515D2261898FA051015728E5A8AACAA68FFFFFFFFFFFFFFFF", 16)


def agree(half):
    """(our half for the phone, common key) after "remember" was pressed on it; None if its half is not usable."""
    if not isinstance(half, str) or not re.fullmatch("[0-9a-f]{1,512}", half) or not 1 < int(half, 16) < P - 1:
        return None
    x = secrets.randbits(256)
    return f"{pow(2, x, P):x}", hashlib.sha256(f"{pow(int(half, 16), x, P):0512x}".encode()).digest()


def phones(saved):
    """Usable part of the setting cam_phones: phones that let this PC in without a code."""
    good = []
    for p in saved if isinstance(saved, list) else []:
        if isinstance(p, dict) and all(isinstance(p.get(k), str) for k in ("id", "name", "ip", "key")) and re.fullmatch("[0-9a-f]{64}", p["key"]):
            good.append(p)
    return good


PERMISSIONS = ("CAMERA", "RECORD_AUDIO", "POST_NOTIFICATIONS")


def check_phone(serial):
    """Version of the helper on the phone (0: none); a CamError if this Android is too old."""
    ok, out = core.run(["-s", serial, "shell", "getprop", "ro.build.version.sdk"], timeout=15)
    if ok and out.strip().isdigit() and int(out) < MIN_SDK:
        raise CamError("android")
    return core.helper_ver(serial)


def prepare(serial):
    """The right helper on the phone, its permissions, its window. An old helper is replaced before anything is started."""
    if check_phone(serial) < core.HELPER_VER:
        ok, out = core.helper_install(serial, force=True)
        if not ok:
            raise CamError("helper", t("cam.err.helper", e=t("cam.no_apk") if out == "missing" else core.short(out)))
        if core.helper_ver(serial) < core.HELPER_VER:
            raise CamError("helper", t("cam.err.helper", e=t("cam.old_apk")))
    for p in PERMISSIONS:  # where the maker blocks this, the phone asks the user
        ok, out = core.run(["-s", serial, "shell", "pm", "grant", core.HELPER, "android.permission." + p], timeout=15)
        if not ok or out:
            core.log(f"pm grant {p}: {core.short(out)}")
    ok, out = core._act(serial, "shell", "am", "start", "-W", "-n", core.HELPER + "/.Cam", timeout=60)
    if not ok:
        raise CamError("helper", t("cam.err.helper", e=core.short(out)))


class Usb:
    """Connects over adb (cable or Wi-Fi debugging): the code is read from the phone, nobody types it."""
    def __init__(self, serial):
        self.serial, self.port = serial, None
        self.who = dict(pc=socket.gethostname(), usb=core.conn_type(serial) == "USB")  # the phone shows it

    def forward(self):
        self.close()
        ok, out = core.run(["-s", self.serial, "forward", "tcp:0", f"tcp:{PORT}"], timeout=15)
        m = re.search(r"^\d+$", out, re.M) if ok else None
        if not m:
            raise CamError("net", core.short(out) or None)
        self.port = int(m.group())

    def __call__(self):
        ok, out = core.run(["-s", self.serial, "shell", "cat", core.HELPER_FILES + "/cam.json"], timeout=15)
        try:
            code = str(json.loads(out)["code"]) if ok else ""
        except (ValueError, KeyError, TypeError):
            code = ""
        if not code:
            raise CamError("wait")
        self.forward()
        return connect("127.0.0.1", self.port, code)

    def close(self):
        if self.port:
            core.run(["-s", self.serial, "forward", "--remove", f"tcp:{self.port}"], timeout=10)
            self.port = None


class Wifi:
    """Connects straight to the address and code the phone shows; without a code: with the keys of phones that remember this PC."""
    def __init__(self, ip, code="", keys=()):
        self.ip, self.code, self.keys, self.key = ip, code, list(keys), None  # key: the one that worked
        self.who = dict(pc=socket.gethostname(), usb=False)

    def __call__(self):
        for key in self.keys:
            try:
                s = connect(self.ip, PORT, key)
                self.key = key
                return s
            except CamError as e:
                if e.kind != "code":
                    raise
        if not self.code:
            raise CamError("trust")
        return connect(self.ip, PORT, self.code)

    def close(self):
        pass


IP_RE = re.compile(r"(?:(?:25[0-5]|2[0-4]\d|1?\d?\d)\.){3}(?:25[0-5]|2[0-4]\d|1?\d?\d)")


def first(link, seconds, stop=lambda: False, pause=1.0):
    """link() until it works: the service needs a moment, the user may still be answering the permission question."""
    end = time.monotonic() + seconds
    while True:
        try:
            return link()
        except CamError as e:
            if stop() or time.monotonic() > end:
                raise
        time.sleep(pause)


def chosen(value):
    """Usable part of the state the phone told."""
    good = dict(cam=("front", "back"), h=(720, 1080), on=(True, False), mic=(True, False), torch=(True, False), mirror=(True, False))
    if not isinstance(value, dict):
        return {}
    r = {k: v for k, v in value.items() if k in good and v in good[k]}
    if number(value.get("zoom")) and 0.1 <= value["zoom"] <= 100:
        r["zoom"] = value["zoom"]
    if number(value.get("light")) and abs(value["light"]) <= 100:
        r["light"] = int(value["light"])
    if isinstance(value.get("lock"), bool):
        r["lock"] = value["lock"]
    return r


def number(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and x == x


def limits(video):
    """((least, most) zoom, (least, most, size) of a step of light) of the running camera; None: it cannot."""
    z, li = video.get("zooms"), video.get("lights")
    z = tuple(z) if isinstance(z, list) and len(z) == 2 and all(map(number, z)) and 0 < z[0] < z[1] <= 1000 else None
    li = tuple(li) if isinstance(li, list) and len(li) == 3 and all(map(number, li)) and -100 <= li[0] < li[1] <= 100 and li[2] > 0 else None
    return z, li


class Stream:
    """Passes the phone's packets to the host. on_event(kind, value): "status" dict, "live", "retry", "end" text ("" after stop())."""
    RETRY = 30  # s: how long a broken connection is tried again

    def __init__(self, sock, link, host, wishes, on_event):
        self.sock, self.link, self.host, self.on_event = sock, link, host, on_event
        self.wishes, self.stopped, self.lock = dict(wishes), threading.Event(), threading.Lock()
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()
        threading.Thread(target=self._alive, daemon=True).start()

    def set(self, **wishes):
        """cam "front"/"back", h 720/1080, on (the picture), mic, torch, mirror, zoom, light, lock (focus): works while the picture runs."""
        new = {k: v for k, v in wishes.items() if self.wishes.get(k) != v}  # the rest may just be changing on the phone
        self.wishes.update(new)
        if new:
            self._say(new)

    def follow(self, said):
        """The state the phone told ("set" of a status): also what a new connection starts with."""
        self.wishes.update(said)

    def trust(self, half):
        """Our half of the key for a phone that remembers this PC."""
        self._say({"trust": half})

    def _say(self, obj=None):
        try:
            with self.lock:
                self.sock.sendall((json.dumps(obj) if obj else "").encode() + b"\n")
        except OSError:
            pass  # the reading side notices and connects again

    def _alive(self):
        while not self.stopped.wait(2):
            self._say()

    def _run(self):
        why = ""
        while not self.stopped.is_set():
            self._say(dict(getattr(self.link, "who", {}), **self.wishes))
            self.on_event("live", None)
            try:
                self._pump()
            except (OSError, ValueError) as e:
                core.log(f"camera: {e}")
            if self.stopped.is_set():
                break
            self.sock.close()
            self.on_event("retry", None)
            try:
                s = first(self.link, self.RETRY, self.stopped.is_set, pause=2)
            except CamError as e:
                why = str(e)
                break
            with self.lock:
                self.sock = s
            if self.stopped.is_set():
                s.close()
        self.host.send(IDLE)
        self.stopped.set()
        self.sock.close()
        self.link.close()
        self.on_event("end", why)

    def _pump(self):
        heard = time.monotonic()
        while not self.stopped.is_set():
            # short waits: on Windows shutdown() of stop() does not wake a read that already waits
            if not select.select([self.sock], [], [], 0.3)[0]:
                if time.monotonic() - heard > SILENCE:
                    raise TimeoutError(t("cam.err.lost"))
                continue
            heard = time.monotonic()
            kind, flags, turn, n, pts = HEAD.unpack(read_exact(self.sock, HEAD.size))
            if n > MAX_PACKET:
                raise ValueError("packet size")
            data = read_exact(self.sock, n)
            if kind in (START, VIDEO, AUDIO):
                if not self.host.send(kind, data, flags, turn, pts):
                    raise ValueError("adbm-cam.exe")
            elif kind == STATUS:
                said = json.loads(data)
                if isinstance(said.get("video"), dict) and said["video"].get("on") is False:
                    self.host.send(IDLE)  # its last picture must not stay
                self.on_event("status", said)

    def stop(self, close_phone=False):
        """close_phone: the helper on the phone ends too (it was started from here)."""
        if self.stopped.is_set():
            return
        if close_phone:
            self._say({"quit": True})
        self.stopped.set()
        try:
            self.sock.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
