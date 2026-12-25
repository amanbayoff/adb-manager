"""Updates of scrcpy, adb and the app list: nothing here touches the internet; the "programs" are fake."""
import hashlib
import io
import json
import os
import sys
import zipfile

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import adbcore as core  # noqa: E402
import components as c  # noqa: E402
import debloat  # noqa: E402


def xml(*packs):
    return ("<r><channel id='channel-0'>stable</channel><channel id='channel-2'>dev</channel>" + "".join(
        f"<remotePackage path='platform-tools'><revision><major>{v[0]}</major><minor>{v[1]}</minor><micro>{v[2]}</micro></revision>"
        f"<channelRef ref='{ch}'/><archives><archive><complete><checksum>{'a' * 40}</checksum><url>platform-tools_r{'.'.join(v)}-linux.zip</url>"
        f"</complete><host-os>linux</host-os></archive><archive><complete><checksum>{'b' * 40}</checksum>"
        f"<url>{url or 'platform-tools_r' + '.'.join(v) + '-win.zip'}</url></complete><host-os>windows</host-os></archive></archives></remotePackage>"
        for v, ch, url in packs) + "</r>").encode()


def release(tag="v5.1", digest="sha256:" + "c" * 64, url=None):
    v = tag.lstrip("v")
    return json.dumps({"tag_name": tag, "assets": [{"name": "SHA256SUMS.txt"}, {
        "name": f"scrcpy-win64-v{v}.zip", "digest": digest,
        "browser_download_url": url or f"{c.SCRCPY_FILES}{tag}/scrcpy-win64-v{v}.zip"}]}).encode()


def zipped(files):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        for n, data in files.items():
            z.writestr(n, data)
    return b.getvalue()


SCRCPY = {"scrcpy-win64-v5.1/scrcpy.exe": "scrcpy 5.1", "scrcpy-win64-v5.1/scrcpy-server": "s", "scrcpy-win64-v5.1/data/x.txt": "x",
          "scrcpy-win64-v5.1/adb.exe": "second adb", "scrcpy-win64-v5.1/AdbWinApi.dll": "d"}
TOOLS = {"platform-tools/adb.exe": "Version 38.0.0", "platform-tools/AdbWinApi.dll": "new", "platform-tools/AdbWinUsbApi.dll": "new",
         "platform-tools/fastboot.exe": "f"}

CALLS = []  # adb commands


@pytest.fixture
def pc(monkeypatch, tmp_path):
    """A Windows program folder with scrcpy 5.0.1 and adb 37.0.3; an exe "prints" its own text."""
    base = tmp_path / "app"
    (base / "scrcpy").mkdir(parents=True)
    for n, text in {"scrcpy/scrcpy.exe": "scrcpy 5.0.1", "scrcpy/scrcpy-server": "old", "scrcpy/NOTICE.txt": "licences", "scrcpy/gone.dll": "",
                    "adb.exe": "Version 37.0.3", "AdbWinApi.dll": "old", "AdbWinUsbApi.dll": "old", "settings.json": "{}"}.items():
        (base / n).write_text(text)
    monkeypatch.setattr(core, "WIN", True)
    monkeypatch.setattr(core, "base_dir", lambda: str(base))
    monkeypatch.setattr(core, "data_dir", lambda: str(tmp_path))
    monkeypatch.setattr(core, "ADB", str(base / "adb.exe"))
    monkeypatch.setattr(core, "devices", lambda: [("A", "device", ""), ("192.168.1.5:5555", "device", "")])
    monkeypatch.setattr(c, "mirroring", lambda: False)
    monkeypatch.setattr(c.time, "sleep", lambda s: None)

    def version(exe, pattern):
        try:
            m = c.re.search(pattern, open(exe).read())
        except OSError:
            m = None
        return m.group(1) if m else ""
    monkeypatch.setattr(c, "_version", version)
    CALLS.clear()
    monkeypatch.setattr(core, "run", lambda a, **k: (CALLS.append(a), (True, ""))[1])
    return base


@pytest.fixture
def net(monkeypatch):
    """core._get answers from this dict; a missing address: no internet."""
    pages = {c.SCRCPY_API: release(), c.ADB_DIR + "repository2-3.xml": xml((("38", "0", "0"), "channel-0", None)),
             c.UAD_API: json.dumps([{"commit": {"committer": {"date": "2026-12-01T10:00:00Z"}}}]).encode()}

    def get(url, limit, host=None):
        if url not in pages:
            raise OSError("no internet")
        return pages[url]
    monkeypatch.setattr(core, "_get", get)
    return pages


