"""Desktop shortcut of a phone app."""
import os
import struct
import sys
import types

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import adbcore as core  # noqa: E402
import shortcut  # noqa: E402


def test_icon_file():
    data = shortcut.ico(b"\x89PNG", 256)
    assert struct.unpack("<3H", data[:6]) == (0, 1, 1) and data[6:8] == b"\0\0" and data[22:] == b"\x89PNG"
    assert struct.unpack("<2I", data[14:22]) == (4, 22)


def test_create_keeps_names_out_of_the_script(monkeypatch, tmp_path):
    seen, code = [], [0]
    monkeypatch.setattr(core, "data_dir", lambda: str(tmp_path))
    monkeypatch.setattr(core, "run", lambda a, **k: (True, "R58\n"))
    monkeypatch.setattr(shortcut.subprocess, "run", lambda a, **k: (seen.append((a, k["env"])), types.SimpleNamespace(returncode=code[0], stderr="denied", stdout=""))[1])
    assert shortcut.create("S", "com.x", '$(calc)" & "\\ Ёж.', b"png", 256) == "$(calc) &  Ёж"
    args, env = seen[0]
    assert args[-1] == shortcut.SCRIPT and "-NoProfile" in args and env["ADBM_ARGS"] == '--app com.x --phone R58 --name "$(calc) &  Ёж"'
    assert (tmp_path / "shortcuts" / "com.x.ico").is_file()
    code[0] = 1
    with pytest.raises(RuntimeError, match="denied"):
        shortcut.create("S", "com.x", "X", b"png", 256)
    monkeypatch.setattr(core, "run", lambda a, **k: (False, "device offline"))
    with pytest.raises(RuntimeError):
        shortcut.create("S", "com.x", "X", b"png", 256)


def test_parse():
    assert shortcut.parse(["exe", "--app", "com.x", "--phone", "R58", "--name", "Чат"]) == ("com.x", "R58", "Чат")
    assert shortcut.parse(["exe", "--app", "com.x", "--phone", "R58"]) == ("com.x", "R58", "com.x")
    for bad in ([], ["--app"], ["--app", "com.x"], ["--app", "x; rm", "--phone", "1"], ["--selftest"]):
        assert shortcut.parse(["exe", *bad]) is None


def test_phone_is_found_by_its_number(monkeypatch):
    devs, joined = [("192.168.1.5:41000", "device", ""), ("R1", "device", "")], []
    numbers = {"192.168.1.5:41000": "R58", "R1": "R1", "192.168.1.6:1": "R7"}
    monkeypatch.setattr(core, "devices", lambda: devs)
    monkeypatch.setattr(shortcut, "serial_number", numbers.get)
    monkeypatch.setattr(shortcut.time, "sleep", lambda s: None)
    monkeypatch.setattr(shortcut.tools, "wifi_services", lambda: [("adb-R7-x", "192.168.1.6:1")])
    monkeypatch.setattr(core, "connect", lambda a: (joined.append(a), devs.append((a, "device", "")))[0])
    assert shortcut.find("R58") == "192.168.1.5:41000" and shortcut.find("R1") == "R1" and not joined
    assert shortcut.find("R7") == "192.168.1.6:1" and joined == ["192.168.1.6:1"]
    assert shortcut.find("none", 0) is None
    opened = []
    monkeypatch.setattr(core, "scrcpy_app", lambda *a: (opened.append(a), (None, None))[1])
    assert shortcut.launch(("com.x", "R1", "X"), {}) is None and opened == [("R1", "com.x", "X", {})]
    monkeypatch.setattr(shortcut, "find", lambda n: None)
    assert "X" in shortcut.launch(("com.x", "R9", "X"), {}) and len(opened) == 1
