"""Contacts, SMS, calls and moving to another phone. No phone: adb's answers are made up in its real format."""
import os
import xml.etree.ElementTree as ET

import pytest

import adbcore as core
import phonedata as pd
import transfer

SMS = """Row: 0 _id=7, date=1700000000000, type=1, read=1, address=+998 90 123-45-67, body=Salom, body=1
Row: 5 _id=9, date=1, type=1, read=1, address=x, body=not a row
Row: 1 _id=8, date=1700000100000, type=2, read=1, address=901234567, body=<b>&"' 😀\x01
Row: 2 _id=9, date=1700000200000, type=1, read=0, address=MyBank, body=NULL"""


def test_parse_keeps_any_text():
    rows = pd.parse(SMS, ("_id", "date", "type", "read", "address", "body"))
    assert [r["_id"] for r in rows] == ["7", "8", "9"]
    assert rows[0]["body"].startswith("Salom, body=1\nRow: 5 ") and rows[0]["address"] == "+998 90 123-45-67" and rows[2]["body"] == ""
    assert pd.parse("No result found.", ("_id",)) == []


@pytest.fixture
def phone(monkeypatch):
    data = "Row: %d contact_id=%s, mimetype=vnd.android.cursor.item/%s, data2=%s, data1=%s"
    rows = [("1", "name", "Ali", "Ali Valiyev; usta"), ("1", "phone_v2", "2", "+998 90 123 45 67"), ("1", "phone_v2", "2", "+998901234567"),
            ("1", "email_v2", "2", "a@b.c"), ("1", "note", "NULL", "ikki\nqator"), ("1", "contact_event", "1", "2001-01-01"),
            ("1", "contact_event", "3", "1990-05-05"), ("2", "phone_v2", "1", "111"), ("3", "email_v2", "1", "NULL")]
    out = {"com.android.contacts/data": "\n".join(data % (i, *r) for i, r in enumerate(rows)), "content://sms": SMS,
           "call_log": "Row: 0 _id=1, date=1700000000000, type=3, duration=0, number=111\nRow: 1 _id=2, date=1700000900000, type=2, duration=65, number=5"}
    monkeypatch.setattr(core, "run", lambda a, **k: (True, next((v for key, v in out.items() if key in a[-1]), "")))
    return out


def test_save_writes_all_files(phone, tmp_path):
    got, fails = pd.save("S", str(tmp_path / "x"), pd.KINDS)
    assert got == {"contacts": 2, "sms": 3, "calls": 2} and not fails
    v = (tmp_path / "x" / "contacts.vcf").read_bytes().decode()
    assert "FN:Ali Valiyev\\; usta\r\n" in v and v.count("TEL;") == 2 and "NOTE:ikki\\nqator" in v and "BDAY:1990-05-05" in v
    assert "FN:111" in v and v.count("BEGIN:VCARD") == 2
    sms = ET.parse(tmp_path / "x" / "sms.xml").getroot()
    assert sms.tag == "smses" and sms.get("count") == "3" and sms[1].get("body") == "<b>&\"' 😀" and "\n" in sms[0].get("body")
    assert sms[0].get("contact_name") == sms[1].get("contact_name") == "Ali Valiyev; usta" and sms[2].get("contact_name") == "(Unknown)"
    calls = ET.parse(tmp_path / "x" / "calls.xml").getroot()
    assert [c.get("duration") for c in calls] == ["0", "65"]
    page = (tmp_path / "x" / "messages.html").read_text(encoding="utf-8")
    assert "&lt;b&gt;" in page and "<b>&" not in page and "1:05" in page


def test_save_tells_what_failed(phone, tmp_path):
    phone["content://sms"] = "Error while accessing provider:sms\njava.lang.SecurityException: no"
    got, fails = pd.save("S", str(tmp_path), ("sms", "calls"))
    assert got == {"calls": 2} and fails == [("sms", pd.t("pd.denied"))] and not (tmp_path / "contacts.vcf").exists() and not (tmp_path / "sms.xml").exists()


