import io
import json
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import adbcore as core  # noqa: E402


@pytest.fixture
def fake_run(monkeypatch):
    """Map joined args -> (ok, out); records calls."""
    calls, table = [], {}

    def run(args, adb=None, timeout=120):
        calls.append(args)
        return table.get(" ".join(args), (True, ""))
    monkeypatch.setattr(core, "run", run)
    return table, calls


def test_devices(fake_run):
    table, _ = fake_run
    table["devices -l"] = (True, "List of devices attached\n"
                           "abc123 device usb:1-1 product:x model:Pixel_7 device:panther\n"
                           "def456 unauthorized usb:1-2 transport_id:3\n")
    assert core.devices() == [("abc123", "device", "Pixel 7"), ("def456", "unauthorized", "")]


def test_devices_empty(fake_run):
    fake_run[0]["devices -l"] = (True, "* daemon started successfully\nList of devices attached\n\n")
    assert core.devices() == []


def pm_table(table):
    base = "-s S shell pm list packages"
    table[base] = (True, "package:com.user.app\npackage:com.android.settings\npackage:com.vendor.bloat")
    table[base + " -u"] = (True, "package:com.user.app\npackage:com.android.settings\n"
                                 "package:com.vendor.bloat\npackage:com.old.removed")
    table[base + " -s -u"] = (True, "package:com.android.settings\npackage:com.vendor.bloat\npackage:com.old.removed")
    table[base + " -d"] = (True, "package:com.vendor.bloat")


@pytest.mark.parametrize("kind,names", [
    ("user", ["com.user.app"]),
    ("system", ["com.android.settings", "com.vendor.bloat"]),
    ("disabled", ["com.vendor.bloat"]),
    ("removed", ["com.old.removed"]),
    ("all", ["com.android.settings", "com.old.removed", "com.user.app", "com.vendor.bloat"]),
])
def test_packages(fake_run, kind, names):
    pm_table(fake_run[0])
    assert [p["name"] for p in core.packages("S", kind)] == names


def test_packages_flags(fake_run):
    pm_table(fake_run[0])
    p = {x["name"]: x for x in core.packages("S", "all")}
    assert p["com.vendor.bloat"] == {"name": "com.vendor.bloat", "system": True, "disabled": True, "removed": False}
    assert p["com.old.removed"]["removed"] and p["com.old.removed"]["system"]
    assert not p["com.user.app"]["system"]


def test_uninstall_success_and_failure(fake_run):
    table, calls = fake_run
    cmd = "-s S shell pm uninstall -k --user 0 com.x"
    table[cmd] = (True, "Success")
    assert core.uninstall("S", "com.x") == (True, "Success")
    assert calls[-1] == cmd.split()
    table[cmd] = (True, "Failure [not installed for 0]")
    assert core.uninstall("S", "com.x")[0] is False
    table[cmd] = (False, "error: device offline")
    assert core.uninstall("S", "com.x")[0] is False


def test_other_actions_commands(fake_run):
    _, calls = fake_run
    core.restore("S", "p"); core.disable("S", "p"); core.enable("S", "p"); core.install_apk("S", "a.apk")
    assert calls == [["-s", "S", "shell", "cmd", "package", "install-existing", "p"],
                     ["-s", "S", "shell", "pm", "disable-user", "--user", "0", "p"],
                     ["-s", "S", "shell", "pm", "enable", "p"],
                     ["-s", "S", "install", "-r", "a.apk"]]
    fake_run[0]["-s S shell pm enable p"] = (True, "java.lang.SecurityException: denied")
    assert core.enable("S", "p")[0] is False


def test_backup_pull_commands(fake_run, tmp_path):
    table, calls = fake_run
    table["-s S shell pm path com.x"] = (True, "package:/data/app/x/base.apk\npackage:/data/app/x/split_config.ru.apk")
    ok, _, saved = core.backup("S", "com.x", str(tmp_path))
    assert ok and len(saved) == 2
    assert calls[1:] == [["-s", "S", "pull", "/data/app/x/base.apk", os.path.join(str(tmp_path), "com.x.apk")],
                         ["-s", "S", "pull", "/data/app/x/split_config.ru.apk",
                          os.path.join(str(tmp_path), "com.x-split_config.ru.apk")]]


