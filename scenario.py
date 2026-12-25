"""Scenarios: a named list of steps run on one or several phones."""
import os
import re
import time
from concurrent.futures import ThreadPoolExecutor

import adbcore as core
import tools
from i18n import t

ARGS = {"shot": "", "cache": "", "install": "apk", "open": "app", "stop": "app", "shell": "text", "wait": "sec", "on": "", "off": "", "home": "",
        "dns": "", "nodns": "", "reboot": ""}  # step: what it needs
MAX_WAIT = 3600


def bad_step(do, arg):
    """Why this step cannot run, or ""."""
    need = ARGS.get(do)
    if need is None:
        return t("error")
    if need == "app" and not core.PKG_RE.match(arg):
        return t("sc.bad_app")
    if need == "sec" and not (arg.isdecimal() and 0 < int(arg) <= MAX_WAIT):
        return t("sc.bad_sec", n=MAX_WAIT)
    if need == "text" and not arg.strip():
        return t("sc.bad_text")
    return t("sc.bad_apk") if need == "apk" and not (arg.lower().endswith(".apk") and os.path.isfile(arg)) else ""


def clean(saved):
    """What the settings file holds -> [{"name", "steps": [[do, arg]]}]; anything odd is left out."""
    res = []
    for x in saved if isinstance(saved, list) else []:
        if isinstance(x, dict) and isinstance(x.get("name"), str) and isinstance(x.get("steps"), list):
            steps = [list(s) for s in x["steps"] if isinstance(s, (list, tuple)) and len(s) == 2 and s[0] in ARGS and isinstance(s[1], str)]
            if x["name"].strip() and steps:
                res.append({"name": x["name"].strip()[:60], "steps": steps})
    return res


def risky(steps):
    """Steps to warn about: they restart the phone or may delete something."""
    return [s for s in steps if s[0] == "reboot" or s[0] == "shell" and core.shell_dangerous(s[1])]


def text(step):
    return t("sc." + step[0]) + (": " + (os.path.basename(step[1]) if step[0] == "install" else step[1]) if step[1] else "")


def do_step(s, do, arg, folder, stop):
    if do == "wait":
        end = time.monotonic() + int(arg)
        while time.monotonic() < end and not stop():
            time.sleep(0.2)
        return True, ""
    if do == "shot":
        os.makedirs(folder, exist_ok=True)
        name = re.sub(r"[^\w.-]", "_", s) + time.strftime("-%Y%m%d-%H%M%S")
        n, path = 2, os.path.join(folder, name + ".png")
        while os.path.exists(path):
            n, path = n + 1, os.path.join(folder, f"{name}-{n}.png")
        return core.screenshot(s, path)
    if do == "reboot":
        ok, out = core.reboot(s)
        return (ok, out) if not ok else wait_boot(s, stop)
    if do == "open":  # monkey starts the launcher activity of a package without knowing its name
        ok, out = core._act(s, "shell", "monkey", "-p", arg, "-c", "android.intent.category.LAUNCHER", "1", timeout=30)
        return ok and "No activities found" not in out, out
    if do == "shell":
        return core.shell(s, arg)
    return {"cache": lambda: core.clear_cache(s), "install": lambda: core.install_apk(s, arg), "stop": lambda: core.force_stop(s, arg),
            "on": lambda: core.key(s, core.WAKE), "off": lambda: core.key(s, core.SLEEP), "home": lambda: core.key(s, 3),
            "dns": lambda: tools.dns_set(s, tools.DNS["adguard"]), "nodns": lambda: tools.dns_set(s, "")}[do]()


def wait_boot(s, stop, limit=240):
    """After a restart: until the phone answers again and has finished starting."""
    end, went = time.monotonic() + limit, time.monotonic() + 15
    down = False
    while time.monotonic() < end and not stop():
        ok, out = core.run(["-s", s, "shell", "getprop sys.boot_completed"], timeout=10)
        down |= not ok
        if ok and out.strip() == "1" and (down or time.monotonic() > went):
            return True, ""
        time.sleep(2)
    return False, t("act.timeout")


def run(s, steps, folder, step=lambda i, n, name: None, stop=lambda: False):
    """[(step text, error)] of one phone. A failed step ends it: the next ones usually need it."""
    for i, (do, arg) in enumerate(steps):
        if stop():
            return [(text((do, arg)), t("tr.stopped"))]
        step(i, len(steps), text((do, arg)))
        why = bad_step(do, arg)
        ok, out = (False, why) if why else do_step(s, do, arg, folder, stop)
        core.log(f"{s}: {text((do, arg))}: " + ("OK" if ok else core.short(out)))
        if not ok:
            return [(text((do, arg)), core.short(out) or t("error"))]
    return []


def run_all(serials, steps, folder, step=lambda k, n, name: None, stop=lambda: False):
    """{serial: errors}; the phones work side by side."""
    done, total = [0], len(serials) * len(steps)

    def tell(i, n, name):
        step(done[0], total, name)
        done[0] += 1

    def one(s):
        try:
            return run(s, steps, folder, tell, stop)
        except Exception as e:  # one phone's trouble must not hide the others' results
            return [(t("error"), str(e))]
    with ThreadPoolExecutor(max(1, min(8, len(serials)))) as pool:
        return dict(zip(serials, pool.map(one, serials)))
