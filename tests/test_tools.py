"""Logic of the extra tools (tools.py and the new parts of adbcore), with a fake adb."""
import os
import re
import sys
import zipfile

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import adbcore as core  # noqa: E402
import tools  # noqa: E402


@pytest.fixture
def fake(monkeypatch, tmp_path):
    """core.run answers from rules: (substring of the command, reply); calls are recorded."""
    calls, rules = [], []

    def run(args, adb=None, timeout=120, stdin=None):
        line = " ".join(args)
        calls.append(line)
        for part, reply in rules:
            if part in line:
                return reply(args) if callable(reply) else reply
        return True, ""
    monkeypatch.setattr(core, "run", run)
    monkeypatch.setattr(core, "base_dir", lambda: str(tmp_path))
    return calls, rules


def index_in(folder, apps='{"a.b": "AB"}'):
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, "index.json"), "w") as f:
        f.write('{"version": 1, "helper": 3, "apps": %s}' % apps)


def test_icons_without_install_and_fallback(fake, tmp_path, monkeypatch):
    calls, rules = fake
    (tmp_path / "helper").mkdir()
    (tmp_path / "helper" / "adb-helper.apk").write_bytes(b"PK")
    rules += [("app_process", (True, "ADBM_OK")), (" pull ", lambda a: (index_in(a[-1]), (True, ""))[1])]
    ok, _, res = core.app_icons("S", str(tmp_path / "icons" / "S"))
    assert ok and res == ({"a.b": "AB"}, {}) and not any(" install " in c for c in calls)
    assert any("rm -rf " + core.DIRECT_OUT in c and core.DIRECT_APK in c for c in calls[-1:])  # cleaned up on the phone

    rules[0] = ("app_process", (True, "ADBM_FAIL java.lang.SecurityException"))
    monkeypatch.setattr(core, "helper_dump", lambda s, d: ({"x.y": "XY"}, {}))
    ok, _, res = core.app_icons("S", str(tmp_path / "icons" / "S"))
    assert ok and res == ({"x.y": "XY"}, {}) and any("pm list packages " + core.HELPER in c for c in calls)


@pytest.mark.parametrize("dump,health,expect", [
    ("  mSavedBatteryUsage: 31234\n", "", "312"),
    ("  mSavedBatteryUsage: [4500]\n", "", "45"),
    ("", "  cycle count: 87\n", "87"),
    ("  mSavedBatteryUsage: 0\n", "", "?"),
    ("", "", "?"),
    ("  battery_cycle: 12\n", "  cycle count: 87\n", "12"),  # the plain field wins
])
def test_battery_cycle_sources(fake, dump, health, expect):
    fake[1].append(("dumpsys battery", (True, f"  level: 50\n{dump}===\n===\n{health}")))
    assert dict(core.battery_details("S"))["bat.cycles"] == expect


def test_storage_and_media(fake, tmp_path):
    calls, rules = fake
    rules += [("diskstats", (True, 'Package Names: ["a.b","c.d","../x"]\nApp Sizes: [1,10,5]\nApp Data Sizes: [2,0,0]\nCache Sizes: [3,0,0]\n')),
              ("du -s -k", (True, "5\t/sdcard/A/\n900\t/sdcard/DCIM/\n")),
              ("-exec stat", (True, "3|/sdcard/DCIM/x.jpg\n4|/sdcard/DCIM/.thumbnails/t\n5|/sdcard/Pictures/../../etc\n2|/sdcard/DCIM/a:b.jpg\n"))]
    assert tools.app_sizes("S") == [("c.d", 10), ("a.b", 6)]
    assert tools.folder_sizes("S")[0] == ("/sdcard/DCIM", 900 * 1024)
    files = tools.media_list("S")
    assert [p for p, _ in files] == ["/sdcard/DCIM/x.jpg", "/sdcard/DCIM/a:b.jpg"]  # hidden folders and ".." are skipped
    assert tools.media_dest("D", "/sdcard/Pictures/../../etc") is None
    assert tools.media_dest("D", "/sdcard/DCIM/a:b.jpg") == os.path.join("D", "DCIM", "a_b.jpg")
    (tmp_path / "DCIM").mkdir()
    (tmp_path / "DCIM" / "x.jpg").write_bytes(b"123")  # same name and size: already copied
    assert [p for p, _, _ in tools.media_new(files, str(tmp_path))] == ["/sdcard/DCIM/a:b.jpg"]


