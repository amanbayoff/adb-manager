import hashlib
import io
import json
import os
import sys
import subprocess

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import adbcore as core  # noqa: E402


@pytest.fixture
def fake_run(monkeypatch):
    """Map joined args -> (ok, out); records calls."""
    calls, table = [], {}
    stdins = core._stdins = []

    def run(args, adb=None, timeout=120, stdin=None):
        calls.append(args)
        stdins.append(stdin)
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


def test_uninstall_full_for_normal_app(fake_run):
    table, calls = fake_run
    table["-s S shell pm uninstall com.x"] = (True, "Success")
    assert core.uninstall("S", "com.x", full=True) == (True, "Success")  # no -k / --user: data goes too
    assert calls[-1] == ["-s", "S", "shell", "pm", "uninstall", "com.x"]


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
    monkeypatch.setattr(core.updater, "_open", lambda url, timeout=60: io.BytesIO(b"MZ"))
    popen = []
    monkeypatch.setattr(core.subprocess, "Popen", lambda args, **kw: popen.append((args, kw)))
    assert core.download_update(f"https://github.com/{core.REPO}/releases/download/v1/adb-manager.exe") is True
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


def test_device_ip_wlan0(fake_run):
    table, _ = fake_run
    table["-s S shell ip -f inet addr show wlan0"] = (
        True, "35: wlan0: <UP>\n    inet 192.168.1.9/24 brd 192.168.1.255 scope global wlan0\n")
    assert core.device_ip("S") == "192.168.1.9"


def test_device_ip_route_fallback(fake_run):
    table, _ = fake_run
    table["-s S shell ip -f inet addr show wlan0"] = (True, "")  # no inet line
    table["-s S shell ip route"] = (True, "192.168.1.0/24 dev wlan0 proto kernel scope link src 192.168.1.9")
    assert core.device_ip("S") == "192.168.1.9"


def test_device_ip_none(fake_run):
    table, _ = fake_run
    table["-s S shell ip -f inet addr show wlan0"] = (False, "")
    table["-s S shell ip route"] = (False, "")
    assert core.device_ip("S") is None


def test_go_wireless(fake_run, monkeypatch):
    monkeypatch.setattr(core.time, "sleep", lambda *a: None)
    table, calls = fake_run
    table["-s S shell ip -f inet addr show wlan0"] = (True, "inet 192.168.1.9/24 scope global wlan0")
    table["connect 192.168.1.9:5555"] = (True, "connected to 192.168.1.9:5555")
    ok, addr = core.go_wireless("S")
    assert ok and addr == "192.168.1.9:5555" and ["-s", "S", "tcpip", "5555"] in calls


def test_go_wireless_no_ip_skips_tcpip(fake_run, monkeypatch):
    monkeypatch.setattr(core.time, "sleep", lambda *a: None)
    table, calls = fake_run
    table["-s S shell ip -f inet addr show wlan0"] = (False, "")
    table["-s S shell ip route"] = (False, "")
    ok, _ = core.go_wireless("S")
    assert not ok and ["-s", "S", "tcpip", "5555"] not in calls


def test_disconnect(fake_run):
    table, calls = fake_run
    table["disconnect 1.2.3.4:5555"] = (True, "disconnected 1.2.3.4:5555")
    assert core.disconnect("1.2.3.4")[0] and not core.disconnect("")[0]
    assert calls == [["disconnect", "1.2.3.4:5555"], ["disconnect"]]


def test_pair(fake_run):
    table, calls = fake_run
    table["pair 1.2.3.4:37099"] = (True, "Successfully paired to 1.2.3.4:37099 [guid=x]")
    assert core.pair("1.2.3.4:37099", " 123456 ")[0] and core._stdins == ["123456\n"]
    table["pair 1.2.3.4:37099"] = (True, "Failed: Wrong password or password format")  # adb exits 0 on failure
    assert not core.pair("1.2.3.4:37099", "000000")[0]


@pytest.mark.parametrize("addr,code", [("1.2.3.4", "123456"), ("1.2.3.4:1;x", "123456"), ("1.2.3.4:5", "12ab"), ("1.2.3.4:5", "")])
def test_pair_rejects_bad_input(fake_run, addr, code):
    assert core.pair(addr, code)[0] is False and not fake_run[1]


def test_restart_server(fake_run):
    assert core.restart_server()[0] and fake_run[1] == [["kill-server"], ["start-server"]]


def test_device_info(fake_run):
    table, _ = fake_run
    table["-s S shell getprop"] = (True, "[ro.product.model]: [Pixel 7]\r\n[ro.product.cpu.abi]: [arm64-v8a]\r\n"
                                         "[ro.build.version.release]: [14]\n[ro.build.display.id]: []\n")
    info = dict(core.device_info("S"))
    assert info["Модель"] == "Pixel 7" and info["ABI"] == "arm64-v8a" and info["Android"] == "14"
    assert info["Серийный номер"] == "S" and info["ROM"] == "—"
    table["-s S shell getprop"] = (True, "[ro.product.model]: [SM-S731B]\n[ro.product.brand]: [samsung]\n")
    assert dict(core.device_info("S"))["Модель"] == "Samsung Galaxy S25 FE"  # commercial name, not the code
    table["-s S shell getprop"] = (True, "[ro.product.model]: [SM-X999Z]\n[ro.product.brand]: [samsung]\n")
    assert dict(core.device_info("S"))["Модель"] == "Samsung SM-X999Z"  # not in the table: the code stays
    table["-s S shell getprop"] = (True, "[ro.product.model]: [X1]\n[ro.config.marketing_name]: [Phone One]\n")
    assert dict(core.device_info("S"))["Модель"] == "Phone One"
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


