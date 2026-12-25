"""Camera logic with a fake phone (real sockets) and a fake adbm-cam.exe (a Python process)."""
import hashlib
import hmac
import json
import os
import socket
import sys
import threading
import time
import zipfile

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import adbcore as core  # noqa: E402
import camera  # noqa: E402

ECHO = r"""
import struct, sys
i, o = sys.stdin.buffer, sys.stdout.buffer
def say(kind, data, a=0, b=0):
    o.write(struct.pack(">BBHIQ", kind, 0, a, len(data), b) + data); o.flush()
say(20, b"camera=ok ADB Manager (Windows Virtual Camera)")
while len(h := i.read(16)) == 16:
    kind, flags, turn, n, pts = struct.unpack(">BBHIQ", h)
    data = i.read(n)
    say(20, f"got {kind} {flags} {turn} {pts} {data[:9].decode('latin1')}".encode())
    if kind == 2:
        say(21, bytes(2 * 1 * 3), 2, 1)
"""


class FakePhone:
    """CamService in Python: one client at a time, the same greeting."""
    def __init__(self, code="123456"):
        self.code, self.lines, self.socks, self.answer, self.keys = code, [], [], None, []
        self.srv = socket.create_server(("127.0.0.1", 0))
        self.port = self.srv.getsockname()[1]
        threading.Thread(target=self.serve, daemon=True).start()

    def serve(self):
        while True:
            try:
                s, _ = self.srv.accept()
            except OSError:
                return
            nonce = os.urandom(16)
            s.sendall(b"ADBMCAM4" + nonce)
            got = camera.read_exact(s, 32)
            good = got in [hmac.new(k, nonce, hashlib.sha256).digest() for k in [self.code.encode()] + self.keys]
            s.sendall(bytes([self.answer if self.answer is not None else good]))
            if good and self.answer is None:
                self.socks.append(s)
                threading.Thread(target=self.read, args=(s,), daemon=True).start()
            else:
                s.close()

    def read(self, s):
        try:
            for line in s.makefile():
                self.lines.append(line.strip())
        except OSError:
            pass

    def send(self, kind, data=b"", flags=0, turn=0, pts=0):
        self.socks[-1].sendall(camera.HEAD.pack(kind, flags, turn, len(data), pts) + data)

    def wishes(self):
        return [json.loads(x) for x in self.lines if x]


def until(cond, sec=5):
    end = time.monotonic() + sec
    while time.monotonic() < end:
        if cond():
            return True
        time.sleep(0.01)
    return False


@pytest.fixture
def phone():
    p = FakePhone()
    yield p
    p.srv.close()


@pytest.fixture
def host():
    news, pics, gone = [], [], []
    h = camera.Host(news.append, lambda *a: pics.append(a), lambda: gone.append(1), [sys.executable, "-c", ECHO])
    h.news, h.pics, h.gone = news, pics, gone
    yield h
    h.close()


def test_connect_checks_code(phone):
    camera.connect("127.0.0.1", phone.port, "123456").close()
    with pytest.raises(camera.CamError) as e:
        camera.connect("127.0.0.1", phone.port, "000000")
    assert e.value.kind == "code"
    phone.answer = 2
    with pytest.raises(camera.CamError) as e:
        camera.connect("127.0.0.1", phone.port, "123456")
    assert e.value.kind == "busy"
    phone.srv.close()
    with pytest.raises(camera.CamError) as e:
        camera.connect("127.0.0.1", 1, "123456", timeout=1)
    assert e.value.kind == "net"


def test_host_news_preview_and_exit(host):
    assert until(lambda: host.news) and host.news[0].startswith("camera=ok")
    assert host.setup(True, True, "To'xtagan")
    assert until(lambda: "got 10 3 0 0 To'xtagan" in host.news)
    host.send(camera.VIDEO, b"x", 1, 270, 5)
    assert until(lambda: host.pics) and host.pics[0] == (2, 1, bytes(6)) and "got 2 1 270 5 x" in host.news
    host.close()
    assert not host.gone and host.p.poll() == 0  # closed on purpose: not reported as a crash
    assert not host.send(camera.VIDEO, b"x")


def test_host_crash_is_reported():
    gone = []
    h = camera.Host(lambda s: None, lambda *a: None, lambda: gone.append(1), [sys.executable, "-c", "pass"])
    assert until(lambda: gone)
    h.close()


class Link:
    def __init__(self, phone):
        self.phone, self.closed = phone, 0

    def __call__(self):
        return camera.connect("127.0.0.1", self.phone.port, self.phone.code)

    def close(self):
        self.closed += 1