def test_backup_missing(fake_run, tmp_path):
    assert core.backup("S", "nope", str(tmp_path))[0] is False


def test_is_critical():
    assert core.is_critical("com.android.systemui")
    assert core.is_critical("com.google.android.gms")
    assert core.is_critical("com.android.providers.media")
    assert not core.is_critical("com.facebook.katana")


def test_ver():
    assert core.ver("1.10.0") > core.ver("1.9.9")
    assert core.ver("v2.0") > core.ver("1.9.9")
    assert core.ver("1.0.0") == core.ver("1.0.0")


def test_find_adb(tmp_path, monkeypatch):
    monkeypatch.setattr(core.shutil, "which", lambda n: None)
    assert core.find_adb(str(tmp_path)) is None
    exe = tmp_path / ("adb.exe" if core.WIN else "adb")
    exe.write_text("")
    assert core.find_adb(str(tmp_path)) == str(exe)
    exe.unlink()
    monkeypatch.setattr(core.shutil, "which", lambda n: "/usr/bin/adb")
    assert core.find_adb(str(tmp_path)) == "/usr/bin/adb"


def test_run_never_raises(tmp_path):
    assert core.run(["version"], adb=str(tmp_path / "missing"))[0] is False


def fake_release(monkeypatch, tag):
    body = json.dumps({"tag_name": tag, "html_url": "https://x/rel",
                       "assets": [{"name": "adb-manager-windows.zip", "browser_download_url": "https://x/z.zip"},
                                  {"name": "adb-manager.exe", "browser_download_url": "https://x/adb-manager.exe"}]})
    monkeypatch.setattr(core.urllib.request, "urlopen", lambda *a, **k: io.BytesIO(body.encode()))


def test_check_update_newer(monkeypatch):
    fake_release(monkeypatch, "v1.2.0")
    assert core.check_update("1.0.0") == ("1.2.0", "https://x/adb-manager.exe")


def test_check_update_same(monkeypatch):
    fake_release(monkeypatch, "v1.0.0")
    assert core.check_update("1.0.0") == "latest"


def test_check_update_network_error(monkeypatch):
    def boom(*a, **k):
        raise OSError("no network")
    monkeypatch.setattr(core.urllib.request, "urlopen", boom)
    assert core.check_update() == "offline"


def test_check_update_github_403_and_bad_json(monkeypatch):
    def forbidden(*a, **k):
        raise core.urllib.error.HTTPError("u", 403, "rate limit", {}, None)
    monkeypatch.setattr(core.urllib.request, "urlopen", forbidden)
    assert core.check_update() == "error"
    monkeypatch.setattr(core.urllib.request, "urlopen", lambda *a, **k: io.BytesIO(b"<html>"))
    assert core.check_update() == "error"


def test_pm_failure_raises_not_all_removed(fake_run):
    pm_table(fake_run[0])
    fake_run[0]["-s S shell pm list packages"] = (False, "error: closed")
    with pytest.raises(RuntimeError):
        core.packages("S", "removed")


def test_packages_crlf(fake_run):
    pm_table(fake_run[0])
    fake_run[0]["-s S shell pm list packages"] = (True, "package:com.user.app\r\npackage:com.android.settings\r\n"
                                                        "package:com.vendor.bloat\r\n")
    assert [p["name"] for p in core.packages("S", "user")] == ["com.user.app"]
    assert core.packages("S", "removed")[0]["name"] == "com.old.removed"


def test_long_timeouts_and_pull_trusts_exit_code(monkeypatch, tmp_path):
    seen = []
    monkeypatch.setattr(core, "run", lambda args, adb=None, timeout=120: (
        seen.append((args[2], timeout)) or (True, "package:/data/app/com.x.ErrorKit/base.apk"
                                            if args[2] == "shell" else "/data/app/com.x.ErrorKit/base.apk: 1 file pulled"
            if args[2] == "pull" else "Success")))
    assert core.install_apk("S", "C:\\Папка с пробелом\\a.apk")[0]
    assert core.backup("S", "com.x", str(tmp_path))[0]
    assert ("install", 1800) in seen and ("pull", 1800) in seen