def test_adb_terminal_args():
    assert core.adb_args("S", "devices -l") == ["devices", "-l"]  # about adb itself: no phone needed
    assert core.adb_args(None, "connect 1.2.3.4:5555") == ["connect", "1.2.3.4:5555"]
    assert core.adb_args("S", "shell ls /sdcard") == ["-s", "S", "shell", "ls", "/sdcard"]  # the selected phone
    assert core.adb_args("S", "-s OTHER shell id") == ["-s", "OTHER", "shell", "id"]  # an explicit choice stays
    assert core.adb_args("S", "-d logcat -d") == ["-d", "logcat", "-d"]
    assert core.adb_sub(["-s", "X", "reboot", "recovery"]) == "reboot" and core.adb_sub([]) == ""
    assert core.adb_dangerous(["-s", "S", "reboot"]) and core.adb_dangerous(["shell", "rm", "-rf", "/sdcard/x"])
    assert core.adb_dangerous(["exec-out", "reboot"]) and core.adb_dangerous(["tcpip", "5555"])
    assert not core.adb_dangerous(["shell", "ls", "/sdcard"]) and not core.adb_dangerous(["devices"])
    with pytest.raises(LookupError):
        core.adb_args(None, "shell id")  # needs a phone
    for bad in ("shell", "-s S shell", "", "  ", "-s"):
        with pytest.raises(ValueError):
            core.adb_args("S", bad)  # interactive shell / nothing to run
    with pytest.raises(ValueError):
        core.adb_args("S", 'shell "unclosed')


def test_rm_blocks_roots_and_quotes_paths(fake_run):
    table, calls = fake_run
    for bad in ("/", "", "/sdcard", "/sdcard/", "/storage", "/storage/emulated", "/storage/emulated/0", "/storage/ABCD-1234",
                "/data", "/system", "/sdcard/../data", "../x", "relative", "/sdcard/./..",
                "//sdcard", "//", "//storage/emulated/0", "///data", "/mnt/runtime/default/emulated/0", "/mnt/runtime/write/emulated",
                "/mnt/user/0/primary", "/mnt/user/0"):
        ok, out = core.rm("S", bad)
        assert not ok and "нельзя" in out, bad
    assert calls == []  # nothing reached adb
    assert core.rm("S", "/sdcard/DCIM/my pics; x")[0] is not None
    assert calls[-1] == ["-s", "S", "shell", "rm -rf -- '/sdcard/DCIM/my pics; x'"]
    core.rm("S", "//sdcard//DCIM")
    assert calls[-1][-1] == "rm -rf -- /sdcard/DCIM"  # leading slashes collapse, same path the phone sees
    core.rm("S", "/storage/emulated/0/Download/a.txt")
    assert calls[-1][-1] == "rm -rf -- /storage/emulated/0/Download/a.txt"


def test_battery_details(fake_run):
    table, _ = fake_run
    key = "-s S shell " + core.BAT_CMD
    table[key] = (True, "Current Battery Service state:\n  level: 83\n  technology: Li-ion\n  voltage: 4217\n"
                        "  temperature: 307\n===\ncycle_count=247\nbatt_asoc=97\nfirst_use_date=20260212\nbatt_authentic=0")
    d = dict(core.battery_details("S"))
    assert d["bat.level"] == "83%" and d["bat.tech"] == "Li-ion" and d["bat.volt"] == "4,217 V" and d["bat.temp"] == "30,7 °C"
    assert d["bat.cycles"] == "247" and d["bat.asoh"] == "97 %" and d["bat.first"] == "12.02.2026"
    assert d["bat.genuine"] == "no" and d["bat.bsoh"] == "?" and d["bat.wfast"] == "?"  # not given: Unknown, never invented
    table[key] = (True, "level: x\n===\n")
    assert set(dict(core.battery_details("S")).values()) == {"?"}
    table[key] = (False, "error: device offline")
    with pytest.raises(RuntimeError):
        core.battery_details("S")


def test_battery_details_from_dumpsys_and_uevent(fake_run):
    table, _ = fake_run
    key = "-s S shell " + core.BAT_CMD
    table[key] = (True, "Current Battery Service state:\n  level: 90\n  battery_cycle: 312\n  mSavedBatteryAsoc: 98\n===\n")
    d = dict(core.battery_details("S"))
    assert d["bat.cycles"] == "312" and d["bat.asoh"] == "98 %"
    table[key] = (True, "level: 90\n===\nPOWER_SUPPLY_CYCLE_COUNT=77\nPOWER_SUPPLY_BATT_ASOC=95\n")
    d = dict(core.battery_details("S"))
    assert d["bat.cycles"] == "77" and d["bat.asoh"] == "95 %"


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
    for name in ("adbcore.py", "qtui/phone.py", "qtui/apps.py", "scenario.py"):
        src = open(os.path.join(root, name), encoding="utf-8").read()
        assert "pm clear" not in src and '"pm", "clear"' not in src, name  # wipes app data, never use
        assert "wm size" not in src and '"wm", "size"' not in src, name


def test_google_accounts(fake_run):
    table, _ = fake_run
    table["-s S shell dumpsys account"] = (
        True, "Accounts: 3\n  Account {name=user@gmail.com, type=com.google}\n"
        "  Account {name=work@gmail.com, type=com.google}\n  Account {name=u@x, type=com.whatsapp}\n")
    assert core.google_accounts("S") == ["user@gmail.com", "work@gmail.com"]  # Google only, sorted, de-duped


def test_google_accounts_none_and_fail(fake_run):
    table, _ = fake_run
    table["-s S shell dumpsys account"] = (True, "Accounts: 0\n")
    assert core.google_accounts("S") == []
    table["-s S shell dumpsys account"] = (False, "error: device 'S' not found")
    assert core.google_accounts("S") is None


def test_open_accounts(fake_run):
    table, calls = fake_run
    assert core.open_accounts("S") == (True, "accounts")  # SYNC_SETTINGS opens
    assert ["-s", "S", "shell", "am", "start", "-a", "android.settings.SYNC_SETTINGS"] in calls


def test_open_accounts_falls_back_to_settings(fake_run):
    table, calls = fake_run
    table["-s S shell am start -a android.settings.SYNC_SETTINGS"] = (True, "Error: Activity class {x} does not exist.")
    assert core.open_accounts("S") == (True, "settings")
    assert calls[-1] == ["-s", "S", "shell", "am", "start", "-a", "android.settings.SETTINGS"]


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


