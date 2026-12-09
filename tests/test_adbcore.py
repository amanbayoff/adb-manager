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


def test_reboot_key(fake_run):
    table, calls = fake_run
    core.reboot("S")
    core.reboot("S", "recovery")
    core.key("S", 26)
    assert calls == [["-s", "S", "reboot"], ["-s", "S", "reboot", "recovery"],
                     ["-s", "S", "shell", "input", "keyevent", "26"]]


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


def test_conn_type():
    assert core.conn_type("R58M123") == "USB" and core.conn_type("emulator-5554") == "USB"
    assert core.conn_type("192.168.1.5:5555") == "Wi‑Fi"
    assert core.conn_type("adb-R58M123-AbCd._adb-tls-connect._tcp") == "Wi‑Fi"


def test_no_screen_size_and_no_pm_clear_in_code():
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    for name in ("adbcore.py", "app.py"):
        src = open(os.path.join(root, name), encoding="utf-8").read()
        assert "pm clear" not in src and '"pm", "clear"' not in src, name  # wipes app data, never use
        assert "wm size" not in src and '"wm", "size"' not in src, name


def test_open_reset_tries_screens_then_settings(fake_run):
    table, calls = fake_run
    bad = "Error type 3\nError: Activity class {x} does not exist."
    for c in core.RESET_SCREENS:
        table["-s S shell am start -n '" + c + "'"] = (True, bad)
    assert core.open_reset("S") == (True, "settings")
    assert calls[-1] == ["-s", "S", "shell", "am", "start", "-a", "android.settings.SETTINGS"]
    assert all("$" in c[-1] and c[-1].count("'") == 2 for c in calls[:-1])  # $ quoted for the phone's shell
    table["-s S shell am start -n '" + core.RESET_SCREENS[1] + "'"] = (True, "Starting: Intent { cmp=x }")
    calls.clear()
    assert core.open_reset("S") == (True, "reset") and len(calls) == 2
    table["-s S shell am start -n '" + core.RESET_SCREENS[0] + "'"] = (False, "adb: device 'S' not found")
    assert core.open_reset("S")[0] is False


HOME = "-s S shell cmd package resolve-activity --brief -a android.intent.action.MAIN -c android.intent.category.HOME"
IME = "-s S shell settings get secure default_input_method"


@pytest.mark.parametrize("pkg", ["com.android.systemui", "com.android.phone", "com.google.android.dialer",
                                 "com.android.stk", "com.android.stk2", "com.android.providers.contacts",
                                 "com.google.android.packageinstaller", "com.android.permissioncontroller", "android",
                                 "com.android.bluetooth", "com.android.nfc", "com.google.android.gms",
                                 "com.google.android.webview", "io.github.amanbayoff.adbhelper", "com.miui.home.launcher",
                                 "com.sec.android.app.launcher", "com.samsung.android.honeyboard.keyboard",
                                 "com.android.settings", "com.samsung.android.app.settings",
                                 "com.android.server.telecom", "com.vendor.inputmethod.x"])
def test_protected(pkg):
    assert core.protected(pkg)


def test_protected_uses_this_phones_launcher_and_keyboard(fake_run):
    table, _ = fake_run
    table[HOME] = (True, "priority=0 preferredOrder=0 match=0x108000\ncom.miui.home/.launcher.Launcher")
    table[IME] = (True, "com.touchtype.swiftkey/com.touchtype.KeyboardService")
    extra = core.home_and_ime("S")
    assert extra == {"com.miui.home", "com.touchtype.swiftkey"}
    assert core.protected("com.miui.home", extra) and not core.protected("com.miui.home")
    assert not core.protected("com.miui.analytics", extra) and not core.protected("com.google.android.youtube", extra)


def test_debloat_lists_never_hold_protected_and_levels_add_up(fake_run):
    table, _ = fake_run
    for lst in core.DEBLOAT:
        assert not [p for p in lst if core.protected(p)]
    flat = [p for lst in core.DEBLOAT for p in lst]
    assert len(flat) == len(set(flat))
    table["-s S shell pm list packages -e"] = (True, "package:com.miui.analytics\npackage:com.miui.weather2\n"
                                                    "package:com.google.android.youtube\npackage:com.whatsapp")
    table[HOME] = (True, "com.miui.analytics/.Fake")  # even a listed app is dropped when it is the launcher
    assert core.debloat("S", 1) == []
    assert core.debloat("S", 4) == [("com.miui.weather2", 2), ("com.google.android.youtube", 4)]
    monkey = core.DEBLOAT[0]
    try:
        core.DEBLOAT[0] = monkey + ["com.android.systemui"]  # a bad list entry is still filtered at runtime
        table["-s S shell pm list packages -e"] = (True, "package:com.android.systemui")
        assert core.debloat("S", 1) == []
    finally:
        core.DEBLOAT[0] = monkey