def test_stream_passes_packets_and_live_changes(phone, host):
    events, link = [], Link(phone)
    s = camera.Stream(link(), link, host, dict(cam="back", h=720, mic=True, torch=False), lambda k, v: events.append((k, v)))
    assert until(lambda: phone.wishes()) and phone.wishes()[0] == dict(cam="back", h=720, mic=True, torch=False)
    phone.send(camera.START, b"\x05\x00\x02\xd0")
    phone.send(camera.PING)
    phone.send(camera.VIDEO, b"frame", 1, 90, 7)
    phone.send(camera.AUDIO, b"sound")
    phone.send(camera.STATUS, b'{"video": {"cam": "back", "w": 1280, "h": 720}}')
    assert until(lambda: "got 3 0 0 0 sound" in host.news) and "got 2 1 90 7 frame" in host.news
    assert not any(n.startswith(("got 5", "got 4")) for n in host.news)
    assert until(lambda: ("status", {"video": {"cam": "back", "w": 1280, "h": 720}}) in events)
    s.set(cam="front", mic=False)
    assert until(lambda: phone.wishes()[-1] == dict(cam="front", mic=False))  # only what changed
    s.stop(close_phone=True)
    assert until(lambda: events[-1] == ("end", "")) and link.closed == 1
    assert until(lambda: phone.wishes()[-1] == {"quit": True})
    assert until(lambda: any(n.startswith("got 11") for n in host.news))  # the idle picture


def test_stream_comes_back_with_the_last_choice(phone, host):
    events, link = [], Link(phone)
    s = camera.Stream(link(), link, host, dict(cam="back", h=720, mic=True, torch=False), lambda k, v: events.append(k))
    assert until(lambda: phone.wishes())
    s.set(h=1080)
    assert until(lambda: len(phone.wishes()) == 2)
    phone.socks[0].shutdown(socket.SHUT_RDWR)
    assert until(lambda: len(phone.socks) == 2 and len(phone.wishes()) == 3)
    assert phone.wishes()[-1]["h"] == 1080 and until(lambda: events == ["live", "retry", "live"])
    s.stop()


def test_stop_does_not_wait_for_a_silent_phone(phone, host):
    """As on Windows, where shutdown() does not wake the read."""
    class Deaf:
        def __init__(self, s):
            self.s = s

        def shutdown(self, how):
            pass

        def __getattr__(self, name):
            return getattr(self.s, name)
    events, link = [], Link(phone)
    s = camera.Stream(Deaf(link()), link, host, dict(cam="back"), lambda k, v: events.append(k))
    assert until(lambda: phone.wishes())
    s.stop()
    assert until(lambda: events[-1] == "end", 2)


def test_silent_phone_is_connected_again(phone, host, monkeypatch):
    monkeypatch.setattr(camera, "SILENCE", 0.5)
    events, link = [], Link(phone)
    s = camera.Stream(link(), link, host, dict(cam="back"), lambda k, v: events.append(k))
    assert until(lambda: events[:3] == ["live", "retry", "live"])
    s.stop()


def test_picture_off_on_the_phone(phone, host):
    events, link = [], Link(phone)
    s = camera.Stream(link(), link, host, dict(cam="back", on=True), lambda k, v: events.append((k, v)))
    assert until(lambda: phone.wishes())
    phone.send(camera.VIDEO, b"last")
    phone.send(camera.STATUS, b'{"video": {"on": false}}')
    phone.send(camera.AUDIO, b"sound")
    assert until(lambda: any(n.startswith("got 3") for n in host.news))
    kinds = [n.split()[1] for n in host.news if n.startswith("got")]
    assert kinds == ["2", "11", "3"]  # the idle picture replaces the last one, the sound goes on
    s.follow(dict(cam="front", on=False))
    phone.socks[0].shutdown(socket.SHUT_RDWR)
    assert until(lambda: len(phone.wishes()) == 2) and phone.wishes()[-1] == dict(cam="front", on=False)  # the phone's choice survives
    s.set(cam="front", on=False)  # nothing new: nothing said
    s.set(on=True)
    assert until(lambda: len(phone.wishes()) == 3) and phone.wishes()[-1] == dict(on=True)
    s.stop()