def test_clear_all_caches_runs_trim_and_junk(fake_run, monkeypatch):
    table, calls = fake_run
    monkeypatch.setattr(core, "storage", lambda s: None)  # no df numbers
    ok, out, freed, before, after = core.clear_all_caches("S")
    assert ok and freed is None and before is None and after is None
    assert ["-s", "S", "shell", "pm", "trim-caches", "999G"] in calls
    assert ["-s", "S", "logcat", "-b", "all", "-c"] in calls
    junk = next(c for c in calls if c[:3] == ["-s", "S", "shell"] and "trim-caches" not in c and c[3].startswith("rm "))
    assert "/sdcard/Android/data/*/cache/*" in junk[3] and junk[3].endswith("true")


def test_clear_all_caches_skips_junk_when_trim_fails(fake_run, monkeypatch):
    table, calls = fake_run
    monkeypatch.setattr(core, "storage", lambda s: None)
    table["-s S shell pm trim-caches 999G"] = (False, "error")
    ok, out, freed, before, after = core.clear_all_caches("S")
    assert not ok
    assert not any(c[:3] == ["-s", "S", "logcat"] for c in calls)  # no junk step after a failed trim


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
    del calls[:]
    r = core.apply_preset("S", {"disabled": ["com.b"], "uninstalled": ["com.gone"]})  # already applied here
    assert r["ok"] == ["com.b", "com.gone"] and not r["failed"]
    assert not [c for c in calls if "disable-user" in c or "uninstall" in c]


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


# --- device picture (Wikipedia) ---
PROPS = {"ro.product.brand": "samsung", "ro.product.manufacturer": "samsung", "ro.product.model": "SM-A525F",
         "ro.product.marketname": "Galaxy A52"}


def wiki(title, src):
    return json.dumps({"query": {"pages": {"1": {"title": title, "thumbnail": {"source": src}}}}}).encode()