def test_devices_adb_failure_is_an_error_not_no_device(fake_run):
    fake_run[0]["devices -l"] = (False, "* daemon not running\nerror: could not install *smartsocket* listener")
    with pytest.raises(RuntimeError, match="^Ошибка adb: error: could not install"):
        core.devices()


def test_ver_edge_cases(monkeypatch):
    assert core.ver("1.0.10") > core.ver("1.0.9")
    fake_release(monkeypatch, "nightly")
    assert core.check_update("1.0.0") == "latest"


def test_download_update_not_frozen_opens_browser(monkeypatch):
    opened = []
    monkeypatch.setattr(core.webbrowser, "open", opened.append)
    assert core.download_update("https://x/adb-manager.exe") is False and opened


def test_download_update_bat_in_parenthesized_dir(monkeypatch, tmp_path):
    d = tmp_path / "Program Files (x86)" / "АДБ"
    d.mkdir(parents=True)
    exe = str(d / "adb-manager.exe")
    monkeypatch.setattr(core.sys, "frozen", True, raising=False)
    monkeypatch.setattr(core.sys, "executable", exe)
    monkeypatch.setattr(core, "WIN", True)
    monkeypatch.setattr(core.urllib.request, "urlopen", lambda *a, **k: io.BytesIO(b"MZ"))
    popen = []
    monkeypatch.setattr(core.subprocess, "Popen", lambda args, **kw: popen.append((args, kw)))
    assert core.download_update("https://x/adb-manager.exe") is True
    args, kw = popen[0]
    assert args == ["cmd", "/c", "adb-manager-update.bat"] and kw["cwd"] == str(d)
    bat = (d / "adb-manager-update.bat").read_text(encoding="utf-8")
    assert f'move /y "{exe[:-4]}.new.exe" "{exe}"' in bat and f'start "" "{exe}"' in bat and 'del "%~f0"' in bat
    assert (d / "adb-manager.new.exe").read_bytes() == b"MZ"


def test_short():
    assert core.short("Performing Streamed Install\nadb: failed to install a.apk: Failure [INSTALL_FAILED_OLDER_SDK]\n") \
        == "adb: failed to install a.apk: Failure [INSTALL_FAILED_OLDER_SDK]"
    assert core.short("x: 1 file pulled\r\n\r\n") == "x: 1 file pulled"
    assert core.short("") == "" and len(core.short("a" * 500)) == 201


def test_install_multiple_for_split(fake_run):
    _, calls = fake_run
    core.install_apk("S", "C:\\Мои файлы\\base.apk", "C:\\Мои файлы\\split_config.arm64_v8a.apk")
    assert calls[-1] == ["-s", "S", "install-multiple", "-r", "C:\\Мои файлы\\base.apk",
                         "C:\\Мои файлы\\split_config.arm64_v8a.apk"]


def test_data_dir_falls_back_when_exe_dir_readonly(monkeypatch, tmp_path):
    ro = tmp_path / "ro"
    ro.mkdir()
    monkeypatch.setattr(core, "base_dir", lambda: str(ro))
    monkeypatch.setenv("APPDATA", str(tmp_path / "appdata"))
    real_open = open
    monkeypatch.setattr("builtins.open", lambda f, *a, **k: (_ for _ in ()).throw(PermissionError(f))
                        if str(f).startswith(str(ro)) else real_open(f, *a, **k))
    assert core.data_dir() == str(tmp_path / "appdata" / "adb-manager")
    monkeypatch.setattr(core, "on_log", None)
    core.log("hello")
    assert "hello" in (tmp_path / "appdata" / "adb-manager" / "adb-manager.log").read_text(encoding="utf-8")