class Phones:
    """Two phones as dicts of files; understands the adb calls of transfer.py."""
    def __init__(self, a, b):
        self.f, self.gone, self.calls, self.broken = {"A": a, "B": b}, None, [], set()

    def __call__(self, args, **k):
        s, cmd = args[1], args[2:]
        self.calls.append((s, cmd))
        if s == self.gone:
            return False, f"error: device '{s}' not found"
        if cmd[0] == "pull":
            src, dest = cmd[2:-1], cmd[-1]
            for p in src:
                with open(dest if len(src) == 1 and not os.path.isdir(dest) else os.path.join(dest, p.rsplit("/", 1)[1]), "wb") as f:
                    f.write(self.f[s][p])
            return True, ""
        if cmd[0] == "push":
            for p in cmd[1:-1]:
                to = cmd[-1] + os.path.basename(p) if cmd[-1].endswith("/") else cmd[-1]
                with open(p, "rb") as f:
                    self.f[s][to] = f.read()[:1] if to in self.broken else f.read()
            return True, ""
        if "find " in cmd[1]:
            return True, "\n".join(f"{len(v)}|{p}" for p, v in self.f[s].items() if any(p.startswith(d + "/") for d in cmd[1].split() if d[0] == "/")) + "\nEND"
        if cmd[1].startswith("stat"):
            return True, "\n".join(f"{len(v)}|{p}" for p, v in self.f[s].items() if core.shlex.quote(p) in cmd[1])
        return True, ""


@pytest.fixture
def two(monkeypatch):
    p = Phones({"/sdcard/DCIM/a.jpg": b"aa", "/sdcard/DCIM/A.JPG": b"AAA", "/sdcard/DCIM/b's.jpg": b"b" * 9, "/sdcard/DCIM/same.jpg": b"new",
                "/sdcard/DCIM/both.jpg": b"both", "/sdcard/DCIM/wh:at?.jpg": b"odd", "/sdcard/Movies/.hid/x": b"h", "/sdcard/Movies/m.mp4": b"mm"},
               {"/sdcard/DCIM/same.jpg": b"other!", "/sdcard/DCIM/both.jpg": b"both"})
    monkeypatch.setattr(core, "run", p)
    monkeypatch.setattr(core, "storage", lambda s: (1, 10))
    return p


def test_files_move_and_nothing_is_overwritten(two):
    old = dict(two.f["B"])
    p = transfer.plan("A", "B", ["photos"])
    assert p["skip"] == {"photos": 1} and p["free"] == 9 and len(p["photos"]) == 6
    assert transfer.move_files("A", "B", p["photos"]) == []
    b = two.f["B"]
    assert all(b[k] == v for k, v in old.items()) and b["/sdcard/DCIM/same (2).jpg"] == b"new"
    for k, v in two.f["A"].items():
        assert b.get(k) == v or "same" in k or ".hid" in k, k
    assert transfer.plan("A", "B", ["photos"])["photos"] == []  # a second run has nothing to do


def test_a_cut_file_is_reported(two):
    two.broken = {"/sdcard/DCIM/b's.jpg"}
    p = transfer.plan("A", "B", ["photos"])
    assert [x[0] for x in transfer.move_files("A", "B", p["photos"])] == ["/sdcard/DCIM/b's.jpg"]


def test_stops_when_a_phone_is_gone_or_the_user_says(two):
    p = transfer.plan("A", "B", ["photos"])
    two.gone = "B"
    with pytest.raises(transfer.Stop):
        transfer.move_files("A", "B", p["photos"])
    with pytest.raises(transfer.Stop):
        transfer.plan("A", "B", ["photos"])
    two.gone = None
    with pytest.raises(transfer.Stop):
        transfer.move_files("A", "B", p["photos"], stop=lambda: True)


def test_batches_keep_to_the_limits():
    todo = [(f"/sdcard/DCIM/{i}.jpg",) * 2 + (1,) for i in range(130)] + [("/sdcard/DCIM/big",) * 2 + (10**9,), ("/sdcard/Movies/x",) * 2 + (1,)]
    assert [len(b) for b in transfer.batches(todo)] == [60, 60, 10, 1, 1]


def test_apps_move(monkeypatch, tmp_path):
    lists = {("A", "-3"): {"com.a", "com.b", "com.c", core.HELPER}, ("B",): {"com.c"}}
    monkeypatch.setattr(core, "_pm", lambda *a: lists[a])
    monkeypatch.setattr(transfer.tools, "app_sizes", lambda s: [("com.a", 5), ("com.c", 7)])
    monkeypatch.setattr(core, "storage", lambda s: None)
    p = transfer.plan("A", "B", ["apps"])
    assert p["apps"] == ["com.a", "com.b"] and p["skip"] == {"apps": 1} and p["size"] == 5 and p["free"] is None
    monkeypatch.setattr(core, "backup", lambda s, x, d: (True, "", [x + ".apk"]))
    monkeypatch.setattr(core, "install_apk", lambda s, *f: (f[0] != "com.b.apk", "INSTALL_FAILED"))
    assert transfer.move_apps("A", "B", p["apps"]) == [("com.b", "INSTALL_FAILED")]