def test_clear_app_cache(fake_run, monkeypatch):
    table, calls = fake_run
    d = "/sdcard/Android/data/com.app/cache"
    du = iter(["2052\t" + d, "4\t" + d])  # before, after
    monkeypatch.setattr(core, "run", lambda args, adb=None, timeout=120: calls.append(args) or (
        (True, next(du)) if args[-1].startswith("du") else (True, "")))
    assert core.clear_app_cache("S", "com.app") == ("ok", 2048 * 1024)
    assert calls[1] == ["-s", "S", "shell", f"rm -rf {d}/* {d}/.[!.]*"]
    monkeypatch.setattr(core, "run", lambda args, adb=None, timeout=120: calls.append(args) or table.get(
        " ".join(args), (True, "")))
    table["-s S shell du -sk " + d] = (True, "4\t" + d)
    assert core.clear_app_cache("S", "com.app") == ("empty", 0)
    table["-s S shell du -sk " + d] = (False, f"du: {d}: Permission denied")
    assert core.clear_app_cache("S", "com.app") == ("none", 0)
    n = len(calls)
    assert core.clear_app_cache("S", "x; reboot") == ("none", 0) and len(calls) == n  # never reaches the shell


def test_processes(fake_run):
    table, _ = fake_run
    table["-s S shell ps -A -o USER,PID,RSS,NAME"] = (True, "USER  PID  RSS NAME\nroot 1 5000 init\n"
                                                             "system 900 200000 system_server\n"
                                                             "u0_a1 2000 80000 com.user.app:push\n"
                                                             "u0_a2 2001 60000 com.android.systemui\nbad line\n")
    table["-s S shell pm list packages"] = (True, "package:com.user.app\npackage:com.android.systemui")
    table["-s S shell pm list packages -3"] = (True, "package:com.user.app")
    p = {x["name"]: x for x in core.processes("S")}
    assert set(p) == {"init", "system_server", "com.user.app:push", "com.android.systemui"}
    assert p["init"]["pkg"] is None and p["com.user.app:push"]["pkg"] == "com.user.app" and p["com.user.app:push"]["own"]
    assert p["com.android.systemui"]["rss"] == 60000 and not p["com.android.systemui"]["own"]
    table["-s S shell ps -A -o USER,PID,RSS,NAME"] = (False, "adb: device 'S' not found")
    with pytest.raises(RuntimeError):
        core.processes("S")


def test_preset_roundtrip_and_validation(fake_run, tmp_path):
    table, calls = fake_run
    base = "-s S shell pm list packages"
    table[base] = (True, "package:com.a\npackage:com.b\npackage:com.android.systemui")
    table[base + " -u"] = (True, "package:com.a\npackage:com.b\npackage:com.gone\npackage:com.android.systemui")
    table[base + " -d"] = (True, "package:com.b")
    assert core.make_preset("S") == {"version": 1, "disabled": ["com.b"], "uninstalled": ["com.gone"]}
    f = tmp_path / "p.json"
    for bad in ('{"version": 2, "disabled": [], "uninstalled": []}', '{"version": 1, "disabled": "com.a"}',
                '{"version": 1, "disabled": ["com.a; reboot"], "uninstalled": []}', "[1]", "{broken",
                '{"version": 1, "disabled": [5], "uninstalled": []}'):
        f.write_text(bad, encoding="utf-8")
        with pytest.raises(ValueError):
            core.read_preset(str(f))
    with pytest.raises(ValueError):
        core.read_preset(str(tmp_path / "missing.json"))
    f.write_text(json.dumps({"version": 1, "disabled": ["com.a", "com.a", "com.android.systemui", "com.nothere"],
                             "uninstalled": ["com.b"]}), encoding="utf-8")
    data = core.read_preset(str(f))
    assert data == {"disabled": ["com.a", "com.android.systemui", "com.nothere"], "uninstalled": ["com.b"]}
    table["-s S shell pm uninstall -k --user 0 com.b"] = (True, "Failure [DELETE_FAILED_USER_RESTRICTED]")
    steps = []
    r = core.apply_preset("S", data, lambda i, n: steps.append((i, n)))
    assert r["ok"] == ["com.a"] and r["missing"] == ["com.nothere"] and r["critical"] == ["com.android.systemui"]
    assert [p for p, _ in r["failed"]] == ["com.b"] and steps[-1] == (4, 4)
    assert ["-s", "S", "shell", "pm", "disable-user", "--user", "0", "com.a"] in calls
    assert not [c for c in calls if "com.android.systemui" in c]  # critical: never touched


def test_own_cache_clear_keeps_log_usable(monkeypatch, tmp_path):
    monkeypatch.setattr(core, "base_dir", lambda: str(tmp_path))
    img = tmp_path / "cache" / "images"
    img.mkdir(parents=True)
    (img / "a.jpg").write_bytes(b"x" * 3000)
    (tmp_path / "update-cache").mkdir()
    (tmp_path / "update-cache" / "c1").write_bytes(b"x" * 1000)
    core.log("hello")
    sizes = {k: n for k, _, n in core.own_cache()}
    assert sizes["images"] == 3000 and sizes["update"] == 1000 and sizes["log"] > 0 and sizes["icons"] == 0
    assert core.clear_own_cache() == 4000 + sizes["log"]
    assert not img.exists() and not (tmp_path / "update-cache").exists()
    core.log("after")  # the log file still works
    assert (tmp_path / "adb-manager.log").read_text(encoding="utf-8").strip().endswith("after")
    assert core.cache_dir("icons") == str(tmp_path / "cache" / "icons")