def serve(monkeypatch, data):
    class R(io.BytesIO):
        headers = {"Content-Length": str(len(data))}

        def geturl(self):
            return f"https://{c.GOOGLE}/x"
    monkeypatch.setattr(c.updater, "_open", lambda url: R(data))
    monkeypatch.setattr(c.urllib.request, "urlopen", lambda *a, **k: R(data))


def item(id_, data, new):
    return dict(id=id_, new=new, url="https://x/y.zip", sum=hashlib.new("sha1" if id_ == "adb" else "sha256", data).hexdigest())


def tree(base):
    return {os.path.relpath(os.path.join(d, f), base).replace(os.sep, "/"): open(os.path.join(d, f)).read() for d, _, fs in os.walk(base) for f in fs}


def test_only_stable_adb_for_windows(net):
    net[c.ADB_DIR + "repository2-3.xml"] = xml((("37", "0", "4"), "channel-2", None), (("37", "0", "3"), "channel-0", None),
                                               (("36", "0", "9"), "channel-0", None))
    r = c.latest_adb()
    assert r["new"] == "37.0.3" and r["url"] == c.ADB_DIR + "platform-tools_r37.0.3-win.zip" and r["sum"] == "b" * 40
    net[c.ADB_DIR + "repository2-3.xml"] = xml((("37", "0", "3"), "channel-0", "https://evil.example/a-win.zip"))
    with pytest.raises(ValueError):
        c.latest_adb()


@pytest.mark.parametrize("bad", [release(digest=None), release(digest="md5:1"), release(url="https://evil.example/x.zip"), release(tag="v5.1-beta")])
def test_scrcpy_without_checksum_or_from_elsewhere_is_refused(net, bad):
    net[c.SCRCPY_API] = bad
    with pytest.raises(ValueError):
        c.latest_scrcpy()


def states():
    return {x["id"]: x["state"] for x in c.check()}


def test_states(pc, net, monkeypatch):
    assert states() == {"scrcpy": "new", "adb": "new", "uad": "missing", "helper": "app"}
    net[c.SCRCPY_API], net[c.ADB_DIR + "repository2-3.xml"] = release("v6.0"), xml((("37", "0", "3"), "channel-0", None))
    os.makedirs(os.path.dirname(debloat.path()))
    open(debloat.path(), "w").close()
    os.utime(debloat.path(), (1, 1))
    assert states() == {"scrcpy": "untested", "adb": "latest", "uad": "new", "helper": "app"}
    os.utime(debloat.path(), (4e9, 4e9))
    net[c.SCRCPY_API] = release("v5.0.1")
    assert states() == {"scrcpy": "latest", "adb": "latest", "uad": "latest", "helper": "app"}
    (pc / "scrcpy.exe").write_text("scrcpy 4.0")  # the user's own one is found first
    assert states()["scrcpy"] == "own"
    monkeypatch.setattr(core, "WIN", False)
    monkeypatch.setattr(core, "find_tool", lambda n: None)
    assert states()["scrcpy"] == "pc"
    net.clear()
    assert states() == {"scrcpy": "error", "adb": "error", "uad": "error", "helper": "app"}


def test_scrcpy_is_replaced_as_a_whole(pc, monkeypatch):
    data, seen = zipped(SCRCPY), []
    serve(monkeypatch, data)
    c.install(item("scrcpy", data, "5.1"), lambda a, b: seen.append((a, b)))
    t = tree(pc)
    assert t["scrcpy/scrcpy.exe"] == "scrcpy 5.1" and t["scrcpy/data/x.txt"] == "x" and t["scrcpy/NOTICE.txt"] == "licences"
    assert not {"scrcpy/adb.exe", "scrcpy/AdbWinApi.dll", "scrcpy/gone.dll"} & set(t)
    assert t["adb.exe"] == "Version 37.0.3" and not CALLS
    assert not any(".old" in n or c.STAGE in n for n in t) and seen[-1] == (len(data), len(data))


