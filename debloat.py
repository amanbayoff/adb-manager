"""Apps that can be turned off: what each one is and how risky that is.

Names, descriptions and risk come from the Universal Android Debloater list (GPL-3.0). It is not part of this
program: it is downloaded from the project's GitHub to this PC when the user opens the window."""
import http.client
import json
import os
import re
import time

import adbcore as core
import i18n

HOST = "raw.githubusercontent.com"
URL = f"https://{HOST}/Universal-Debloater-Alliance/universal-android-debloater-next-generation/main/resources/assets/uad_lists.json"
MAX_AGE = 7 * 24 * 3600
MAX_SIZE = 20_000_000
RISKS = ("safe", "care", "expert")  # what is offered; "never" is only told about
LEVEL = {"Recommended": "safe", "Advanced": "care", "Expert": "expert", "Unsafe": "never"}
# the list calls some of these harmless: true for the phone, not for its owner
KEEP = re.compile(r"\.fmm$|find|\.adm$|emergency|safety|cellbroadcast|cloud|backup|marvin|accessib|easymover|knox")
OWN = {p: "safe" if i == 0 else "care" for i, level in enumerate(core.DEBLOAT) for p in level}  # without the list
icons = set()  # packages seen with an icon on a phone
db = {}  # {package: {"about", "risk", "needs", "needed"}}


def path():
    return os.path.join(core.cache_dir("uad"), "uad_lists.json")


def parse(data):
    """The downloaded list in our form; entries that look wrong are left out. ValueError: not that list at all."""
    data, out = json.loads(data), {}
    if not isinstance(data, dict):
        raise ValueError("list")
    names = lambda x: {p for p in x if isinstance(p, str)} if isinstance(x, list) else set()  # noqa: E731
    for pkg, x in data.items():
        if core.PKG_RE.match(pkg) and isinstance(x, dict) and x.get("removal") in LEVEL:
            out[pkg] = {"about": str(x.get("description") or "").strip()[:2000], "risk": LEVEL[x["removal"]],
                        "needs": names(x.get("dependencies")), "needed": names(x.get("neededBy"))}
    if not out:
        raise ValueError("empty")
    return out


def load():
    """Read the saved list, if there is one."""
    try:
        with open(path(), "rb") as f:
            new = parse(f.read())
    except (OSError, ValueError):
        return bool(db)
    db.clear()
    db.update(new)
    return True


def download():
    """Fetch the list now. Raises OSError, ValueError or HTTPException; the old list then stays."""
    data = core._get(URL, MAX_SIZE, host=HOST)
    parse(data)
    os.makedirs(os.path.dirname(path()), exist_ok=True)
    with open(path() + ".tmp", "wb") as f:
        f.write(data)
    os.replace(path() + ".tmp", path())
    load()


def update():
    """Download the list if there is none or it is a week old. True: a list is there (perhaps an old one)."""
    try:
        fresh = -60 < time.time() - os.path.getmtime(path()) < MAX_AGE  # the clock of Windows may be a little behind a new file
    except OSError:
        fresh = False
    if not (fresh and load()):
        try:
            download()
        except (OSError, ValueError, http.client.HTTPException) as e:  # no internet, or not the list: the old one still serves
            core.log(f"UAD: {e}")
        load()
    return bool(db)


def about(pkg):
    """(text, in English): our own words if we have them, else those of the list."""
    if pkg in i18n.APPS:
        return i18n.APPS[pkg][i18n.LANG != "ru"], False
    text = db.get(pkg, {}).get("about", "")
    return text, bool(text)


def with_icon(serial):
    """Packages that have an icon on the phone, so that the owner may be using them. Empty: could not be read."""
    ok, out = core.run(["-s", serial, "shell", "cmd", "package", "query-activities", "--brief",
                        "-a", "android.intent.action.MAIN", "-c", "android.intent.category.LAUNCHER"], timeout=30)
    return set(re.findall(r"^\s*([A-Za-z_][\w.]*)/\S+\s*$", out, re.M)) if ok else set()


def risk(pkg):
    """"safe", "care", "expert", "never" or None (nothing known), without looking at the phone."""
    if core.protected(pkg):
        return "never"
    r = db[pkg]["risk"] if pkg in db else OWN.get(pkg)
    return "care" if r == "safe" and KEEP.search(pkg.lower()) else r


def scan(serial):
    """[{pkg, risk, why, users}] of the enabled system apps. why: key of the reason of "care" or ""; users: apps that need it."""
    on, extra, shown = core._pm(serial, "-s", "-e"), core.home_and_ime(serial), with_icon(serial)
    icons.update(shown)
    res = []
    for pkg in sorted(on):
        r = "never" if core.protected(pkg, extra) else risk(pkg)
        if not r:
            continue
        x = db.get(pkg, {})
        users = sorted((x.get("needed", set()) & on) | {p for p in on if pkg in db.get(p, {}).get("needs", ())})
        why = ""
        if KEEP.search(pkg.lower()):
            why = "keep"
        elif pkg in shown:
            why = "icon"
        elif users:
            why = "users"
        elif not shown and OWN.get(pkg) != "safe":
            why = "unknown"
        res.append({"pkg": pkg, "risk": "care" if r == "safe" and why else r, "why": why, "users": users})
    return res
