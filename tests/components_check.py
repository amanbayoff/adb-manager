"""Windows CI only: the real scrcpy and adb are downloaded and put into a copy of the program folder, over running ones.
python tests/components_check.py pkg"""
import os
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import adbcore as core  # noqa: E402
import components as c  # noqa: E402

base = os.path.join(tempfile.mkdtemp(), "app")
shutil.copytree(sys.argv[1], base)
core.base_dir = core.data_dir = lambda: base
sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # the log is in Russian
core.on_log = print
get = core._get


def signed(url, limit, host=None):
    """GitHub's hourly limit is shared by all CI machines of one address: ask with the job's token."""
    if host != "api.github.com":
        return get(url, limit, host)
    req = c.urllib.request.Request(url, headers={"User-Agent": "adb-manager", "Authorization": "Bearer " + os.environ["GITHUB_TOKEN"]})
    with c.urllib.request.urlopen(req, timeout=30) as r:
        return r.read(limit)


core._get = signed
core.ADB = core.find_adb()
assert core.ADB == os.path.join(base, "adb.exe"), core.ADB
found = {x["id"]: x for x in c.check()}
for x in found.values():
    print({k: x[k] for k in ("id", "now", "new", "state")})
    assert x["state"] != "error" and (x["now"] or x["id"] == "uad"), x
with open(os.path.join(base, "scrcpy", "old.txt"), "w") as f:
    f.write("of the old version")
core.run(["start-server"])  # its exe is in use while it is replaced
out = c.install_all([found[i] for i in ("scrcpy", "adb", "uad")], lambda *a: None)
assert not any(out.values()), out
for i in ("scrcpy", "adb"):
    assert core.ver(c.installed(i)) == core.ver(found[i]["new"]), i
assert c.installed("uad") and not os.path.exists(os.path.join(base, "scrcpy", "old.txt"))
assert os.path.isfile(os.path.join(base, "scrcpy", "NOTICE.txt"))
assert core.devices() == [], "the new adb server does not answer"
p = subprocess.Popen(["cmd", "/c", "copy", os.path.join(os.environ["SystemRoot"], "System32", "PING.EXE"), os.path.join(base, "x.exe")])
p.wait()
os.replace(os.path.join(base, "x.exe"), os.path.join(base, "scrcpy", "scrcpy.exe"))
p = subprocess.Popen([os.path.join(base, "scrcpy", "scrcpy.exe"), "-n", "60", "127.0.0.1"], stdout=subprocess.DEVNULL)  # an open window
try:
    assert c.mirroring() and c.install_all([found["scrcpy"]])["scrcpy"], "replaced under an open window"
finally:
    p.kill()
core.run(["kill-server"])
c.cleanup()
left = [n for n in os.listdir(base) if n.endswith(".old") or n.startswith(c.STAGE)]
assert not left, left
print("components: OK")
