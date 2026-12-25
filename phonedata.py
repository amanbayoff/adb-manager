"""Contacts, SMS and calls of a phone, read by adb itself (no root, nothing installed), saved as files on the PC.

contacts.vcf opens anywhere; sms.xml and calls.xml have the format of the Android app «SMS Backup & Restore»; messages.html is for reading."""
import html
import os
import re
import shlex
import time

import adbcore as core
from i18n import t

KINDS = ("contacts", "sms", "calls")
MIME = "vnd.android.cursor.item/"
TEL = {"1": "HOME", "2": "CELL", "3": "WORK", "4": "WORK,FAX", "5": "HOME,FAX", "6": "PAGER"}  # ContactsContract Phone.TYPE
WHERE = {"1": "HOME", "2": "WORK"}
BAD_XML = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff\ud800-\udfff]")


def parse(out, cols):
    """Rows of `content query`: "Row: 0 a=1, b=text". Only the last column may hold any text, also with line breaks."""
    row = re.compile(", ".join(re.escape(c) + "=(.*?)" for c in cols) + r"\Z", re.S)
    res, starts, n = [], [], 0
    for m in re.finditer(r"^Row: (\d+) ", out, re.M):
        if int(m.group(1)) == n:  # a text that looks like another row has a wrong number
            starts.append((m.start(), m.end()))
            n += 1
    for i, (_, a) in enumerate(starts):
        end = starts[i + 1][0] - 1 if i + 1 < n else len(out)
        m = row.match(out[a:end].rstrip("\r"))
        if m:
            res.append(dict(zip(cols, ("" if x == "NULL" else x for x in m.groups()))))
    return res


def query(serial, uri, cols, where="", sort=""):
    cmd = f"content query --uri {uri} --projection {':'.join(cols)}"
    cmd += (" --where " + shlex.quote(where) if where else "") + (" --sort " + shlex.quote(sort) if sort else "")
    ok, out = core.run(["-s", serial, "shell", cmd], timeout=300)
    if not ok or "Row: 0 " not in out and "No result found" not in out:
        core.log(f"{uri}: {core.short(out)}")
        raise RuntimeError(t("pd.denied") if "SecurityException" in out or "Permission Denial" in out else core.short(out) or t("error"))
    return parse(out, cols)


# --- contacts ---
def contacts(serial):
    """[{"name", "tel": [(type, number)], "email", "adr", "org", "note", "bday", "url"}], sorted by name."""
    kinds = ("name", "phone_v2", "email_v2", "postal-address_v2", "organization", "note", "contact_event", "website", "nickname")
    where = "mimetype IN (" + ",".join(f"'{MIME}{k}'" for k in kinds) + ")"
    people = {}
    for r in query(serial, "content://com.android.contacts/data", ("contact_id", "mimetype", "data2", "data1"), where, "contact_id"):
        c = people.setdefault(r["contact_id"], {"name": "", "tel": [], "email": [], "adr": [], "org": "", "note": "", "bday": "", "url": [], "nick": ""})
        kind, kid, v = r["mimetype"][len(MIME):], r["data2"], r["data1"].strip()
        if not v:
            continue
        many = {"phone_v2": ("tel", TEL.get(kid, "OTHER")), "email_v2": ("email", WHERE.get(kid, "OTHER")),
                "postal-address_v2": ("adr", WHERE.get(kid, "OTHER")), "website": ("url", "")}.get(kind)
        if many:
            key = lambda x: re.sub(r"[^\d+]", "", x) or x if kind == "phone_v2" else x.lower()  # noqa: E731
            if key(v) not in [key(x) for _, x in c[many[0]]]:  # one person from several accounts
                c[many[0]].append((many[1], v))
        elif kind == "contact_event":
            c["bday"] = c["bday"] or (v if kid == "3" else "")
        else:
            one = {"name": "name", "organization": "org", "note": "note", "nickname": "nick"}[kind]
            c[one] = c[one] or v
    res = []
    for c in people.values():
        c["name"] = c["name"] or c["nick"] or c["org"] or next((v for k in ("tel", "email") for _, v in c[k]), "")
        if c["name"]:
            res.append(c)
    return sorted(res, key=lambda c: c["name"].lower())