def test_short_keeps_error_code_after_long_path():
    path = "C:\\Users\\Пользователь\\Downloads\\" + "очень длинное имя " * 12 + ".apk"
    out = f"Performing Streamed Install\nadb: failed to install {path}: Failure [INSTALL_FAILED_UPDATE_INCOMPATIBLE]"
    assert core.short(out).startswith("…Failure [INSTALL_FAILED_UPDATE_INCOMPATIBLE]")
    pull = f"adb: error: cannot create '{path}': Permission denied"
    assert core.short(pull).startswith("…error: cannot create")
    assert core.short("Failure [X] " + "y" * 300).startswith("Failure [X]")


def test_app_name():
    assert core.app_name("org.telegram.messenger") == "Telegram"
    assert core.app_name("com.example.foo_bar.android") == "Foo bar"
    assert core.app_name("com.android") == "com.android"


@pytest.mark.parametrize("addr,arg,out,ok", [
    ("192.168.1.5", "192.168.1.5:5555", "connected to 192.168.1.5:5555", True),
    (" 10.0.0.2:5037 ", "10.0.0.2:5037", "already connected to 10.0.0.2:5037", True),
    ("192.168.1.5", "192.168.1.5:5555", "failed to connect to '192.168.1.5:5555': Connection refused", False),
    ("192.168.1.5", "192.168.1.5:5555", "cannot connect to 192.168.1.5:5555: timed out", False),
    ("192.168.1.5", "192.168.1.5:5555", "failed to authenticate to 192.168.1.5:5555", False),
])
def test_connect(fake_run, addr, arg, out, ok):
    table, calls = fake_run
    table[f"connect {arg}"] = (True, out)  # adb exits 0 even on failure
    assert core.connect(addr)[0] is ok and calls == [["connect", arg]]


@pytest.mark.parametrize("addr", ["", "a b", "1.2.3.4;rm", "1.2.3.4:port"])
def test_connect_rejects_bad_address(fake_run, addr):
    assert core.connect(addr)[0] is False and not fake_run[1]


def test_disconnect(fake_run):
    table, calls = fake_run
    table["disconnect 1.2.3.4:5555"] = (True, "disconnected 1.2.3.4:5555")
    assert core.disconnect("1.2.3.4")[0] and not core.disconnect("")[0]
    assert calls == [["disconnect", "1.2.3.4:5555"], ["disconnect"]]


def test_device_info(fake_run):
    table, _ = fake_run
    table["-s S shell getprop"] = (True, "[ro.product.model]: [Pixel 7]\r\n[ro.product.cpu.abi]: [arm64-v8a]\r\n"
                                         "[ro.build.version.release]: [14]\n[ro.build.display.id]: []\n")
    info = dict(core.device_info("S"))
    assert info["Модель"] == "Pixel 7" and info["ABI"] == "arm64-v8a" and info["Android"] == "14"
    assert info["Серийный номер"] == "S" and info["ROM"] == "—"
    table["-s S shell getprop"] = (False, "error: device offline")
    with pytest.raises(RuntimeError):
        core.device_info("S")


def test_screenshot_pulls_and_cleans(fake_run, tmp_path):
    _, calls = fake_run
    dest = str(tmp_path / "экран 1.png")
    assert core.screenshot("S", dest)[0]
    assert calls == [["-s", "S", "shell", "screencap", "-p", "/sdcard/adbm_screen.png"],
                     ["-s", "S", "pull", "/sdcard/adbm_screen.png", dest],
                     ["-s", "S", "shell", "rm", "-f", "/sdcard/adbm_screen.png"]]


def test_reboot_key_wm_size(fake_run):
    table, calls = fake_run
    core.reboot("S")
    core.reboot("S", "recovery")
    core.key("S", 26)
    assert calls == [["-s", "S", "reboot"], ["-s", "S", "reboot", "recovery"],
                     ["-s", "S", "shell", "input", "keyevent", "26"]]
    table["-s S shell wm size"] = (True, "Physical size: 1080x2400\nOverride size: 720x1600")
    assert core.wm_size("S") == ("1080x2400", "720x1600")
    assert core.wm_size("S", "1080x1920")[0] and core.wm_size("S", "reset")[0]
    n = len(calls)
    assert not core.wm_size("S", "1080x1920; reboot")[0] and len(calls) == n  # never reaches adb


