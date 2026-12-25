"""Real Windows check of native/ (CI): installs the virtual camera and VB-CABLE, sends them a test film and a tone,
reads both back as another program would. Usage: python tests/camera_check.py FOLDER_WITH_EXE [VBCABLE_FOLDER]"""
import math
import os
import re
import struct
import subprocess
import sys
import threading
import time

EXE = os.path.join(os.path.abspath(sys.argv[1]), "adbm-cam.exe")
DLL = os.path.join(os.path.abspath(sys.argv[1]), "vcam.dll")
CABLE = os.path.abspath(sys.argv[2]) if len(sys.argv) > 2 else None
RED, GREEN, BLUE, WHITE, BLACK = (81, 90, 240), (145, 54, 34), (41, 240, 110), (235, 128, 128), (16, 128, 128)  # BT.601 Y, U, V
bad = []


def check(name, ok, note=""):
    print(("ok    " if ok else "FAIL  ") + name, note, flush=True)
    if not ok:
        bad.append(name)


def call(*a, timeout=300):
    r = subprocess.run([EXE, *a], capture_output=True, text=True, encoding="utf-8", timeout=timeout)
    print("  >", " ".join(a), "->", r.returncode, "\n    " + (r.stdout + r.stderr).strip().replace("\n", "\n    "), flush=True)
    return r.returncode, r.stdout


def state():
    return dict(x.split("=", 1) for x in call("state")[1].split())


def film(w, h):
    """Access units of an H.264 film with a color in each quarter: red, green / blue, white."""
    import imageio_ffmpeg
    q = f"s={w // 2}x{h // 2}:r=30:d=2"
    out = subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-v", "error", "-f", "lavfi", "-i",
                          f"color=red:{q}[a];color=0x00ff00:{q}[b];color=blue:{q}[c];color=white:{q}[d];[a][b]hstack[x];[c][d]hstack[y];[x][y]vstack",
                          "-pix_fmt", "yuv420p", "-c:v", "libx264", "-profile:v", "baseline", "-tune", "zerolatency", "-g", "30",
                          "-x264-params", "aud=1", "-f", "h264", "-"], capture_output=True, check=True).stdout
    return [b"\0\0\0\1\x09" + p for p in re.split(b"\0\0\0\1\x09", out)[1:]]