def vcard(people):
    esc = lambda x: x.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\r\n", "\\n").replace("\n", "\\n")  # noqa: E731
    out = []
    for c in people:
        first, _, last = c["name"].rpartition(" ")  # "Ali Valiyev": the last word is the family name
        n = (last, first) if first else ("", last)
        out += ["BEGIN:VCARD", "VERSION:3.0", f"N:{esc(n[0])};{esc(n[1])};;;", "FN:" + esc(c["name"])]
        out += [f"TEL;TYPE={k}:{esc(v)}" for k, v in c["tel"]] + [f"EMAIL;TYPE={k}:{esc(v)}" for k, v in c["email"]]
        out += [f"ADR;TYPE={k}:;;{esc(v)};;;;" for k, v in c["adr"]] + [f"URL:{esc(v)}" for _, v in c["url"]]
        out += [f"{k}:{esc(c[x])}" for k, x in (("ORG", "org"), ("NOTE", "note"), ("BDAY", "bday"), ("NICKNAME", "nick")) if c[x]]
        out.append("END:VCARD")
    return "\r\n".join(out) + "\r\n" if out else ""


def import_contacts(serial, path):
    """Copy a .vcf to the phone and open it there: the phone itself asks where to save. (ok, text)"""
    name = time.strftime("contacts-%Y%m%d-%H%M%S.vcf")
    ok, out = core.run(["-s", serial, "push", path, "/sdcard/Download/" + name], timeout=300)
    if not ok:
        return ok, out
    uri = media_uri(serial, "/sdcard/Download/" + name)
    ok, out = core._act(serial, "shell", f"am start -a android.intent.action.VIEW -t text/x-vcard -d {uri or 'file:///sdcard/Download/' + name}"
                        " --grant-read-uri-permission", timeout=30)
    if not ok or "Error" in out or "does not exist" in out:
        return False, t("pd.import_hand", name=name)
    return True, name


def media_uri(serial, path):
    """content:// address of a file that was just copied, or "": other apps may not read a bare path on Android 10+."""
    real = "/storage/emulated/0" + path[len("/sdcard"):]
    scan(serial, real)
    for _ in range(5):
        try:
            rows = query(serial, "content://media/external/file", ("_id",), "_data='" + real.replace("'", "''") + "'")
        except RuntimeError:
            return ""
        if rows and rows[0]["_id"].isdigit():
            return "content://media/external/file/" + rows[0]["_id"]
        time.sleep(1)
    return ""


def scan(serial, path):
    """Tell the gallery and other apps about a new file or folder."""
    q = shlex.quote(path)
    core.run(["-s", serial, "shell", f"content call --uri content://media --method scan_file --arg {q} >/dev/null 2>&1; "
              f"am broadcast -a android.intent.action.MEDIA_SCANNER_SCAN_FILE -d {shlex.quote('file://' + path)} >/dev/null 2>&1"], timeout=60)


# --- SMS and calls ---
def sms(serial):
    """Newest last. type: 1 received, 2 sent."""
    return query(serial, "content://sms", ("_id", "date", "type", "read", "address", "body"), sort="date ASC")


def calls(serial):
    """Newest last. type: 1 incoming, 2 outgoing, 3 missed, 5 rejected."""
    return query(serial, "content://call_log/calls", ("_id", "date", "type", "duration", "number"), sort="date ASC")


def when(ms, form="%d.%m.%Y %H:%M"):
    try:
        return time.strftime(form, time.localtime(int(ms) / 1000))
    except (ValueError, OSError, OverflowError):
        return "?"


def _attrs(**k):
    q = lambda x: html.escape(BAD_XML.sub("", str(x)), quote=True).replace("\r", "").replace("\n", "&#10;")  # noqa: E731
    return " ".join(f'{a.rstrip("_")}="{q(v)}"' for a, v in k.items())


def sms_xml(rows, name=lambda n: ""):
    lines = ["<sms " + _attrs(protocol="0", address=r["address"], date=r["date"], type=r["type"], subject="null", body=r["body"], toa="null",
                              sc_toa="null", service_center="null", read=r["read"] or "1", status="-1", locked="0",
                              readable_date=when(r["date"]), contact_name=name(r["address"]) or "(Unknown)") + " />" for r in rows]
    return _xml("smses", lines)