def test_apk_sizes_when_no_statistics(fake):
    fake[1].append(("pm list packages -3 -f", (True, "a.b|100\nbad name|1\nc.d|300\n")))
    assert tools.app_sizes("S") == [("c.d", 300), ("a.b", 100)]


def test_dns_text_and_speed(fake):
    calls, rules = fake
    assert tools.dns_set("S", "x; reboot")[0] is False and not calls
    assert tools.dns_set("S", "dns.adguard-dns.com")[0] and "private_dns_specifier dns.adguard-dns.com" in calls[-1]
    assert tools.send_text("S", "привет")[0] is False
    assert tools.send_text("S", "a b'; reboot")[0] and calls[-1].endswith("""input text 'a%sb'"'"';%sreboot'""")
    assert tools.set_density("S", 100, 400)[0] is False and tools.set_density("S", 999, 400)[0] is False
    assert tools.set_density("S", 360, 400)[0] and calls[-1].endswith("wm density 360")
    assert tools.set_density("S", 0, 0)[0] and calls[-1].endswith("wm density reset")
    assert tools.set_animation("S", "5; reboot")[0] is False


def test_permissions_only_own_apps_and_primary_user(fake):
    fake[1].extend([("pm list packages -3", (True, "package:a.b\n")), ("dumpsys package packages", (True,
        "  Package [a.b] (1):\n    User 0: x\n      android.permission.CAMERA: granted=true, flags=[]\n"
        "      android.permission.INTERNET: granted=true\n    User 10: x\n      android.permission.CAMERA: granted=false\n"
        "  Package [sys.app] (2):\n      android.permission.CAMERA: granted=true\n"))])
    assert tools.permissions("S") == {"a.b": {"android.permission.CAMERA": True}}
    assert tools.set_permission("S", "a.b", "android.permission.INTERNET", False)[0] is False


def test_permissions_of_system_apps_too(fake):
    fake[1].extend([("pm list packages", (True, "package:a.b\npackage:sys.app\n")), ("dumpsys package packages", (True,
        "  Package [sys.app] (2):\n    User 0: x\n      android.permission.CAMERA: granted=true, flags=[ SYSTEM_FIXED|GRANTED_BY_DEFAULT]\n"
        "      android.permission.RECORD_AUDIO: granted=true, flags=[ GRANTED_BY_DEFAULT]\n"))])
    assert tools.permissions("S", every=True) == {"sys.app": {"android.permission.RECORD_AUDIO": True}}  # a fixed one cannot be taken


def test_a_cut_list_of_permissions_is_read_again(fake):
    full = "  Package [a.b] (1):\n    User 0: x\n      android.permission.CAMERA: granted=true\n"
    answers = ["", full]
    fake[1].extend([("pm list packages", (True, "package:a.b\n")), ("dumpsys package packages", lambda a: (True, answers.pop(0)))])
    assert tools.permissions("S") == {"a.b": {"android.permission.CAMERA": True}} and not answers


def test_taken_permission_comes_back_from_the_history(fake):
    calls, rules = fake
    fine, back = "android.permission.ACCESS_FINE_LOCATION", "android.permission.ACCESS_BACKGROUND_LOCATION"
    rules.append((back, (False, "SecurityException: no")))
    assert tools.set_permissions("S", "a.b", [back, fine], False) == (False, "SecurityException: no", [fine])
    rules.clear()
    tools.history_add("S", "revoke", "a.b", perms=[back, fine])
    e = tools.history()[0]
    assert tools.can_undo(e) and tools.undo("S", e) == (True, "")
    assert calls[-2:] == [f"-s S shell pm grant a.b {fine}", f"-s S shell pm grant a.b {back}"]  # the background one only after the other
    assert not tools.can_undo({"action": "revoke", "perms": ["x; reboot"]}) and not tools.can_undo({"action": "revoke"})


def test_info_of_apps(fake, tmp_path):
    calls, rules = fake
    (tmp_path / "index.json").write_text('{"version": 1, "apps": {}, "info": {"a.b": [5, 7, 2, 1700000000000, 1700000001000, 0, "com.android.vending"],'
                                         ' "c.d": [-1, 0, 0, 1000, 1000, -1, ""], "../x": [1, 1, 1, 1, 1, 1, ""], "e.f": [1, 2], "g.h": ["1", 1, 1, 1, 1, 1, ""]}}')
    info = core.read_info(str(tmp_path))
    assert set(info) == {"a.b", "c.d"} and info["a.b"] == dict(app=5, data=7, cache=2, first=1700000000, updated=1700000001, used=0, source="com.android.vending")
    assert info["c.d"]["data"] is None and info["c.d"]["used"] is None
    (tmp_path / "index.json").write_text('{"version": 1, "apps": {}}')
    assert core.read_info(str(tmp_path)) == {} == core.read_info(str(tmp_path / "none"))


