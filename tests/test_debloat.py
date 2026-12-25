"""The list of apps that can be turned off. No network, no phone."""
import json
import os

import pytest

import adbcore as core
import debloat
import i18n


def item(risk, needs=(), needed=(), about="text"):
    return {"list": "Oem", "description": about, "dependencies": list(needs), "neededBy": list(needed), "labels": [], "removal": risk}


LIST = {"com.x.ads": item("Recommended"), "com.x.mail": item("Recommended"), "com.x.fmm": item("Recommended"),
        "com.x.core": item("Recommended", needed=["com.x.gallery"]), "com.x.lib": item("Recommended"),
        "com.x.gallery": item("Advanced", needs=["com.x.lib"]), "com.x.deep": item("Expert"), "com.x.boot": item("Unsafe"),
        "com.x.home": item("Recommended"), "com.android.systemui": item("Recommended")}


@pytest.fixture
def phone(monkeypatch, tmp_path):
    monkeypatch.setattr(core, "data_dir", lambda: str(tmp_path))
    monkeypatch.setattr(debloat, "db", {})
    monkeypatch.setattr(debloat, "icons", set())
    out = {"packages": (True, "\n".join("package:" + p for p in [*LIST, "com.x.unknown"])),
           "query-activities": (True, "2 activities found:\n  Activity #0:\n    priority=0 match=0x108000\n    com.x.mail/.Main\n"
                                      "com.x.gallery/com.x.gallery.A\n"),
           "resolve-activity": (True, "priority=0\ncom.x.home/.Home")}
    monkeypatch.setattr(core, "run", lambda a, **k: next((v for key, v in out.items() if key in a), (True, "")))
    return out


def serve(monkeypatch, data):
    calls = []

    def get(url, limit, host=None):
        calls.append(url)
        if isinstance(data, Exception):
            raise data
        return data
    monkeypatch.setattr(core, "_get", get)
    return calls


def test_scan_sorts_by_risk(phone, monkeypatch):
    serve(monkeypatch, json.dumps(LIST).encode())
    assert debloat.update()
    r = {a["pkg"]: (a["risk"], a["why"]) for a in debloat.scan("S")}
    assert r == {"com.x.ads": ("safe", ""), "com.x.mail": ("care", "icon"), "com.x.fmm": ("care", "keep"),
                 "com.x.core": ("care", "users"), "com.x.lib": ("care", "users"), "com.x.gallery": ("care", "icon"),
                 "com.x.deep": ("expert", ""), "com.x.boot": ("never", ""), "com.x.home": ("never", ""),
                 "com.android.systemui": ("never", "")}  # our own protection wins over the list; unknown apps are not offered


def test_without_icons_nothing_new_is_called_safe(phone, monkeypatch):
    serve(monkeypatch, json.dumps(LIST).encode())
    debloat.update()
    phone["query-activities"] = (False, "Unknown command")
    assert not [a for a in debloat.scan("S") if a["risk"] == "safe"]


def test_offline_uses_the_old_list_or_our_own(phone, monkeypatch):
    serve(monkeypatch, OSError("no net"))
    assert debloat.update() is False
    phone["packages"] = (True, "package:com.miui.analytics\npackage:com.miui.weather2\npackage:com.x.ads")
    assert [(a["pkg"], a["risk"]) for a in debloat.scan("S")] == [("com.miui.analytics", "safe"), ("com.miui.weather2", "care")]
    serve(monkeypatch, json.dumps(LIST).encode())
    assert debloat.update()
    os.utime(debloat.path(), (1, 1))
    calls = serve(monkeypatch, OSError("no net"))
    debloat.db.clear()
    assert debloat.update() and calls and "com.x.ads" in debloat.db


def test_fresh_list_is_not_downloaded_again_and_garbage_does_not_replace_it(phone, monkeypatch):
    serve(monkeypatch, json.dumps(LIST).encode())
    debloat.update()
    calls = serve(monkeypatch, b"<html>")
    assert debloat.update() and not calls
    for bad in (b"<html>", b"[]", b"{}", b'{"com.x.a": 5, "bad name;rm": {"removal": "Expert"}}'):
        os.utime(debloat.path(), (1, 1))
        serve(monkeypatch, bad)
        assert debloat.update() and "com.x.ads" in debloat.db


def test_about(phone, monkeypatch):
    serve(monkeypatch, json.dumps(LIST).encode())
    debloat.update()
    monkeypatch.setattr(i18n, "LANG", "uz")
    assert debloat.about("com.x.ads") == ("text", True) and debloat.about("com.nothing") == ("", False)
    assert debloat.about("com.miui.analytics") == (i18n.APPS["com.miui.analytics"][1], False)
    assert all(p in i18n.APPS for level in core.DEBLOAT for p in level)