def test_remembered_pc_needs_no_code(phone, monkeypatch):
    monkeypatch.setattr(camera, "PORT", phone.port)
    phone.keys = [b"k" * 32]
    link = camera.Wifi("127.0.0.1", "", [b"x" * 32, b"k" * 32])
    link().close()
    assert link.key == b"k" * 32
    phone.keys = []  # forgotten on the phone
    with pytest.raises(camera.CamError) as e:
        link()
    assert e.value.kind == "trust"
    link.code = "123456"
    link().close()


def test_both_sides_agree_on_a_key():
    x = 12345678901234567890
    half, key = camera.agree(f"{pow(2, x, camera.P):x}")
    assert key == hashlib.sha256(f"{pow(int(half, 16), x, camera.P):0512x}".encode()).digest()
    for wrong in ("0", "1", f"{camera.P - 1:x}", f"{camera.P:x}", "-5", "", None, "f" * 600):
        assert camera.agree(wrong) is None
    trust = open(os.path.join(ROOT, "android-helper", "Trust.java"), encoding="utf-8").read()
    assert "".join(camera.re.findall('"([0-9A-F]{40,})"', trust)) == f"{camera.P:X}"


def test_saved_phones_and_limits_are_checked():
    p = dict(id="1", name="Pixel", ip="10.0.0.2", key="a" * 64)
    assert camera.phones([p, dict(p, key="zz"), dict(p, ip=5), "x"]) == [p] and camera.phones(None) == []
    assert camera.limits(dict(zooms=[0.5, 8.0], lights=[-12, 12, 0.5])) == ((0.5, 8.0), (-12, 12, 0.5))
    assert camera.limits(dict(zooms=[8, 1], lights=[0, 0, 0])) == (None, None) == camera.limits(dict(zooms="x", lights=[1, "a", 2]))


def test_only_sane_choices_are_taken():
    assert camera.chosen(dict(zoom=1.5, light=-3, lock=True)) == dict(zoom=1.5, light=-3, lock=True)
    assert camera.chosen(dict(zoom="2", light=True, lock=1)) == {} == camera.chosen(dict(zoom=float("nan"), light=1000))
    assert camera.chosen(dict(cam="front", h=1080, on=False, x=1)) == dict(cam="front", h=1080, on=False)
    assert camera.chosen(dict(cam="side", h=5, mic="yes", torch=[1])) == {} == camera.chosen("text")


def test_stream_gives_up_when_the_phone_is_gone(phone, host, monkeypatch):
    monkeypatch.setattr(camera.Stream, "RETRY", 0)
    events, link = [], Link(phone)
    camera.Stream(link(), link, host, dict(cam="back"), lambda k, v: events.append((k, v)))
    assert until(lambda: phone.wishes())
    phone.answer = 0
    phone.socks[0].shutdown(socket.SHUT_RDWR)
    assert until(lambda: events[-1][0] == "end") and events[-1][1] == str(camera.CamError("code"))


# --- the phone is prepared ---
class Adb:
    def __init__(self, sdk="34", ver=0, json_text='{"port": 47123, "code": "123456"}'):
        self.sdk, self.ver, self.calls, self.json, self.apk, self.new = sdk, ver, [], json_text, True, core.HELPER_VER

    def run(self, args, **k):
        a = args[2:]
        self.calls.append(" ".join(a))
        if a[1:3] == ["getprop", "ro.build.version.sdk"]:
            return True, self.sdk
        if a[1:3] == ["dumpsys", "package"]:
            return True, f"    versionCode={self.ver} minSdk=21 targetSdk=34" if self.ver else "Unable to find package"
        if a[1:2] == ["cat"]:
            return bool(self.json), self.json
        if a[:1] == ["forward"] and a[1] != "--remove":
            return True, "* daemon started successfully\n40001"
        return True, ""

    def install(self, s, force=False):
        self.calls.append(f"install force={force}")
        if not self.apk:
            return False, "missing"
        self.ver = self.new
        return True, "Success"


@pytest.fixture
def adb(monkeypatch):
    a = Adb()
    monkeypatch.setattr(core, "run", a.run)
    monkeypatch.setattr(core, "helper_install", a.install)
    return a


def test_old_helper_is_replaced_before_start(adb):
    adb.ver = 3
    camera.prepare("S")
    start = next(i for i, c in enumerate(adb.calls) if "am start" in c)
    assert adb.calls.index("install force=True") < start and adb.calls[start].endswith(core.HELPER + "/.Cam")
    grants = [c for c in adb.calls if "pm grant" in c]
    assert [g.split(".")[-1] for g in grants] == ["CAMERA", "RECORD_AUDIO", "POST_NOTIFICATIONS"]