def test_adb_is_replaced_and_wifi_phones_return(pc, monkeypatch):
    data = zipped(TOOLS)
    serve(monkeypatch, data)
    c.install(item("adb", data, "38.0.0"))
    t = tree(pc)
    assert t["adb.exe"] == "Version 38.0.0" and t["AdbWinApi.dll"] == t["AdbWinUsbApi.dll"] == "new" and "fastboot.exe" not in t
    assert CALLS == [["kill-server"], ["start-server"], ["connect", "192.168.1.5:5555"]]
    assert sorted(os.listdir(pc)) == ["AdbWinApi.dll", "AdbWinUsbApi.dll", "adb.exe", "scrcpy", "settings.json"]


@pytest.mark.parametrize("files, new, spoil", [
    (TOOLS, "38.0.0", True),  # checksum
    (TOOLS, "39.0.0", False),  # the new exe says another version, or nothing
    ({"platform-tools/adb.exe": "Version 38.0.0"}, "38.0.0", False),
    ({**TOOLS, "platform-tools/../../../evil.exe": "x"}, "38.0.0", False)])
def test_a_bad_download_changes_nothing(pc, monkeypatch, files, new, spoil):
    before, data = tree(pc), zipped(files)
    serve(monkeypatch, data)
    it = item("adb", data, new)
    if spoil:
        it["sum"] = "0" * 40
    if any("evil" in f for f in files):  # the stray file is not ours: left out, nothing is written outside
        c.install(it)
        assert not list(pc.parent.rglob("evil.exe"))
        return
    with pytest.raises((ValueError, RuntimeError)):
        c.install(it)
    assert tree(pc) == before and not CALLS


def test_zip_cannot_write_outside(pc, monkeypatch):
    data = zipped({**SCRCPY, "scrcpy-win64-v5.1/../../evil.exe": "x"})
    serve(monkeypatch, data)
    before = tree(pc)
    with pytest.raises(ValueError):
        c.install(item("scrcpy", data, "5.1"))
    assert tree(pc) == before and not list(pc.parent.rglob("evil.exe"))


def test_locked_file_brings_the_old_ones_back(pc, monkeypatch):
    data, real = zipped(TOOLS), os.replace
    serve(monkeypatch, data)
    before = tree(pc)

    def replace(a, b):
        if str(b).endswith("AdbWinUsbApi.dll") and c.STAGE in str(a):
            raise PermissionError("locked")
        real(a, b)
    monkeypatch.setattr(c.os, "replace", replace)
    with pytest.raises(RuntimeError):
        c.install(item("adb", data, "38.0.0"))
    assert tree(pc) == before and not CALLS


def test_open_mirror_window_blocks_and_others_go_on(pc, monkeypatch):
    monkeypatch.setattr(c, "mirroring", lambda: True)
    monkeypatch.setattr(debloat, "download", lambda: None)
    out = c.install_all([dict(id="scrcpy", new="5.1"), dict(id="uad", new="2026-12-01")])
    assert out["scrcpy"] and out["uad"] == ""


def test_cleanup_after_a_killed_update(pc):
    os.rename(pc / "scrcpy", pc / "scrcpy.old")  # killed between the two renames
    (pc / "adb.exe.old").write_text("x")
    (pc / (c.STAGE + "1")).mkdir()
    c.cleanup()
    assert sorted(os.listdir(pc)) == ["AdbWinApi.dll", "AdbWinUsbApi.dll", "adb.exe", "scrcpy", "settings.json"]
    assert (pc / "adb.exe").read_text() == "Version 37.0.3"


def test_weekly(monkeypatch):
    monkeypatch.setattr(c.time, "time", lambda: 10_000_000)
    assert c.due(0) and c.due(20_000_000) and c.due(10_000_000 - c.MAX_AGE) and not c.due(9_999_999)


def test_busy_server_is_asked_again(monkeypatch):
    calls, codes = [], [503, 502]
    monkeypatch.setattr(c.time, "sleep", lambda s: None)

    def fn():
        calls.append(1)
        if codes:
            raise c.urllib.error.HTTPError("u", codes.pop(0), "busy", {}, None)
        return "ok"
    assert c.patient(fn) == "ok" and len(calls) == 3
    for bad, n in (([404], 1), ([503] * 9, 3)):  # a missing file is not asked for again; nor forever
        calls.clear()
        codes[:] = bad
        with pytest.raises(c.urllib.error.HTTPError):
            c.patient(fn)
        assert len(calls) == n