def test_record_stop(fake_run, tmp_path, monkeypatch):
    _, calls = fake_run
    monkeypatch.setattr(core.time, "sleep", lambda s: None)
    proc = type("P", (), {"wait": lambda self, timeout: 0})()
    assert core.record_stop("S", proc, str(tmp_path / "v.mp4"))[0]
    assert calls[0] == ["-s", "S", "shell", "pkill", "-INT", "screenrecord"]
    assert calls[1][:3] == ["-s", "S", "pull"] and calls[2][-1] == core.REC


def test_find_tool_and_missing_scrcpy(tmp_path, monkeypatch):
    monkeypatch.setattr(core.shutil, "which", lambda n: None)
    (tmp_path / ("fastboot.exe" if core.WIN else "fastboot")).write_text("")
    assert core.find_tool("fastboot", str(tmp_path)).endswith(("fastboot", "fastboot.exe"))
    monkeypatch.setattr(core, "base_dir", lambda: str(tmp_path))
    assert core.scrcpy("S") == "scrcpy не найден"


def test_record_stop_without_dest_skips_pull(fake_run, monkeypatch):
    _, calls = fake_run
    monkeypatch.setattr(core.time, "sleep", lambda s: None)
    proc = type("P", (), {"wait": lambda self, timeout: 0})()
    assert core.record_stop("S", proc, None)[0]
    assert not any("pull" in c for c in calls) and calls[-1] == ["-s", "S", "shell", "rm", "-f", core.REC]


def test_scrcpy_start_error(monkeypatch):
    monkeypatch.setattr(core, "find_tool", lambda n, base=None: "/x/scrcpy")
    def boom(*a, **k):
        raise OSError("bad exe")
    monkeypatch.setattr(core.subprocess, "Popen", boom)
    assert "bad exe" in core.scrcpy("S")


def test_console_shell_and_fastboot(fake_run, monkeypatch):
    table, calls = fake_run
    table["-s S shell df -h"] = (True, "Filesystem ...")
    assert core.shell("S", "df -h") == (True, "Filesystem ...")
    monkeypatch.setattr(core, "find_tool", lambda n, base=None: None)
    assert core.fastboot("devices") == (False, "fastboot не найден")
    seen = {}
    monkeypatch.setattr(core, "find_tool", lambda n, base=None: "/x/fastboot")
    monkeypatch.setattr(core, "run", lambda args, adb=None, timeout=120: seen.update(args=args, adb=adb) or (True, ""))
    core.fastboot('getvar "all"')
    assert seen["adb"] == "/x/fastboot" and seen["args"][0] == "getvar"
    assert core.fastboot('oem "unclosed')[0] is False or core.WIN  # bad quoting is an error, not a crash


def test_logcat_popen_args(monkeypatch):
    seen = []
    monkeypatch.setattr(core, "ADB", "/x/adb")
    monkeypatch.setattr(core.subprocess, "Popen", lambda args, **k: seen.append(args) or "p")
    assert core.logcat("S", "*:E") == "p" and seen == [["/x/adb", "-s", "S", "logcat", "*:E"]]


def test_console_windows_quotes_stripped(monkeypatch):
    # Windows split keeps backslashes; quotes must not reach fastboot/adb as part of the argument
    monkeypatch.setattr(core, "WIN", True)
    seen = {}
    monkeypatch.setattr(core, "find_tool", lambda n, base=None: "fb")
    monkeypatch.setattr(core, "run", lambda args, adb=None, timeout=120: seen.update(args=args) or (True, ""))
    core.fastboot(r'flash boot "C:\my dir\boot.img"')
    assert seen["args"] == ["flash", "boot", r"C:\my dir\boot.img"]
    popen = []
    monkeypatch.setattr(core, "ADB", "adb")
    monkeypatch.setattr(core.subprocess, "Popen", lambda args, **k: popen.append(args))
    core.logcat("S", '-s "My Tag" *:E')
    assert popen == [["adb", "-s", "S", "logcat", "-s", "My Tag", "*:E"]]