def test_apps_state(fake):
    reply = [""]
    fake[1].append(("pm list packages", lambda a: (True, reply[0])))
    assert core.apps_state("S") is None
    reply[0] = 'package:b.c versionCode:1\r\npackage:a.b versionCode:2\r\n=\r\npackage:x.y\r\n=\r\n{"marks": ["a.b", "; reboot"]}'
    one = core.apps_state("S")
    assert one[1] == {"a.b"}
    reply[0] = "package:a.b versionCode:2\npackage:b.c versionCode:1\n=\npackage:x.y\n=\n"
    assert core.apps_state("S") == (one[0], set())  # the order says nothing
    reply[0] = "package:a.b versionCode:3\npackage:b.c versionCode:1\n=\n=\n"
    assert core.apps_state("S")[0] != one[0]


def test_usage_access(fake):
    calls, rules = fake
    assert tools.usage_access("S") is None  # no helper on the phone
    reply = [""]
    rules.append((f"dumpsys package {core.HELPER}", (True, f"versionCode={core.HELPER_VER} minSdk=21")))
    rules.append(("appops get", lambda a: (True, reply[0])))
    for reply[0], want in (("No operations.", False), ("GET_USAGE_STATS: default; rejectTime=+2s", False), ("GET_USAGE_STATS: allow; time=+1s ago", True)):
        assert tools.usage_access("S") is want
    assert tools.usage_grant("S")[0] and calls[-1] == f"-s S shell cmd appops set {core.HELPER} GET_USAGE_STATS allow"


def test_helper_knows_the_same_important_apps():
    """Info.java repeats the lists of adbcore.py and tools.py: a change here must be made there too."""
    with open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "android-helper", "Info.java"), encoding="utf-8") as f:
        java = f.read()
    names = java[java.index("CRITICAL = "):java.index("WORDS = ")]
    assert set(re.findall(r'"([\w.]+)"', names)) == core.CRITICAL
    words = java[java.index("WORDS = "):java.index("PART = ")]
    assert set("".join(re.findall(r'"([^"]*)"', words)).split("|")) == set(core.PROTECT_WORDS)
    for g in ("camera", "mic", "location", "sms"):
        assert all(f'"android.permission.{p}"' in java for p in tools.PERMS[g])


def test_history_and_undo(fake, tmp_path):
    calls, _ = fake
    tools.history_add("S", "disable", "a.b")
    tools.history_add("S", "full", "c.d", [str(tmp_path / "gone.apk")])
    (tmp_path / "e.apk").write_bytes(b"PK")
    tools.history_add("S", "full", "e.f", [str(tmp_path / "e.apk")])
    h = tools.history()
    assert [e["pkg"] for e in h] == ["a.b", "c.d", "e.f"]
    assert [tools.can_undo(e) for e in h] == [True, False, True]
    tools.undo("S", h[0])
    tools.undo("S", h[2])
    assert calls[-2].endswith("pm enable a.b") and calls[-1].endswith("install -r " + str(tmp_path / "e.apk"))
    with open(tools.history_path(), "w") as f:
        f.write('[{"action": "disable", "serial": "S", "pkg": "a; reboot"}, 5]')
    assert tools.history() == []


def test_bundle_install(fake, tmp_path):
    calls, _ = fake
    path = tmp_path / "x.xapk"
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("base.apk", "PK")
        z.writestr("../../config.arm64.apk", "PK")
        z.writestr("Android/obb/a.b/main.1.a.b.obb", "O")
        z.writestr("manifest.json", "{}")
    assert tools.install_file("S", str(path))[0]
    inst = next(c for c in calls if "install-multiple" in c)
    assert ".." not in inst and "config.arm64.apk" in inst
    assert any(c.endswith("/sdcard/Android/obb/a.b/main.1.a.b.obb") for c in calls)
    (tmp_path / "bad.apks").write_bytes(b"not a zip")
    assert tools.install_file("S", str(tmp_path / "bad.apks"))[0] is False
    assert tools.folder_apps(str(tmp_path)) == sorted([str(tmp_path / "bad.apks"), str(path)])