def calls_xml(rows, name=lambda n: ""):
    lines = ["<call " + _attrs(number=r["number"], duration=r["duration"] or "0", date=r["date"], type=r["type"],
                               readable_date=when(r["date"]), contact_name=name(r["number"]) or "(Unknown)") + " />" for r in rows]
    return _xml("calls", lines)


def _xml(root, lines):
    return "\n".join(["<?xml version='1.0' encoding='UTF-8' standalone='yes' ?>", f'<{root} count="{len(lines)}">', *lines, f"</{root}>", ""])


def names(people):
    """number -> name of the contact: compared by the last 9 digits, since the country code is often missing."""
    tail = lambda x: re.sub(r"\D", "", x)[-9:]  # noqa: E731
    known = {tail(v): c["name"] for c in people for _, v in c["tel"] if len(tail(v)) >= 7}
    return lambda number: known.get(tail(number), "")


def page(messages, call_rows, name):
    """One HTML page to read: conversations by person, then the calls."""
    e, talks = html.escape, {}
    for r in messages:
        talks.setdefault(r["address"], []).append(r)
    who = lambda n: f"{name(n)} ({n})" if name(n) else n or "?"  # noqa: E731
    out = ["<!doctype html><meta charset=utf-8><meta name=viewport content='width=device-width'><title>ADB Manager</title><style>"
           "body{font:15px 'Segoe UI',sans-serif;max-width:760px;margin:24px auto;padding:0 16px;color:#1b1b1b;background:#f3f3f3}"
           "details{background:#fff;border-radius:8px;margin:8px 0;padding:10px 14px}summary{cursor:pointer;font-weight:600}"
           "p{margin:8px 0;padding:8px 12px;border-radius:10px;background:#eef;white-space:pre-wrap;width:fit-content;max-width:80%;overflow-wrap:anywhere}"
           "p.out{background:#dff6dd;margin-left:auto}small{color:#666;display:block}td{padding:4px 14px 4px 0}</style>"]
    if messages:
        out.append(f"<h2>SMS ({len(messages)})</h2>")
    for number, rows in sorted(talks.items(), key=lambda x: int(x[1][-1]["date"] or 0), reverse=True):
        out.append(f"<details><summary>{e(who(number))} — {len(rows)}</summary>")
        out += [f"<p{' class=out' if r['type'] == '2' else ''}>{e(r['body'])}<small>{when(r['date'])}</small></p>" for r in rows]
        out.append("</details>")
    if call_rows:
        kind = {"1": t("pd.in"), "2": t("pd.out"), "3": t("pd.missed"), "5": t("pd.rejected")}
        out.append(f"<h2>{e(t('pd.calls'))} ({len(call_rows)})</h2><details open><summary>{e(t('pd.list'))}</summary><table>")
        for r in reversed(call_rows):
            sec = int(r["duration"]) if r["duration"].isdigit() else 0
            out.append(f"<tr><td>{when(r['date'])}<td>{e(kind.get(r['type'], ''))}<td>{e(who(r['number']))}<td>{sec // 60}:{sec % 60:02}")
        out.append("</table></details>")
    return "\n".join(out)


def save(serial, folder, kinds, step=lambda i, n, key: None):
    """Write the chosen kinds into folder. ({kind: how many}, [(kind, error)])"""
    got, fails, data = {}, [], {}
    read = {"contacts": contacts, "sms": sms, "calls": calls}
    for i, k in enumerate(KINDS):
        if k not in kinds and k != "contacts":  # contacts are read anyway: names for the numbers
            continue
        step(i, len(KINDS), k)
        try:
            data[k] = read[k](serial)
        except RuntimeError as e:
            if k in kinds:
                fails.append((k, str(e)))
    os.makedirs(folder, exist_ok=True)

    def write(name, text):
        with open(os.path.join(folder, name), "w", encoding="utf-8", newline="", errors="replace") as f:
            f.write(text)
    name = names(data.get("contacts", []))
    for k, file, text in (("contacts", "contacts.vcf", vcard), ("sms", "sms.xml", lambda x: sms_xml(x, name)),
                          ("calls", "calls.xml", lambda x: calls_xml(x, name))):
        if k in kinds and k in data:
            write(file, text(data[k]))
            got[k] = len(data[k])
    if got.get("sms") or got.get("calls"):
        write("messages.html", page(data["sms"] if "sms" in got else [], data["calls"] if "calls" in got else [], name))
    return got, fails