def test_current_helper_is_not_reinstalled(adb):
    adb.ver = core.HELPER_VER
    camera.prepare("S")
    assert "install force=True" not in adb.calls


def test_bad_helper_or_android_is_told(adb):
    adb.new = 3  # the bundled APK is old
    with pytest.raises(camera.CamError):
        camera.prepare("S")
    adb.apk = False
    with pytest.raises(camera.CamError):
        camera.prepare("S")
    adb.sdk = "30"
    with pytest.raises(camera.CamError) as e:
        camera.check_phone("S")
    assert e.value.kind == "android" and not any("am start" in c for c in adb.calls)


def test_usb_link_reads_the_code_and_cleans_up(adb, monkeypatch):
    seen = []
    monkeypatch.setattr(camera, "connect", lambda h, p, c: seen.append((h, p, c)))
    link = camera.Usb("S")
    link()
    link()
    assert seen == [("127.0.0.1", 40001, "123456")] * 2
    link.close()
    assert adb.calls.count("forward --remove tcp:40001") == 2  # no forgotten forwards
    adb.json = ""
    with pytest.raises(camera.CamError) as e:
        link()
    assert e.value.kind == "wait"


# --- Windows side ---
def test_state(monkeypatch, tmp_path):
    monkeypatch.setattr(core, "WIN", True)
    monkeypatch.setattr(camera, "exe", lambda name="adbm-cam.exe": __file__)
    for out, code, want in (("build=26100\nsupported=1\ncamera=1\nwant=1\nmic=2\nours=1", 0, (True, 2, 2, True)),
                            ("build=26100\nsupported=1\ncamera=1\nwant=2\nmic=1\nours=0", 0, (True, 1, 1, False)),
                            ("build=19045\nsupported=0\ncamera=0\nwant=1\nmic=0\nours=0", 0, (False, 0, 0, False))):
        monkeypatch.setattr(camera, "call", lambda *a, r=(code, out), **k: r)
        s = camera.state()
        assert (s["supported"], s["camera"], s["mic"], s["ours"]) == want and not s["error"]
    monkeypatch.setattr(camera, "call", lambda *a, **k: (0xC0000135, ""))  # Windows N: a DLL is missing
    assert "3221225781" in camera.state()["error"]


def test_cable_package_is_the_original():
    with open(os.path.join(ROOT, "third_party", "vbcable", camera.CABLE_ZIP), "rb") as f:
        assert hashlib.sha256(f.read()).hexdigest() == camera.CABLE_SHA


def test_setup_unpacks_the_cable_only_if_wanted(monkeypatch):
    seen = []

    def call(*a, **k):
        seen.append(a)
        if "--mic" in a:
            assert os.path.isfile(os.path.join(a[a.index("--mic") + 1], "VBCABLE_Setup_x64.exe"))
        return 0, ""
    monkeypatch.setattr(camera, "call", call)
    assert camera.setup(False) == (0, "") and "--mic" not in seen[0]
    assert camera.setup(True) == (0, "") and not os.path.exists(seen[1][-1])  # the temporary folder is gone
    monkeypatch.setattr(camera, "CABLE_SHA", "0" * 64)
    assert camera.setup(True)[0] == camera.MIC_FAILED and len(seen) == 2


def test_outcome_texts():
    assert camera.outcome(0, "x") == (True, "")
    assert camera.outcome(3010, "")[0] and camera.outcome(3010, "")[1]
    texts = {camera.outcome(c, "")[1] for c in (1223, 10, 11, 5)}
    assert len(texts) == 4 and not camera.outcome(1223, "")[0] and camera.outcome(11, "why")[1].endswith("why")


def test_ip_check():
    for good in ("192.168.1.5", "10.0.0.255"):
        assert camera.IP_RE.fullmatch(good)
    for wrong in ("192.168.1", "300.1.1.1", "1.2.3.4:5", "a.b.c.d", ""):
        assert not camera.IP_RE.fullmatch(wrong)


def test_versions_agree():
    """Python, the APK and the index file must name the same helper version; both sides the same port."""
    read = lambda n: open(os.path.join(ROOT, "android-helper", n), encoding="utf-8").read()  # noqa: E731
    assert f'versionCode="{core.HELPER_VER}"' in read("AndroidManifest.xml") and f'put("helper", {core.HELPER_VER})' in read("Dump.java")
    assert f"PORT = {camera.PORT}" in read("CamService.java")
    assert zipfile.is_zipfile(os.path.join(ROOT, "third_party", "vbcable", camera.CABLE_ZIP))