@pytest.fixture
def web(monkeypatch, tmp_path):
    """Mocked urlopen: answers[url-prefix] -> bytes or an exception; records (url, user agent)."""
    seen, answers = [], type("D", (dict,), {"redirects": {}})()  # redirects: host -> final url

    class Resp(io.BytesIO):
        url = ""

        def geturl(self):
            return self.url

        def __enter__(self):
            return self

        def __exit__(self, *a):
            pass

    def urlopen(req, timeout=None):
        seen.append((req.full_url, req.get_header("User-agent")))
        ans = next((v for k, v in answers.items() if req.full_url.startswith(k)), b"{}")  # unlisted: empty answer
        if isinstance(ans, Exception):
            raise ans
        r = Resp(ans)
        r.url = answers.redirects.get(req.full_url.split("?")[0].split("/")[2], req.full_url)
        return r
    monkeypatch.setattr(core.urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(core, "base_dir", lambda: str(tmp_path))
    monkeypatch.setattr(core, "getprop", lambda s: dict(PROPS))
    return seen, answers


def test_device_name():
    assert core.device_name(PROPS) == "Samsung Galaxy A52"
    assert core.device_name({"ro.product.brand": "Redmi", "ro.product.manufacturer": "Xiaomi",
                             "ro.product.marketname": "Redmi 9A"}) == "Redmi 9A"
    assert core.device_name({"ro.product.manufacturer": "Google", "ro.product.model": "Pixel 7"}) == "Google Pixel 7"
    assert core.device_name({}) == ""


@pytest.mark.parametrize("name, title, file, ok", [
    ("Samsung Galaxy A52", "Samsung Galaxy A52", "Samsung_Galaxy_A52.png", True),
    ("Samsung Galaxy A52", "Galaxy A52", "A52_front.jpg", True),  # title without the brand
    ("Huawei P30", "Huawei P30", "Huawei_P30_Pro.jpg", True),  # owner's rule: the model token is in the file
    ("Redmi 9A", "Redmi 9A", "Street_in_Bangkok.jpg", False),  # real case: a street photo
    ("Samsung Galaxy A52", "Samsung Galaxy A52 5G", "Samsung_Galaxy_A52.png", False),  # another page
    ("Google Pixel Fold", "Google Pixel Fold", "Pixel_Fold.png", False),  # no model token with a digit
])
def test_wiki_strict_match(name, title, file, ok):
    assert core.wiki_match(name, title, file) is ok


def test_device_image_found_and_cached_once(web):
    seen, answers = web
    src = "https://upload.wikimedia.org/wikipedia/commons/thumb/a/ab/Samsung_Galaxy_A52.png/300px-Samsung_Galaxy_A52.png"
    answers["https://en.wikipedia.org/"] = wiki("Samsung Galaxy A52", src)
    answers["https://upload.wikimedia.org/"] = b"\x89PNG fake"
    what, path = core.device_image("S")
    assert what == "ok" and open(path, "rb").read() == b"\x89PNG fake"
    assert "gsrsearch=Samsung%20Galaxy%20A52" in seen[0][0] and len(seen) == 2
    assert all(ua == f"adb-manager/{core.VERSION} (https://github.com/amanbayoff/adb-manager)" for _, ua in seen)
    assert core.device_image("S") == ("ok", path) and len(seen) == 2  # never asked again


def test_device_image_not_found_marker(web, monkeypatch):
    seen, answers = web
    answers["https://en.wikipedia.org/"] = wiki("Bangkok", "https://upload.wikimedia.org/x/Street.jpg")
    assert core.device_image("S") == ("none", None) and len(seen) == 3  # rejected: no image download; 3 sources asked
    assert core.device_image("S") == ("none", None) and len(seen) == 3
    answers["https://en.wikipedia.org/"] = b'{"batchcomplete": ""}'  # no search result at all
    web[0].clear()
    monkeypatch.setattr(core, "getprop", lambda s: {"ro.product.model": "Nokia 3310"})
    assert core.device_image("S") == ("none", None) and core.device_image("S") == ("none", None) and len(seen) == 3


def test_device_image_offline_leaves_no_marker(web):
    seen, answers = web
    answers["https://en.wikipedia.org/"] = core.urllib.error.URLError("no network")
    assert core.device_image("S") == ("offline", None)
    answers["https://en.wikipedia.org/"] = core.urllib.error.HTTPError("u", 429, "Too Many", {}, None)
    assert core.device_image("S") == ("error", None)
    assert len(seen) == 2 and not os.path.isdir(core.cache_dir("images"))  # no marker: asked again next time


def test_device_image_rejects_other_hosts(web):
    seen, answers = web
    answers["https://en.wikipedia.org/"] = wiki("Samsung Galaxy A52", "https://evil.example/Samsung_Galaxy_A52.png")
    assert core.device_image("S") == ("none", None) and len(seen) == 3


def test_device_image_jpeg(web, monkeypatch):
    seen, answers, real = *web, core.to_png
    answers["https://en.wikipedia.org/"] = wiki("Samsung Galaxy A52", "https://upload.wikimedia.org/a/Galaxy_A52.jpg")
    answers["https://upload.wikimedia.org/"] = b"\xff\xd8jpeg"
    monkeypatch.setattr(core, "WIN", True)
    monkeypatch.setattr(core, "to_png", lambda src, dst: False)  # PowerShell failed: try again next time
    assert core.device_image("S") == ("error", None)
    monkeypatch.setattr(core, "to_png", lambda src, dst: open(dst, "wb").write(b"png") > 0)
    what, path = core.device_image("S")
    assert what == "ok" and path.endswith(".png") and os.listdir(os.path.dirname(path)) == [os.path.basename(path)]
    os.remove(path)
    monkeypatch.setattr(core, "WIN", False)  # elsewhere a JPEG cannot be shown: counts as not found
    monkeypatch.setattr(core, "to_png", real)
    assert core.device_image("S") == ("none", None) and core.device_image("S") == ("none", None) and len(seen) == 6


WD = "https://www.wikidata.org/w/api.php"
COM = "https://commons.wikimedia.org/w/api.php"


def test_device_image_from_wikidata(web):
    seen, answers = web
    answers["https://en.wikipedia.org/"] = b"{}"
    answers[WD + "?format=json&action=wbsearchentities"] = json.dumps(
        {"search": [{"id": "Q1", "label": "Samsung Galaxy A52"}]}).encode()
    answers[WD + "?format=json&action=wbgetentities"] = json.dumps({"entities": {"Q1": {"claims": {"P18": [
        {"mainsnak": {"datavalue": {"value": "Samsung Galaxy A52.png"}}}]}}}}).encode()
    answers["https://commons.wikimedia.org/wiki/Special:FilePath/Samsung_Galaxy_A52.png"] = b"\x89PNG fake"
    answers.redirects["commons.wikimedia.org"] = "https://upload.wikimedia.org/x/Samsung_Galaxy_A52.png"
    what, path = core.device_image("S")
    assert what == "ok" and open(path, "rb").read() == b"\x89PNG fake"
    assert [u.split("?")[0] for u, _ in seen][:2] == ["https://en.wikipedia.org/w/api.php", WD]
    assert all(ua == core.UA for _, ua in seen)  # the same honest User-Agent, no personal data


def test_device_image_wikidata_redirect_leaving_wikimedia_is_refused(web):
    seen, answers = web
    answers[WD + "?format=json&action=wbsearchentities"] = json.dumps({"search": [{"id": "Q1", "label": "Samsung Galaxy A52"}]}).encode()
    answers[WD + "?format=json&action=wbgetentities"] = json.dumps({"entities": {"Q1": {"claims": {"P18": [
        {"mainsnak": {"datavalue": {"value": "Samsung Galaxy A52.png"}}}]}}}}).encode()
    answers.redirects["commons.wikimedia.org"] = "https://evil.example/a.png"
    assert core.device_image("S") == ("error", None)  # not cached as an answer


def test_device_image_from_commons(web):
    seen, answers = web
    answers[COM] = json.dumps({"query": {"pages": {"1": {"imageinfo": [{"thumburl":
        "https://upload.wikimedia.org/wikipedia/commons/thumb/a/ab/Samsung_Galaxy_A52.png/300px-Samsung_Galaxy_A52.png"}]}}}}).encode()
    answers["https://upload.wikimedia.org/"] = b"\x89PNG fake"
    what, path = core.device_image("S")
    assert what == "ok" and os.path.isfile(path) and core.device_image("S") == ("ok", path) and len(seen) == 4


@pytest.mark.parametrize("file, ok", [
    ("300px-Samsung_Galaxy_A52.png", True), ("Galaxy A52 front.jpg", True), ("Samsung Galaxy A52, black.jpg", True),
    ("Samsung_Galaxy_A52_5G.jpg", False), ("Galaxy_A52s.jpg", False), ("Galaxy_A52_Pro.jpg", False),
    ("Galaxy_A5.jpg", False), ("Street_in_Bangkok.jpg", False),
])
def test_commons_match(file, ok):
    assert core.commons_match("Samsung Galaxy A52", "", file) is ok
    assert core.commons_match("Google Pixel Fold", "", "Pixel_Fold.png") is False  # no model token with a digit


def test_to_png_paths_not_in_powershell_code(monkeypatch):
    seen = {}
    monkeypatch.setattr(core, "WIN", True)
    monkeypatch.setattr(core.subprocess, "run", lambda args, **k: seen.update(args=args, env=k["env"]))
    src, dst = "C:\\Users\\O\u2019Brien; calc\\a.jpg", "C:\\Пользователь\\a.png"  # ’ ends a PowerShell string
    core.to_png(src, dst)
    assert src not in seen["args"][-1] and "Brien" not in seen["args"][-1]
    assert seen["env"]["ADBM_SRC"] == src and seen["env"]["ADBM_DST"] == dst


def test_uninstall_deletes_own_cache(tmp_path, monkeypatch):
    monkeypatch.setattr(core, "base_dir", lambda: str(tmp_path))
    iss = open(os.path.join(os.path.dirname(__file__), "..", "installer.iss"), encoding="utf-8").read()
    section = iss.split("[UninstallDelete]")[1]
    for _, path, _ in core.own_cache():
        top = os.path.relpath(path, core.data_dir()).split(os.sep)[0]
        assert '"{app}\\%s"' % top in section, top


# --- helper app ---
def test_helper_install_when_missing(fake_run, monkeypatch, tmp_path):
    table, calls = fake_run
    monkeypatch.setattr(core, "base_dir", lambda: str(tmp_path))
    assert core.helper_install("S") == (False, "missing") and len(calls) == 1  # no APK on this PC: nothing installed
    (tmp_path / "helper").mkdir()
    (tmp_path / "helper" / "adb-helper.apk").write_bytes(b"PK")
    table["-s S install -r " + core.helper_apk()] = (True, "Success")
    assert core.helper_install("S")[0] and calls[-1] == ["-s", "S", "install", "-r", core.helper_apk()]
    table["-s S shell pm list packages " + core.HELPER] = (True, "package:" + core.HELPER)
    calls.clear()
    assert core.helper_install("S") == (True, "") and len(calls) == 1  # there already


def test_helper_reinstall_on_signature_mismatch(monkeypatch, tmp_path):
    calls, outs = [], [(False, "adb: failed to install x: Failure [INSTALL_FAILED_UPDATE_INCOMPATIBLE: Existing package "
                               "io.github.amanbayoff.adbhelper signatures do not match newer version; ignoring!]"),
                        (True, "Success")]
    monkeypatch.setattr(core, "run", lambda args, adb=None, timeout=120: calls.append(args) or (
        outs.pop(0) if args[2] == "install" else (True, "")))
    monkeypatch.setattr(core, "base_dir", lambda: str(tmp_path))
    (tmp_path / "helper").mkdir()
    (tmp_path / "helper" / "adb-helper.apk").write_bytes(b"PK")
    assert core.helper_install("S") == (True, "Success")
    assert [c[2] for c in calls[1:]] == ["install", "uninstall", "install"] and calls[2][-1] == core.HELPER


def test_read_index_validates(tmp_path):
    (tmp_path / "com.ok.app.png").write_bytes(b"png")
    (tmp_path / "index.json").write_text(json.dumps({"version": 1, "apps": {
        "com.ok.app": "  Ok\n App ", "com.no.icon": "No icon", "../evil": "x", "com.bad.label": 5, "a b": "x",
        "com.long": "L" * 500}}))
    labels, icons = core.read_index(str(tmp_path))
    assert labels == {"com.ok.app": "Ok App", "com.no.icon": "No icon", "com.long": "L" * 100}
    assert icons == {"com.ok.app": str(tmp_path / "com.ok.app.png")}
    for bad in ('{"version": 2, "apps": {}}', '{"version": 1, "apps": []}', "[]", "not json"):
        (tmp_path / "index.json").write_text(bad)
        assert core.read_index(str(tmp_path)) is None
    assert core.read_index(str(tmp_path / "nothing")) is None


def test_helper_dump(fake_run, monkeypatch, tmp_path):
    table, calls = fake_run
    monkeypatch.setattr(core.time, "sleep", lambda s: None)
    idx = core.HELPER_FILES + "/index.json"
    table["-s S shell ls " + idx] = (False, "ls: No such file or directory")
    assert core.helper_dump("S", str(tmp_path / "d"), wait=3, tries=1) is None and len(calls) == 6  # force-stop, rm, am start, 3 polls
    table["-s S shell am start -W -n " + core.HELPER + "/.Dump"] = (True, "Error: Activity class does not exist.")
    calls.clear()
    assert core.helper_dump("S", str(tmp_path / "d"), tries=1) is None and len(calls) == 3  # not installed: no waiting
    del table["-s S shell am start -W -n " + core.HELPER + "/.Dump"]
    table["-s S shell ls " + idx] = (True, idx)
    dest = tmp_path / "icons" / "S"
    monkeypatch.setattr(core, "run", lambda args, adb=None, timeout=120: calls.append(args) or (
        (os.mkdir(args[4]), open(os.path.join(args[4], "index.json"), "w").write('{"version": 1, "apps": {"a.b": "AB"}}'), (True, ""))[-1]
        if args[2] == "pull" else table.get(" ".join(args), (True, ""))))
    assert core.helper_dump("S", str(dest)) == ({"a.b": "AB"}, {})
    assert calls[-1] == ["-s", "S", "pull", core.HELPER_FILES, str(dest) + ".new"] and not os.path.exists(str(dest) + ".new")


def test_helper_failure_keeps_last_result_and_updates_old_helper(monkeypatch, tmp_path):
    """Icons came and went: a failed run wiped the cache, an old helper was never replaced, two runs mixed files."""
    monkeypatch.setattr(core.time, "sleep", lambda s: None)
    monkeypatch.setattr(core, "log", lambda m: None)
    monkeypatch.setattr(core, "base_dir", lambda: str(tmp_path))
    (tmp_path / "helper").mkdir()
    (tmp_path / "helper" / "adb-helper.apk").write_bytes(b"PK")
    dest = tmp_path / "icons" / "S"
    dest.mkdir(parents=True)
    (dest / "index.json").write_text('{"version": 1, "helper": 3, "apps": {"old.app": "Old"}}')
    runs, index = [], {"text": None}

    def fake(args, adb=None, timeout=120):
        runs.append(" ".join(args))
        if args[2] == "pull":
            os.mkdir(args[4])
            if index["text"]:
                open(os.path.join(args[4], "index.json"), "w").write(index["text"])
            return True, ""
        return True, ""
    monkeypatch.setattr(core, "run", fake)
    monkeypatch.setattr(core, "install_apk", lambda s, apk: (runs.append("install " + apk), (True, "Success"))[1])
    monkeypatch.setattr(core, "_pm", lambda s, *f: {core.HELPER})
    assert core.helper_dump("S", str(dest), wait=1) is None  # pulled folder had no index.json
    assert core.read_index(str(dest)) == ({"old.app": "Old"}, {})  # last good result kept
    assert runs[0] == f"-s S shell am force-stop {core.HELPER}"
    assert sum(r.startswith("install ") for r in runs) == 1  # reinstalled before the 2nd try
    runs.clear()
    index["text"] = '{"version": 1, "apps": {"a.b": "AB"}}'  # helper v1 (no "helper" key)
    assert core.helper_dump("S", str(dest), wait=1) == ({"a.b": "AB"}, {})
    assert sum(r.startswith("install ") for r in runs) == 1  # old helper replaced for next time
    runs.clear()
    index["text"] = '{"version": 1, "helper": 5, "apps": {"a.b": "AB"}}'
    assert core.helper_dump("S", str(dest), wait=1) and not any(r.startswith("install ") for r in runs)


def test_helper_dump_retries_and_logs_reason(monkeypatch, tmp_path):
    monkeypatch.setattr(core.time, "sleep", lambda s: None)
    logs, runs = [], []
    monkeypatch.setattr(core, "log", logs.append)
    dest = tmp_path / "icons" / "S"
    idx = core.HELPER_FILES + "/index.json"

    def fake(args, adb=None, timeout=120):
        cmd = " ".join(args)
        runs.append(cmd)
        if args[2] == "pull":
            os.makedirs(args[4])
            open(os.path.join(args[4], "index.json"), "w").write('{"version": 1, "apps": {"a.b": "AB"}}')
            return True, ""
        if cmd.endswith("ls " + idx):  # first run: the file is late, second run: there
            return (len([r for r in runs if "am start" in r]) > 1), ""
        return True, ""
    monkeypatch.setattr(core, "run", fake)
    assert core.helper_dump("S", str(dest), wait=2) == ({"a.b": "AB"}, {})  # 2nd try works
    assert len(logs) == 1 and "index.json" in logs[0]  # the 1st failure is logged with its reason
    assert core.helper_dump("S", str(dest), wait=2, tries=1) == ({"a.b": "AB"}, {})


def test_find_tool_bundled_scrcpy(tmp_path, monkeypatch):
    monkeypatch.setattr(core.shutil, "which", lambda n: None)
    (tmp_path / "scrcpy").mkdir()
    exe = tmp_path / "scrcpy" / ("scrcpy.exe" if core.WIN else "scrcpy")
    exe.write_text("")
    assert core.find_tool("scrcpy", str(tmp_path)) == str(exe)
    started = []
    monkeypatch.setattr(core, "base_dir", lambda: str(tmp_path))
    monkeypatch.setattr(core, "ADB", "/our/adb")
    monkeypatch.setattr(core.subprocess, "Popen", lambda args, **k: started.append((args, k["env"]["ADB"])))
    assert core.scrcpy("S") is None and started == [([str(exe), "-s", "S"], "/our/adb")]


def test_scrcpy_args_maps_options(monkeypatch):
    monkeypatch.setattr(core, "scrcpy_major", lambda exe: 2)
    opts = dict(scrcpy_size=1280, scrcpy_fps=60, scrcpy_bitrate=8, scrcpy_off=True, scrcpy_awake=True, scrcpy_touches=True)
    assert core.scrcpy_args("/x/scrcpy", opts) == [
        "--max-size", "1280", "--max-fps", "60", "--video-bit-rate", "8M",
        "--turn-screen-off", "--stay-awake", "--show-touches"]


def test_scrcpy_args_old_version_uses_bit_rate(monkeypatch):
    monkeypatch.setattr(core, "scrcpy_major", lambda exe: 1)
    assert core.scrcpy_args("/x/scrcpy", {"scrcpy_bitrate": 4}) == ["--bit-rate", "4M"]


def test_scrcpy_args_defaults_are_empty(monkeypatch):
    def nope(exe):
        raise AssertionError("version must not be queried when bitrate is 0")
    monkeypatch.setattr(core, "scrcpy_major", nope)
    assert core.scrcpy_args("/x/scrcpy", dict(scrcpy_size=0, scrcpy_fps=0, scrcpy_bitrate=0,
                                              scrcpy_off=False, scrcpy_awake=False, scrcpy_touches=False)) == []


def test_scrcpy_major(monkeypatch):
    monkeypatch.setattr(core.subprocess, "run",
                        lambda *a, **k: type("R", (), {"stdout": "scrcpy 2.4 <https://github.com/x>\n"})())
    assert core.scrcpy_major("/x/scrcpy") == 2
    def boom(*a, **k):
        raise OSError("no exe")
    monkeypatch.setattr(core.subprocess, "run", boom)
    assert core.scrcpy_major("/x/scrcpy") == 2  # unknown -> assume modern


def test_scrcpy_passes_options(monkeypatch):
    monkeypatch.setattr(core, "find_tool", lambda n, base=None: "/x/scrcpy")
    monkeypatch.setattr(core, "scrcpy_major", lambda exe: 2)
    monkeypatch.setattr(core, "ADB", "/our/adb")
    started = []
    monkeypatch.setattr(core.subprocess, "Popen", lambda args, **k: started.append(args))
    assert core.scrcpy("S", {"scrcpy_size": 1024, "scrcpy_off": True}) is None
    assert started == [["/x/scrcpy", "-s", "S", "--max-size", "1024", "--turn-screen-off"]]


def test_missing_parts(tmp_path):
    assert core.missing_parts(str(tmp_path)) == ["scrcpy", "helper"]
    (tmp_path / "scrcpy").mkdir()
    (tmp_path / "helper").mkdir()
    assert core.missing_parts(str(tmp_path)) == []


def test_run_setup_downloads_this_version_into_app_dir(monkeypatch, tmp_path):
    urls, started = [], []

    class R(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *a):
            pass

    monkeypatch.setattr(core, "data_dir", lambda: str(tmp_path))
    monkeypatch.setattr(core, "base_dir", lambda: "C:\\Users\\Ivan Петров\\app")
    sha = hashlib.sha256(b"MZ").hexdigest()
    monkeypatch.setattr(core.updater, "_open", lambda url, timeout=60: urls.append(url) or R(sha.encode() if url.endswith(".sha256") else b"MZ"))
    monkeypatch.setattr(core.subprocess, "Popen", lambda args, **k: started.append(args))
    core.run_setup("1.3.0")
    u = f"https://github.com/{core.REPO}/releases/download/v1.3.0/adb-manager-setup.exe"
    assert urls == [u + ".sha256", u]
    exe = tmp_path / "update-cache" / "adb-manager-setup.exe"
    assert exe.read_bytes() == b"MZ"
    assert started == [[str(exe), "/DIR=C:\\Users\\Ivan Петров\\app"]]


def test_commons_match_short_model_needs_brand():
    assert core.commons_match("Nokia 7", "", "Samsung Galaxy Note 7.jpg") is False  # "7" alone is not a model
    assert core.commons_match("Nokia 7", "", "Nokia_7.jpg") is True


def test_suspicious_apps(fake_run):
    table, _ = fake_run
    table["-s S shell pm list packages -3 -i"] = (True, (
        "package:com.good.app  installer=com.android.vending\n"
        "package:com.side.loaded  installer=null\n"
        "package:com.spy.tool  installer=com.android.vending\n"
        "package:xkqzpwrt  installer=null\n"
        "package:" + core.HELPER + "  installer=null"))
    table["-s S shell settings get secure enabled_accessibility_services"] = (True, "com.spy.tool/com.spy.Svc:com.good.app/x.Y")
    table["-s S shell settings get secure enabled_notification_listeners"] = (True, "null")
    r = dict(core.suspicious("S"))
    assert r["xkqzpwrt"] == ["ssusp.store", "ssusp.name"]
    assert r["com.spy.tool"] == ["ssusp.acc"] and r["com.side.loaded"] == ["ssusp.store"]
    assert "com.good.app" in r and "com.good.app" in dict(core.suspicious("S"))  # accessibility on: flagged
    assert core.HELPER not in r
    assert core.odd_name("com.example.photoeditor") is False and core.odd_name("com.a.x7k2q9m4z1") is True


def test_unused_apps(monkeypatch):
    out = "com.a 40\ncom.b 20\ncom.c 50\ncom.d 45\ncom.e\n" + core.HELPER + " 50\n"
    monkeypatch.setattr(core, "run", lambda args, adb=None, timeout=120: (True, out))
    r = core.unused_apps("S")
    assert dict(r) == {"com.a": "rare", "com.c": "never", "com.d": "restricted"}  # 20=active skipped, helper skipped
    assert r[0][0] in ("com.c",) and r[-1] == ("com.a", "rare")  # least-used (never=50) first, rare (40) last


def test_unused_apps_unsupported_returns_none(monkeypatch):
    monkeypatch.setattr(core, "run", lambda args, adb=None, timeout=120: (True, "com.a \ncom.b \n"))
    assert core.unused_apps("S") is None  # no numeric bucket -> Android 8 or older


def test_unused_apps_run_fails_returns_none(monkeypatch):
    monkeypatch.setattr(core, "run", lambda args, adb=None, timeout=120: (False, "error"))
    assert core.unused_apps("S") is None


@pytest.mark.skipif(sys.platform == "win32", reason="needs sh")
def test_battery_command_exit_code_zero_when_last_node_missing():
    """Bug: the last sysfs node was empty, so `[ -n ... ] && echo` made the whole shell command (and adb) exit 1."""
    r = subprocess.run(["sh", "-c", core.BAT_CMD], capture_output=True)
    assert r.returncode == 0


# --- security patches (attacks that worked before) ---
def test_pm_drops_hostile_package_names(fake_run):
    table, _ = fake_run
    table["-s S shell pm list packages"] = (True, "package:com.ok\npackage:..\\..\\Startup\\a\npackage:x;reboot\npackage:a.b\n ")
    assert core._pm("S") == {"com.ok", "a.b"}


def test_backup_refuses_path_parts_from_phone(fake_run, tmp_path):
    table, calls = fake_run
    assert core.backup("S", "..\\..\\Startup\\a", str(tmp_path))[0] is False
    table["-s S shell pm path com.x"] = (True, "package:/data/app/x/ev il;.bat\npackage:/data/app/x/base.apk")
    ok, _, saved = core.backup("S", "com.x", str(tmp_path))
    assert not ok and saved == [os.path.join(str(tmp_path), "com.x.apk")]  # the odd name is skipped, no pull for it
    assert [c for c in calls if "pull" in c] == [["-s", "S", "pull", "/data/app/x/base.apk", saved[0]]]


def test_shell_dangerous_sees_quoted_and_chained_words():
    for cmd in ("rm -rf /sdcard", "ls; rm -rf /sdcard/x", "pm clear com.a", "settings put global x 1", "am broadcast -a android.intent.action.FACTORY_RESET"):
        assert core.shell_dangerous(cmd), cmd
    assert not core.shell_dangerous("ls /sdcard") and not core.shell_dangerous("getprop ro.product.model")
    assert core.adb_dangerous(["shell", "rm -rf /sdcard"])  # one quoted argument used to pass
    assert not core.adb_dangerous(["shell", "ls", "/sdcard"])


def test_fb_dangerous_equals_form_and_new_words():
    assert core.fb_dangerous("--set-active=a") and core.fb_dangerous("wipe-super") and core.fb_dangerous("gsi wipe")
    assert core.fb_dangerous("delete-logical-partition x") and not core.fb_dangerous("getvar all")


def test_regexes_reject_trailing_newline_and_dash():
    assert not core.PKG_RE.match("com.a\n") and core.PKG_RE.match("com.a")
    assert not core.ADDR_RE.match("-x") and not core.ADDR_RE.match("1.2.3.4\n") and core.ADDR_RE.match("1.2.3.4:5555")


def test_rm_blocks_storage_self_alias():
    assert core.rm_blocked("/storage/self/primary") and not core.rm_blocked("/storage/self/primary/DCIM")


def test_run_setup_rejects_wrong_hash(monkeypatch, tmp_path):
    class R(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *a):
            pass
    monkeypatch.setattr(core, "data_dir", lambda: str(tmp_path))
    monkeypatch.setattr(core.updater, "_open", lambda url, timeout=60: R(b"0" * 64 if url.endswith(".sha256") else b"MZ"))
    monkeypatch.setattr(core.subprocess, "Popen", lambda *a, **k: pytest.fail("must not start"))
    with pytest.raises(ValueError):
        core.run_setup("1.3.0")
    assert not (tmp_path / "update-cache" / "adb-manager-setup.exe").exists()


def test_download_update_refuses_foreign_host(monkeypatch, tmp_path):
    monkeypatch.setattr(core.sys, "frozen", True, raising=False)
    monkeypatch.setattr(core.sys, "executable", str(tmp_path / "adb-manager.exe"))
    monkeypatch.setattr(core, "WIN", True)
    with pytest.raises(ValueError):
        core.download_update("https://evil.example/adb-manager.exe")
    assert not list(tmp_path.iterdir())


def test_log_restarts_when_big(monkeypatch, tmp_path):
    monkeypatch.setattr(core, "data_dir", lambda: str(tmp_path))
    (tmp_path / "adb-manager.log").write_text("x" * 1_000_001)
    core.log("hi")
    assert (tmp_path / "adb-manager.log").read_text().endswith("hi\n") and (tmp_path / "adb-manager.log").stat().st_size < 100


def test_second_round_bypasses():
    assert core.fb_dangerous('"flash" system x') and core.fb_dangerous("erase:userdata") and core.fb_dangerous("format:ext4 userdata")
    assert core.shell_dangerous('r""m -rf /x') and core.shell_dangerous("r\\m -rf /x") and core.shell_dangerous("find /sdcard -delete")
    assert core.adb_dangerous(["wait-for-device", "shell", "rm -rf /sdcard"]) and core.adb_dangerous(["cmd", "package", "uninstall", "x"])
    assert core.rm_blocked("/mnt/media_rw/ABCD-1234")
    assert core.backup("S", "NUL", "x")[0] is False


def test_download_update_refuses_foreign_repo(monkeypatch, tmp_path):
    monkeypatch.setattr(core.sys, "frozen", True, raising=False)
    monkeypatch.setattr(core.sys, "executable", str(tmp_path / "adb-manager.exe"))
    monkeypatch.setattr(core, "WIN", True)
    with pytest.raises(ValueError):
        core.download_update("https://github.com/evil/repo/releases/download/v1/adb-manager.exe")


# --- one app in a window ---
@pytest.fixture
def fake_scrcpy(tmp_path, monkeypatch):
    """A scrcpy that prints its arguments and runs `code`."""
    def make(code, major=5):
        script = tmp_path / "fake.py"
        script.write_text(code)
        real = subprocess.Popen
        monkeypatch.setattr(core, "find_tool", lambda n, base=None: "/x/scrcpy")
        monkeypatch.setattr(core, "scrcpy_major", lambda exe: major)
        started = []
        monkeypatch.setattr(core.subprocess, "Popen", lambda a, **k: started.append(a) or real([sys.executable, str(script)], **k))
        return started
    return make


def test_scrcpy_app_stays_open(fake_scrcpy):
    started = fake_scrcpy("import time\ntime.sleep(20)")
    err, proc = core.scrcpy_app("S", "com.x.app", "My App", {"app_view": "wide", "scrcpy_size": 1024, "scrcpy_fps": 60}, 1.5, sound=False, wait=0.5)
    proc.kill()
    proc.wait()
    assert err is None
    assert started[0] == ["/x/scrcpy", "-s", "S", "--new-display=1920x1200/240", "--start-app=com.x.app", "--window-title=My App",
                          "--no-vd-system-decorations", "--flex-display", "--keep-active", "--display-ime-policy=local", "--no-audio", "--max-fps", "60"]


def test_scrcpy_app_failure_tells_why(fake_scrcpy):
    fake_scrcpy("import sys\nprint('INFO: hi')\nprint('[server] ERROR: New virtual display is not supported', file=sys.stderr)\nsys.exit(1)")
    assert core.scrcpy_app("S", "com.x.app", "A", {}, wait=20) == ("[server] ERROR: New virtual display is not supported", None)
    fake_scrcpy("pass")
    assert core.scrcpy_app("S", "com.x.app", "A", {}, wait=20) == (None, None)  # closed by the user at once


def test_scrcpy_app_old_version_and_bad_name(fake_scrcpy):
    started = fake_scrcpy("pass", major=2)
    assert core.scrcpy_app("S", "com.x.app", "A", {})[0] == core.t("appwin.old")
    fake_scrcpy("pass", major=3)
    assert "--flex-display" not in core.scrcpy_app_args(3, "com.x.app", "A", {})
    assert core.scrcpy_app("S", "bad name", "A", {})[1] is None and not started


def test_system_app_is_turned_off_where_only_root_may_uninstall(fake_run):
    table, calls = fake_run
    un, off, sdk = "-s S shell pm uninstall -k --user 0 com.x", "-s S shell pm disable-user --user 0 com.x", "-s S shell getprop ro.build.version.sdk"
    table[un] = (True, "Success")
    assert core.hide("S", "com.x") == (True, "Success", "uninstall")
    table[un], table[off] = (False, "Error: Only root can delete system app for a particular user"), (True, "Package com.x new state: disabled-user")
    assert core.hide("S", "com.x")[::2] == (True, "disable")
    table[un], table[sdk] = (True, "Failure [something new]"), (True, "37\n")
    assert core.hide("S", "com.x")[::2] == (True, "disable")
    table[off] = (False, "java.lang.SecurityException: Cannot disable")  # the maker forbids that too
    ok, out, _ = core.hide("S", "com.x")
    assert not ok and "root" in out and "Cannot disable" in out
    calls.clear()
    table[sdk] = (True, "34\n")  # an ordinary failure on an older Android stays a failure
    assert core.hide("S", "com.x") == (False, "Failure [something new]", "uninstall") and off.split() not in calls
    table[un], table[sdk] = (True, "Failure [not installed for 0]"), (True, "37\n")
    assert core.hide("S", "com.x")[0] is False and off.split() not in calls


def test_phone_that_refuses_input(fake_run):
    table, _ = fake_run
    cmd = "-s S shell input keyevent 0"
    table[cmd] = (True, "")
    assert not core.input_blocked("S")
    table[cmd] = (False, "java.lang.SecurityException: Injecting input events requires the caller to have the INJECT_EVENTS permission.")
    assert core.input_blocked("S")


def test_scrcpy_keyboard_flag(monkeypatch):
    monkeypatch.setattr(core, "scrcpy_major", lambda exe: 5)
    assert core.scrcpy_args("x", {"scrcpy_uhid": True}) == ["--keyboard=uhid"]
    assert "--keyboard=uhid" in core.scrcpy_app_args(5, "com.x", "X", {"scrcpy_uhid": True})
    monkeypatch.setattr(core, "scrcpy_major", lambda exe: 2)
    assert core.scrcpy_args("x", {"scrcpy_uhid": True}) == []