def test_check_phone_and_monitor(fake):
    fake[1].extend([("shell getprop", (True, "[ro.boot.flash.locked]: [0]\n[ro.boot.warranty_bit]: [1]\n"
                                             "[ro.build.version.security_patch]: [2020-01-05]\n")),
                    ("which su", (True, "")), ("dumpsys account", (True, "Account {name=a@b.c, type=com.google}\n")),
                    ("dumpsys battery", (True, "  level: 80\n===\nbatt_asoc=70\n===\n"))])
    rows = {k: (v, m) for k, v, m in tools.check_phone("S")}
    assert rows["chk.bootloader"][1] == "warn" and rows["chk.knox"][1] == "warn" and rows["chk.google"][1] == "warn"
    assert rows["bat.asoh"] == ("70 %", "warn") and rows["chk.patch"][1] == "warn" and rows["chk.root"][1] == "ok"
    assert tools.cpu_percent((100, 50), (200, 100)) == 50 and tools.cpu_percent(None, (1, 1)) is None


def test_qr_pairing(fake):
    calls, rules = fake
    name, password, text = tools.qr_new()
    assert text == f"WIFI:T:ADB;S:{name};P:{password};;"
    rules += [("mdns services", (True, f"List of discovered mdns services\n{name}\t_adb-tls-pairing._tcp\t10.0.0.2:4000\n"
                                       "adb-X\t_adb-tls-connect._tcp\t10.0.0.2:5000\n")),
              ("pair 10.0.0.2:4000", (True, "Successfully paired to 10.0.0.2:4000")), ("connect", (True, "connected to 10.0.0.2:5000"))]
    assert tools.qr_pair(name, password, pause=0) == (True, "10.0.0.2:5000")
    assert tools.qr_pair("other", "p", seconds=0.01, pause=0)[0] is False


def test_diagnostics_masks_serial_and_ip(fake):
    fake[1].extend([("devices -l", (True, "List of devices attached\nR58SECRET device\n192.168.1.7:5555 device\n")),
                    ("shell getprop", (True, "[ro.serialno]: [HWSERIAL1]\n[ro.product.model]: [SM-A525F]\n")),
                    ("dumpsys battery", (True, "serial HWSERIAL1 at 10.1.2.3"))])
    text = tools.diagnostics("R58SECRET")
    assert "SM-A525F" in text and not any(x in text for x in ("R58SECRET", "HWSERIAL1", "192.168.1.7", "10.1.2.3"))


def test_packages_lists_run_together(fake):
    fake[1].append(("pm list packages -d", (False, "error: device offline")))
    with pytest.raises(RuntimeError):
        core.packages("S")


def test_known_wifi_phone_comes_back(monkeypatch):
    net, tried = [("adb-R58-ab", "_adb-tls-connect._tcp", "192.168.1.5:41000"), ("adb-R58", "_adb._tcp", "192.168.1.5:5555"),
                  ("adb-NEW-x", "_adb-tls-connect._tcp", "192.168.1.9:4000"), ("adb-Q", "_adb-tls-pairing._tcp", "192.168.1.5:1")], []
    monkeypatch.setattr(tools, "mdns_services", lambda: net)
    answer = [True]
    monkeypatch.setattr(core, "connect", lambda a: (tried.append(a), (answer[0], ""))[1])
    assert tools.moved("192.168.1.5:37000") == "192.168.1.5:41000" and tools.moved("192.168.1.7") is None
    for serial in ("192.168.1.5:41000", "R58", "adb-R58-ab._adb-tls-connect._tcp"):  # Wi-Fi, cable, connected by adb itself
        assert tools.wifi_look(["adb-R58-ab", "adb-R58"], [serial], {}) == (["adb-R58-ab", "adb-R58"], []) and not tried
    seen, names = {}, ["adb-R58-ab", "adb-R58"]
    assert tools.wifi_look(names, [], seen) == ([], []) and not tried  # first look: adb may do it by itself
    assert tools.wifi_look(names, [], seen) == ([], ["192.168.1.5:41000"]) and tried == ["192.168.1.5:41000"]  # once per phone, never a stranger
    answer[0], seen = False, {}
    tried.clear()
    for _ in range(9):
        tools.wifi_look(names[:1], [], seen)
    assert len(tried) == 3  # it does not want: left alone
    net[0] = ("adb-R58-ab", "_adb-tls-connect._tcp", "192.168.1.5:42000")
    for _ in range(2):
        tools.wifi_look(names[:1], [], seen)
    assert tried[-1] == "192.168.1.5:42000"
