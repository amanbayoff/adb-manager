"""Move apps and files from one phone to another through this PC. What is already on the new phone is skipped,
so an interrupted transfer simply goes on when it is started again."""
import os
import posixpath
import re
import shlex
import shutil
import tempfile

import adbcore as core
import phonedata
import tools
from i18n import t

FOLDERS = {"photos": tools.MEDIA_DIRS, "docs": ("/sdcard/Download", "/sdcard/Documents"),
           "music": ("/sdcard/Music", "/sdcard/Recordings", "/sdcard/Ringtones", "/sdcard/Audiobooks")}
BATCH, BATCH_SIZE = 60, 500_000_000  # files, bytes that go through the PC at a time
BAD = re.compile(r'[<>:"\\|?*\x00-\x1f]|[. ]$|^(con|prn|aux|nul|com\d|lpt\d)(\.|$)', re.I)  # names Windows cannot store


class Stop(Exception):
    """The phone is gone, or the user stopped it: args[0] is the text."""


def files(serial, kind):
    """{phone path: bytes} of a kind of files; hidden folders are left out."""
    dirs = " ".join(map(shlex.quote, FOLDERS[kind]))
    ok, out = core.run(["-s", serial, "shell", f"find {dirs} -type f -exec stat -c '%s|%n' {{}} + 2>/dev/null; echo END"], timeout=300)
    if not ok or not out.endswith("END"):
        raise Stop(core.short(out))
    res = {}
    for line in out.splitlines():
        size, _, path = line.partition("|")
        if size.isdigit() and path.startswith("/sdcard/") and "/." not in path:
            res[path] = int(size)
    return res


def plan(src, dst, kinds):
    """What there is to do: {"apps": [pkg], kind: [(path, target path, bytes)], "skip": {kind: n}, "size": bytes, "free": bytes}."""
    res = {"skip": {}, "size": 0}
    if "apps" in kinds:
        there, mine = core._pm(dst), core._pm(src, "-3") - {core.HELPER}
        res["apps"] = sorted(mine - there)
        res["skip"]["apps"] = len(mine & there)
        sizes = dict(tools.app_sizes(src) or [])
        res["size"] += sum(sizes.get(p, 0) for p in res["apps"])
    for kind in FOLDERS:
        if kind not in kinds:
            continue
        have, todo = files(dst, kind), []
        taken, skipped = set(have), 0
        for path, size in sorted(files(src, kind).items()):
            to = path
            base, ext = posixpath.splitext(path)
            n = 2
            while to in taken and have.get(to) != size:  # another file with this name: keep both
                to = f"{base} ({n}){ext}"
                n += 1
            if have.get(to) == size:
                skipped += 1
                continue
            taken.add(to)
            todo.append((path, to, size))
        res[kind], res["skip"][kind] = todo, skipped
        res["size"] += sum(x[2] for x in todo)
    st = core.storage(dst)
    res["free"] = st[1] - st[0] if st else None
    return res


def _gone(out):
    return "not found" in out or "offline" in out or "no devices" in out


def _check(ok, out):
    if not ok and _gone(out):
        raise Stop(t("phone.gone"))
    return ok


def move_apps(src, dst, pkgs, step=lambda name: None, stop=lambda: False):
    """[(package, error)] of the apps that did not get through."""
    fails = []
    for p in pkgs:
        if stop():
            raise Stop(t("tr.stopped"))
        step(p)
        with tempfile.TemporaryDirectory(prefix="adbm-") as tmp:
            ok, out, parts = core.backup(src, p, tmp)
            if _check(ok, out) and parts:
                ok, out = core.install_apk(dst, *parts)
                _check(ok, out)
        if not ok:
            fails.append((p, core.short(out)))
    return fails


def batches(todo):
    """Files that can go in one adb call: same folder, the same good name on both sides and on the PC."""
    group, size, where, names = [], 0, None, set()
    for item in todo:
        path, to, n = item
        folder, name = posixpath.split(path)
        single = path != to or BAD.search(name)
        if group and (single or folder != where or len(group) >= BATCH or size + n > BATCH_SIZE or name.lower() in names):
            yield group
            group, size, names = [], 0, set()
        if single:
            yield [item]
            continue
        group, size, where = [*group, item], size + n, folder
        names.add(name.lower())
    if group:
        yield group


def move_files(src, dst, todo, step=lambda name, n: None, stop=lambda: False):
    """[(path, error)] of the files that did not get through; checked by reading the sizes on the new phone."""
    fails, tmp_free = {}, shutil.disk_usage(tempfile.gettempdir()).free
    for group in batches(todo):
        if stop():
            raise Stop(t("tr.stopped"))
        step(posixpath.basename(group[0][0]), len(group))
        if sum(x[2] for x in group) + 200_000_000 > tmp_free:
            fails.update((x[0], t("tr.pc_space")) for x in group)
            continue
        folder = posixpath.dirname(group[0][1])
        with tempfile.TemporaryDirectory(prefix="adbm-") as tmp:
            one = len(group) == 1
            dest = os.path.join(tmp, "file") if one else tmp
            ok, out = core.run(["-s", src, "pull", "-a", *(x[0] for x in group), dest], timeout=3600)
            _check(ok, out)
            here = [dest] if one else [os.path.join(tmp, posixpath.basename(x[0])) for x in group]
            here = [p for p in here if os.path.isfile(p)]  # some may have failed
            if here:
                core.run(["-s", dst, "shell", "mkdir -p " + shlex.quote(folder)], timeout=30)
                ok2, out2 = core.run(["-s", dst, "push", *here, group[0][1] if one else folder + "/"], timeout=3600)
                _check(ok2, out2)
                ok, out = ok and ok2, out if not ok else out2
        there = _sizes(dst, [x[1] for x in group])
        fails.update((x[0], core.short(out) if not ok else t("error")) for x in group if there.get(x[1]) != x[2])
    for folder in sorted({posixpath.dirname(x[1]) for x in todo}):
        phonedata.scan(dst, "/storage/emulated/0" + folder[len("/sdcard"):])
    return list(fails.items())


def _sizes(serial, paths):
    ok, out = core.run(["-s", serial, "shell", "stat -c '%s|%n' " + " ".join(map(shlex.quote, paths)) + " 2>/dev/null; true"], timeout=60)
    _check(ok, out)
    return {p: int(n) for n, _, p in (x.partition("|") for x in out.splitlines()) if n.isdigit()}
