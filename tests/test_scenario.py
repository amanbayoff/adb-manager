"""Scenarios and the frame counter. No phone."""
import threading

import adbcore as core
import scenario as sc
import tools


def test_clean_drops_what_is_wrong():
    good = {"name": " A ", "steps": [["shot", ""], ["wait", "2"], ["no such", ""], "x", ["shell", 5]]}
    assert sc.clean([good, 5, {"name": "", "steps": [["shot", ""]]}, {"name": "B", "steps": []}, {"name": 1}]) == [
        {"name": "A", "steps": [["shot", ""], ["wait", "2"]]}]
    assert sc.clean(None) == sc.clean("x") == []


def test_bad_steps(tmp_path):
    apk = tmp_path / "a.apk"
    apk.write_bytes(b"")
    for do, arg, ok in (("open", "com.a.b", True), ("open", "a; rm -rf /", False), ("wait", "0", False), ("wait", "5", True), ("wait", "99999", False),
                        ("shell", " ", False), ("install", str(apk), True), ("install", "/no.apk", False), ("nope", "", False), ("shot", "", True)):
        assert (sc.bad_step(do, arg) == "") is ok, (do, arg)


def test_every_step_reaches_the_phone(monkeypatch, tmp_path):
    calls = []
    monkeypatch.setattr(core, "run", lambda a, **k: calls.append(" ".join(a)) or (True, "1"))
    monkeypatch.setattr(core, "screenshot", lambda s, p: calls.append("shot " + s) or (True, ""))
    monkeypatch.setattr(sc, "wait_boot", lambda s, stop: (True, ""))
    apk = tmp_path / "a.apk"
    apk.write_bytes(b"")
    arg = {"apk": str(apk), "app": "com.a.b", "text": "ls", "sec": "1", "": ""}
    for do, need in sc.ARGS.items():
        calls.clear()
        assert sc.run("S", [[do, arg[need]]], str(tmp_path)) == [], do
        assert calls or do == "wait", do


def test_a_failed_step_ends_only_that_phone(monkeypatch):
    seen = []

    def step(s, do, arg, folder, stop):
        seen.append((s, do))
        if s == "C":
            raise OSError("boom")
        return s != "B", "device offline"
    monkeypatch.setattr(sc, "do_step", step)
    res = sc.run_all(["A", "B", "C"], [["home", ""], ["on", ""]], "")
    assert res["A"] == [] and "offline" in res["B"][0][1] and "boom" in res["C"][0][1]
    assert ("A", "on") in seen and ("B", "on") not in seen


def test_stop(monkeypatch):
    stop = threading.Event()
    stop.set()
    assert sc.run("S", [["wait", "3000"]], "", stop=stop.is_set)


def test_risky():
    assert sc.risky([["shot", ""], ["reboot", ""], ["shell", "rm -rf /sdcard/x"], ["shell", "ls"]]) == [["reboot", ""], ["shell", "rm -rf /sdcard/x"]]


def test_frames(monkeypatch):
    monkeypatch.setattr(core, "run", lambda a, **k: (True, "app=com.x.y\nTotal frames rendered: 1500"))
    app, n, _ = tools.frames("S")
    assert (app, n) == ("com.x.y", 1500)
    assert tools.fps(("a", 10, 1.0), ("a", 130, 3.0)) == 60
    assert tools.fps(None, ("a", 1, 1.0)) is tools.fps(("a", 5, 1.0), ("b", 9, 2.0)) is tools.fps(("a", 5, 1.0), ("a", 2, 2.0)) is None
    monkeypatch.setattr(core, "run", lambda a, **k: (True, "app=com.game"))
    assert tools.frames("S") is None