class Host:
    def __init__(self, camera=True):
        self.p = subprocess.Popen([EXE, "run"] + ([] if camera else ["--no-camera"]), stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        self.news, self.preview, self.lock = [], [], threading.Lock()
        self.units, self.size, self.turn, self.stop, self.tone = None, (0, 0), 0, False, False
        threading.Thread(target=self.read, daemon=True).start()
        threading.Thread(target=self.feed, daemon=True).start()

    def read(self):
        f = self.p.stdout
        while (h := f.read(16)) and len(h) == 16:
            kind, _, a, n, b = struct.unpack(">BBHIQ", h)
            d = f.read(n)
            if kind == 20:
                self.news.append(d.decode())
                print("  host:", d.decode(), flush=True)
            elif kind == 21:
                self.preview.append((a, b, d))

    def send(self, kind, data=b"", flags=0, turn=0, pts=0):
        with self.lock:
            self.p.stdin.write(struct.pack(">BBHIQ", kind, flags, turn, len(data), pts) + data)
            self.p.stdin.flush()

    def show(self, w, h, turn=0):
        u = film(w, h)
        with self.lock:
            self.units, self.size, self.turn = u, (w, h), turn
            self.fresh = True

    def feed(self):
        n = i = 0
        start = time.monotonic()
        while not self.stop:
            time.sleep(max(0, start + n / 30 - time.monotonic()))
            try:
                if self.units:
                    if self.fresh:
                        self.fresh, i = False, 0
                        self.send(1, struct.pack(">HH", *self.size))
                    self.send(2, self.units[i % len(self.units)], turn=self.turn, pts=n * 33333)
                    i += 1
                if self.tone:
                    self.send(3, b"".join(struct.pack("<h", int(12000 * math.sin(2 * math.pi * 440 * (n * 1600 + k) / 48000))) for k in range(1600)))
            except OSError:
                return
            n += 1

    def wait(self, start, sec=30):
        end = time.monotonic() + sec
        while time.monotonic() < end:
            for x in self.news:
                if x.startswith(start):
                    return x
            time.sleep(0.1)
        return ""

    def close(self):
        self.stop = True
        time.sleep(0.2)
        self.p.stdin.close()
        return self.p.wait(20)


def colors(w, points):
    """[(Y, U, V)] of the last frame read by probe at relative points."""
    with open("probe.nv12", "rb") as f:
        d = f.read()
    h = w * 9 // 16
    pitch = w if len(d) == w * h * 3 // 2 else len(d) * 2 // 3 // h
    res = []
    for x, y in points:
        x, y = int(x * w) & ~1, int(y * h) & ~1
        c = pitch * h + pitch * (y // 2) + x
        res.append((d[y * pitch + x], d[c], d[c + 1]))
    return res


def like(got, want):
    return len(got) == len(want) and all(abs(a - b) < 30 for g, w in zip(got, want) for a, b in zip(g, w))


def grab(name, width, points, want, frames=30):
    if os.path.exists("probe.nv12"):
        os.remove("probe.nv12")
    code, out = call("probe", str(frames), "probe.nv12", str(width), timeout=90)
    got = colors(width, points) if code == 0 else []
    check(name, code == 0 and like(got, want), f"{got}")
    return out


Q = [(.25, .25), (.75, .25), (.25, .75), (.75, .75)]


def camera():
    code, _ = call("setup", "--camera", DLL)
    check("camera installs", code == 0)
    s = state()
    check("camera is seen as installed", s["camera"] == s["want"] != "0")
    h = Host()
    ok = h.wait("camera=")
    check("camera starts", ok.startswith("camera=ok"), ok)
    if not ok.startswith("camera=ok"):
        return h.close()
    h.send(10, "To'xtatilgan".encode(), flags=2)
    time.sleep(1)
    grab("idle picture", 1280, [(.02, .02), (.98, .98)], [(44, 131, 126)] * 2)
    h.show(1280, 720)
    time.sleep(2)
    out = grab("720p picture", 1280, Q, [RED, GREEN, BLUE, WHITE], 90)
    ms = int(re.search(r"in (\d+) ms", out).group(1)) if "frames:" in out else 0
    check("30 pictures a second", 2300 < ms < 4500, f"90 in {ms} ms")
    grab("same picture for a 1080p program", 1920, Q, [RED, GREEN, BLUE, WHITE])
    check("preview", bool(h.preview) and h.preview[-1][:2] == (480, 270) and len(h.preview[-1][2]) == 480 * 270 * 3, len(h.preview))
    px = h.preview[-1][2][(67 * 480 + 120) * 3:][:3] if h.preview else b""
    check("preview color", len(px) == 3 and px[0] > 200 and px[1] < 60 and px[2] < 60, list(px))
    h.send(10, b"x", flags=1)
    time.sleep(1)
    grab("mirrored", 1280, Q, [GREEN, RED, WHITE, BLUE])
    h.send(10, b"x")
    h.show(1920, 1080)
    time.sleep(2)
    grab("live change to 1080p", 1920, Q, [RED, GREEN, BLUE, WHITE])
    for turn, want in ((90, [BLUE, RED, WHITE, GREEN]), (180, [WHITE, BLUE, GREEN, RED]), (270, [GREEN, WHITE, RED, BLUE])):
        h.turn = turn
        time.sleep(1)
        if turn == 180:
            grab("turned 180", 1280, Q, want)
        else:  # upright phone: the picture is in the middle, black at the sides
            grab(f"turned {turn}", 1280, [(.42, .25), (.58, .25), (.42, .75), (.58, .75), (.1, .5), (.9, .5)], want + [BLACK] * 2)
    try:  # DirectShow programs
        import imageio_ffmpeg
        r = subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-hide_banner", "-list_devices", "true", "-f", "dshow", "-i", "x"], capture_output=True, text=True)
        name = re.search(r'"(ADB Manager[^"]*)"', r.stderr)
        check("DirectShow programs see it", bool(name), name and name.group(1))
        if name:
            h.turn = 0
            r = subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-hide_banner", "-v", "error", "-f", "dshow", "-video_size", "1280x720", "-i", f"video={name.group(1)}",
                                "-frames:v", "20", "-f", "null", "-"], capture_output=True, text=True, timeout=60)
            check("DirectShow programs read it", r.returncode == 0, r.stderr[-300:])
    except subprocess.TimeoutExpired:
        check("DirectShow programs read it", False, "timeout")
    check("host closes with its input", h.close() == 0)
    time.sleep(1)
    check("camera goes with the program", call("devices")[0] == 3)


def mic():
    code, _ = call("setup", "--mic", CABLE)
    check("VB-CABLE installs silently", code == 3010, code)
    s = state()
    check("VB-CABLE driver is there", s["mic"] in "12" and s["ours"] == "1", s["mic"])
    check("VB-CABLE sound devices are there before a restart", s["mic"] == "2", "not an error by itself: a restart may be needed")
    if s["mic"] == "2":
        h = Host(camera=False)
        h.tone = True
        ok = h.wait("mic=ok")
        check("sound output opens", bool(ok), h.news)
        time.sleep(1)
        call("listen", "4000", "mic.raw")
        with open("mic.raw", "rb") as f:
            raw = f.read()
        x = struct.unpack(f"<{len(raw) // 2}h", raw)[24000:]
        rms = math.sqrt(sum(v * v for v in x) / max(1, len(x)))
        ups = [i for i, (a, b) in enumerate(zip(x, x[1:])) if a < 0 <= b]
        periods = sorted(b - a for a, b in zip(ups, ups[1:]))
        hz = 48000 / periods[len(periods) // 2] if periods else 0  # the median: noise in a gap does not count as pitch
        quiet = sum(max(map(abs, x[i:i + 96])) < 500 for i in range(0, len(x) - 96, 96)) * 2  # ms, in steps of 2 ms
        check("the tone comes out of CABLE Output", rms > 3000 and abs(hz - 440) < 15, f"rms {rms:.0f}, {hz:.0f} Hz")
        check("the sound has no gaps", quiet <= 20, f"{quiet} ms silent of {len(x) // 48} ms")  # a shared CI machine may stall once
        h.close()


def clean():
    code, _ = call("remove", "--camera", "--mic")
    check("everything is removed silently", code in (0, 3010), code)
    s = state()
    check("nothing is left", s["camera"] == "0" and s["mic"] == "0" and s["ours"] == "0", s)
    left = os.path.join(os.environ["ProgramFiles"], "ADB Manager Camera")
    print("  folder left (goes at restart):", os.path.isdir(left) and os.listdir(left))


print(state())
camera()
if CABLE:
    mic()
clean()
print("FAILED: " + ", ".join(bad) if bad else "all ok")
sys.exit(bool(bad))