def test_battery_storage(monkeypatch):
    out = {"dumpsys battery": (True, "Current Battery Service state:\n  AC powered: false\n  level: 82\n  scale: 100"),
           "df -k /data": (True, "Filesystem 1K-blocks Used Available Use% Mounted on\n/dev/block/dm-9 1000 250 750 25% /data")}
    monkeypatch.setattr(core, "run", lambda args, adb=None, timeout=120: out.get(" ".join(args[3:]), (False, "error")))
    assert core.battery("S") == 82 and core.storage("S") == (250 * 1024, 1000 * 1024)
    out["df -k /data"] = (True, "Filesystem Size Used Free Blksize\n/data 25.0G 12.1G 12.9G 4096")  # old Android
    out["dumpsys battery"] = (False, "error: device offline")
    assert core.storage("S") is None and core.battery("S") is None


def test_ls_parses_toybox_and_quotes_path(monkeypatch):
    calls = []
    listing = ("total 24\ndrwxrwx--x 4 root sdcard_rw 3488 2026-10-12 14:32 .\n"
               "drwxrwx--x 4 root sdcard_rw 3488 2026-10-12 14:32 ..\n"
               "-rw-rw---- 1 root sdcard_rw 25400000 2026-10-10 22:17 app release.apk\r\n"
               "drwxrwx--x 2 root sdcard_rw 3488 2026-10-12 14:32 Telegram\n"
               "lrw-r--r-- 1 root root 21 2026-01-01 00:00 sdcard -> /storage/self/primary\n")
    monkeypatch.setattr(core, "run", lambda args, adb=None, timeout=120: calls.append(args) or (True, listing))
    items = core.ls("S", "/sdcard/Мои файлы")
    assert calls[-1] == ["-s", "S", "shell", "ls -la '/sdcard/Мои файлы/'"]
    assert [i["name"] for i in items] == ["sdcard", "Telegram", "app release.apk"]
    assert items[2] == dict(name="app release.apk", dir=False, size=25400000, date="2026-10-10 22:17")
    monkeypatch.setattr(core, "run", lambda args, adb=None, timeout=120: (False, "ls: /x/: No such file or directory"))
    with pytest.raises(RuntimeError, match="No such file"):
        core.ls("S", "/x")
    monkeypatch.setattr(core, "run", lambda args, adb=None, timeout=120: calls.append(args) or (True, ""))
    core.push("S", "C:\\a b.txt", "/sdcard/Download")
    core.pull("S", "/sdcard/x y.txt", "C:\\out")
    assert calls[-2:] == [["-s", "S", "push", "C:\\a b.txt", "/sdcard/Download/"], ["-s", "S", "pull", "/sdcard/x y.txt", "C:\\out"]]


def test_versions_and_apk_size(monkeypatch):
    calls = []
    out = {"dumpsys package packages | grep -E 'Package \\[|versionName='":
           (True, "  Package [com.a] (1):\n    versionName=1.2.3\n  Package [com.b] (2):\n  Package [com.c] (3):\n"
                  "    versionName=9\n  Package [com.a] (4):\n    versionName=0.9\n"),
           "pm path com.a": (True, "package:/data/app/a b/base.apk\npackage:/data/app/a b/split_x.apk"),
           "stat -c %s '/data/app/a b/base.apk' '/data/app/a b/split_x.apk'": (True, "1000\n234\n")}
    monkeypatch.setattr(core, "run", lambda args, adb=None, timeout=120: calls.append(args) or out.get(" ".join(args[3:]), (False, "err")))
    assert core.versions("S") == {"com.a": "1.2.3", "com.c": "9"}  # hidden system copy of com.a ignored
    assert core.apk_size("S", "com.a") == 1234 and core.apk_size("S", "com.none") is None
    out["dumpsys package packages | grep -E 'Package \\[|versionName='"] = (False, "error: closed")
    assert core.versions("S") == {}
