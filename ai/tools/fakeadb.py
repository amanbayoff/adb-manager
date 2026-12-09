#!/usr/bin/env python3
"""Fake adb imitating one phone, for testing without a device.
Files live in $FAKEADB_DIR (default: <tmp>/fakeadb). mode.txt: device | unauthorized | offline | none."""
import json, os, sys, shutil, struct, tempfile, zlib

D = os.environ.get("FAKEADB_DIR", os.path.join(tempfile.gettempdir(), "fakeadb"))
os.makedirs(D, exist_ok=True)
STATE = os.environ.get("FAKEADB_STATE", os.path.join(D, "state.json"))
MODEF = os.path.join(D, "mode.txt")
CALLS = os.path.join(D, "calls.log")
SERIAL = "a1b2c3d4"
HELPER = "io.github.amanbayoff.adbhelper"  # helper app; file helper_oldsig in $FAKEADB_DIR: installed one has another key
HELPER_FILES = "/sdcard/Android/data/" + HELPER + "/files"

SYSTEM = ["android", "com.android.systemui", "com.android.settings", "com.android.phone",
          "com.android.providers.telephony", "com.android.providers.media", "com.google.android.gms",
          "com.google.android.gsf", "com.android.vending", "com.android.chrome", "com.miui.analytics",
          "com.miui.msa.global", "com.miui.weather2", "com.miui.videoplayer", "com.android.bluetooth",
          "com.google.android.youtube", "com.google.android.apps.maps", "com.facebook.appmanager",
          "com.facebook.services", "com.facebook.system", "com.android.inputmethod.latin",
          "com.xiaomi.mipicks", "com.miui.home", "com.miui.daemon", "com.mi.globalbrowser"]
USER = ["com.facebook.katana", "com.whatsapp", "org.telegram.messenger", "com.instagram.android",
        "ru.sberbankmobile", "com.spotify.music", "com.zhiliaoapp.musically",
        "com.example.verylongpackagenamethatgoesonandonforeverandeverjusttotestthecolumnwidth.application.release"]


def load():
    if os.path.exists(STATE):
        return json.load(open(STATE))
    st = {p: {"system": True, "installed": True, "enabled": True} for p in SYSTEM}
    st.update({p: {"system": False, "installed": True, "enabled": True} for p in USER})
    save(st)
    return st


def save(st):
    tmp = f"{STATE}.{os.getpid()}"  # atomic: the app runs several fake adb calls at once
    with open(tmp, "w") as f:
        json.dump(st, f, indent=1)
    os.replace(tmp, STATE)


def fs(path):
    """Phone path -> folder under $FAKEADB_DIR/fs; /sdcard gets a few sample folders and files."""
    root = os.path.join(D, "fs")
    if not os.path.isdir(root):
        for d in ("Android", "DCIM", "Download/Telegram", "Download/Screenshots", "Movies", "Music", "Pictures", "Documents"):
            os.makedirs(os.path.join(root, "sdcard", d))
        for n, size in (("Download/app-release.apk", 25400), ("Download/wallpaper.jpg", 3200), ("Download/notes.txt", 1),
                        ("Android/data/com.whatsapp/cache/img1.bin", 1500), ("Android/data/com.whatsapp/cache/.tmp", 300)):
            os.makedirs(os.path.dirname(os.path.join(root, "sdcard", n)), exist_ok=True)
            with open(os.path.join(root, "sdcard", n), "wb") as f:
                f.write(b"x" * size * 1024)
        os.makedirs(os.path.join(root, "sdcard", "Android/data/org.telegram.messenger/cache"))  # empty cache
    return os.path.join(root, path.strip("/"))


def png(rgb, size=96):
    """A real one-colour PNG (the helper's icons are 96x96)."""
    row = b"\0" + bytes(rgb) * size
    chunk = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))  # noqa: E731
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(row * size)) + chunk(b"IEND", b""))


def mode():
    try:
        return open(MODEF).read().strip()
    except OSError:
        return "device"


def main(a):
    with open(CALLS, "a") as f:
        f.write(" ".join(a) + "\n")
    m = mode()
    if a[:1] == ["devices"]:
        print("List of devices attached")
        if m == "device":
            print(f"{SERIAL}               device usb:1-1 product:alioth_global model:M2012K11AG device:alioth transport_id:1")
        elif m == "unauthorized":
            print(f"{SERIAL}               unauthorized usb:1-1 transport_id:1")
        elif m == "offline":
            print(f"{SERIAL}               offline usb:1-1 transport_id:1")
        print()
        return 0
    if a[:1] == ["kill-server"]:
        return 0
    if a[:1] == ["connect"]:  # only 192.168.* answers
        print(f"connected to {a[1]}" if a[1].startswith("192.168.") else f"cannot connect to {a[1]}: Connection timed out")
        return 0
    if a[:1] == ["disconnect"]:
        print(f"disconnected {a[1]}" if len(a) > 1 else "disconnected everything")
        return 0
    if a[:1] == ["-s"]:
        if a[1] != SERIAL or m != "device":
            print(f"adb: device '{a[1]}' not found", file=sys.stderr)
            return 1
        a = a[2:]
    st = load()
    if a[:4] == ["shell", "pm", "list", "packages"]:
        fl = [x for x in a[4:] if x.startswith("-")]
        flt = next((x for x in a[4:] if not x.startswith("-")), "")
        out = []
        for p, s in st.items():
            if flt not in p: continue
            if not s["installed"] and "-u" not in fl:
                continue
            if "-3" in fl and s["system"]: continue
            if "-s" in fl and not s["system"]: continue
            if "-d" in fl and s["enabled"]: continue
            if "-e" in fl and not s["enabled"]: continue
            out.append("package:" + p)
        print("\n".join(out))
        return 0
    if a[:3] == ["shell", "pm", "uninstall"]:
        p = a[-1]
        if p == "com.xiaomi.mipicks":
            print("Failure [DELETE_FAILED_USER_RESTRICTED]"); return 0
        if p not in st or not st[p]["installed"]:
            print("Failure [not installed for 0]"); return 1
        st[p]["installed"] = False
        save(st); print("Success"); return 0
    if a[:4] == ["shell", "cmd", "package", "install-existing"]:
        p = a[-1]
        if p not in st:
            print(f"android.content.pm.PackageManager$NameNotFoundException: Package {p} doesn't exist")
            return 1
        st[p]["installed"] = True; save(st)
        print(f"Package {p} installed for user: 0"); return 0
    if a[:3] == ["shell", "pm", "disable-user"]:
        p = a[-1]
        if p not in st or not st[p]["installed"]:
            print(f"Error: Unknown package: {p}"); return 255
        st[p]["enabled"] = False; save(st)
        print(f"Package {p} new state: disabled-user"); return 0
    if a[:3] == ["shell", "pm", "enable"]:
        p = a[-1]
        if p not in st or not st[p]["installed"]:
            print(f"Error: Unknown package: {p}"); return 255
        st[p]["enabled"] = True; save(st)
        print(f"Package {p} new state: enabled"); return 0
    if a[:3] == ["shell", "pm", "path"]:
        p = a[-1]
        if p not in st or not st[p]["installed"]:
            return 1
        base = f"/data/app/~~xyz==/{p}-abc==" if not st[p]["system"] else f"/system/app/{p.split('.')[-1]}"
        print(f"package:{base}/base.apk")
        if p == "com.facebook.katana":
            print(f"package:{base}/split_config.arm64_v8a.apk")
        return 0
    if a[:2] == ["shell", "getprop"]:
        print("[ro.product.model]: [M2012K11AG]\n[ro.product.manufacturer]: [Xiaomi]\n[ro.product.brand]: [POCO]\n[ro.product.marketname]: [POCO F3]\n[ro.serialno]: [" + SERIAL + "]\n"
              "[ro.board.platform]: [kona]\n[ro.product.cpu.abi]: [arm64-v8a]\n[ro.build.version.release]: [13]\n"
              "[ro.build.version.sdk]: [33]\n[ro.build.display.id]: [TKQ1.220829.002 test-keys]"); return 0
    if a[:3] == ["shell", "ps", "-A"]:  # processes: a few native ones, then every enabled package
        print("USER           PID   RSS NAME")
        for i, n in enumerate(["init", "zygote64", "surfaceflinger", "system_server"]):
            print(f"root {i + 1:>9} {5000 + i * 90000:>6} {n}")
        for i, (p, v) in enumerate(st.items()):
            if v["installed"] and v["enabled"] and p != "android":
                print(f"u0_a{i:<6} {2000 + i:>5} {30000 + len(p) * 1500:>6} {p}")
                if p == "com.whatsapp":
                    print(f"u0_a{i:<6} {3000 + i:>5} {12000:>6} {p}:pushservice")
        return 0
    if a[:3] == ["shell", "am", "force-stop"]:
        return 0
    if a[:2] == ["shell", "am start -n 'com.android.settings/.Settings$ResetDashboardActivity'"]:  # Android 10 style
        print("Starting: Intent { cmp=com.android.settings/.Settings$ResetDashboardActivity }"); return 0
    if a[:1] == ["shell"] and len(a) == 2 and a[1].startswith("am start -n "):
        print(f"Starting: Intent {{ cmp={a[1][12:]} }}\nError type 3\nError: Activity class {{{a[1][12:]}}} does not exist.")
        return 0
    if a[:3] == ["shell", "am", "start"] and a[-1] == HELPER + "/.Dump":  # helper: icons + index.json, last
        if not st.get(HELPER, {}).get("installed"):
            print(f"Error type 3\nError: Activity class {{{HELPER}/{HELPER}.Dump}} does not exist."); return 0
        d = fs(HELPER_FILES)
        os.makedirs(d, exist_ok=True)
        apps = {p: p.split(".")[-1].capitalize() + " (helper)" for p, v in st.items() if v["installed"]}
        for p, rgb in (("com.whatsapp", (37, 211, 102)), ("org.telegram.messenger", (42, 171, 238)),
                       ("com.android.chrome", (234, 67, 53))):
            with open(os.path.join(d, p + ".png"), "wb") as f:
                f.write(png(rgb))
        json.dump({"version": 1, "apps": apps}, open(os.path.join(d, "index.json"), "w"))
        print(f"Starting: Intent {{ cmp={HELPER}/.Dump }}\nStatus: ok\nLaunchState: COLD\nComplete"); return 0
    if a[:3] == ["shell", "am", "start"]:
        print("Starting: Intent { act=android.settings.SETTINGS }"); return 0
    if a[:2] == ["shell", "ls"] and len(a) == 3:
        if not os.path.exists(fs(a[2])):
            print(f"ls: {a[2]}: No such file or directory"); return 1
        print(a[2]); return 0
    if a[:3] == ["shell", "rm", "-f"] and len(a) == 4:
        if os.path.isfile(fs(a[3])):
            os.remove(fs(a[3]))
        return 0
    if a[:1] == ["uninstall"]:
        if a[1] in st:
            del st[a[1]]; save(st)
        if a[1] == HELPER and os.path.exists(os.path.join(D, "helper_oldsig")):
            os.remove(os.path.join(D, "helper_oldsig"))
        print("Success"); return 0
    if a[:4] == ["shell", "cmd", "package", "resolve-activity"]:
        print("priority=0 preferredOrder=0 match=0x108000 specificIndex=-1 isDefault=true\ncom.miui.home/.launcher.Launcher")
        return 0
    if a[1:] == ["settings", "get", "secure", "default_input_method"]:
        print("com.android.inputmethod.latin/.LatinIME"); return 0
    if a[:1] == ["shell"] and len(a) == 2 and a[1].startswith("du -sk "):  # app cache size
        import shlex
        path = fs(shlex.split(a[1])[2])
        if not os.path.isdir(path):
            print(f"du: {shlex.split(a[1])[2]}: No such file or directory"); return 1
        kb = 4 + sum(-(-os.path.getsize(os.path.join(r, f)) // 4096) * 4 for r, _, fs_ in os.walk(path) for f in fs_)
        print(f"{kb}\t{shlex.split(a[1])[2]}"); return 0
    if a[:1] == ["shell"] and len(a) == 2 and a[1].startswith("rm -rf "):  # app cache contents (globs)
        import glob, shlex
        for pat in shlex.split(a[1])[2:]:
            for f in glob.glob(fs(pat)):
                shutil.rmtree(f) if os.path.isdir(f) else os.remove(f)
        return 0
    if a[:2] in (["shell", "screencap"], ["shell", "rm"], ["shell", "input"], ["shell", "pkill"]):
        return 0
    if a[:2] == ["shell", "screenrecord"]:
        import time; time.sleep(180); return 0
    if a[:2] == ["logcat", "-d"]:  # dump: ends
        print("12-08 10:00:00.000  1234  1234 I FakeTag: fake log dump\n12-08 10:00:01.000  1234  1234 E FakeTag: тест")
        return 0
    if a[:3] == ["shell", "pm", "trim-caches"]:
        return 0
    if a[:1] == ["logcat"]:
        import time
        for i in range(100000):
            print(f"12-08 10:00:{i % 60:02d}.000  1234  1234 {'EIW'[i % 3]} FakeTag: line {i}", flush=True); time.sleep(0.2)
        return 0
    if a[:1] == ["shell"] and len(a) == 2 and a[1].startswith("dumpsys package packages"):  # versions
        for p, v in st.items():
            if v["installed"]:
                print(f"  Package [{p}] (1a2b3c):\n    versionCode=100 minSdk=24\n    versionName={len(p) % 9 + 1}.{len(p) % 4}.{len(p)}")
        return 0
    if a[:1] == ["shell"] and len(a) == 2 and a[1].startswith("stat -c %s "):  # APK sizes
        import shlex
        for f in shlex.split(a[1])[3:]:
            print(len(f) * 1234567)
        return 0
    if a[:1] == ["shell"] and len(a) == 2 and a[1].startswith("dumpsys battery; echo ==="):  # battery details
        print("Current Battery Service state:\n  level: 83\n  technology: Li-ion\n  voltage: 4217\n  temperature: 307\n===\n"
              "cycle_count=247\nbatt_asoc=97\nfirst_use_date=20260212"); return 0
    if a[:3] == ["shell", "dumpsys", "battery"]:
        print("Current Battery Service state:\n  AC powered: false\n  USB powered: true\n  status: 2\n  level: 82\n  scale: 100"); return 0
    if a[:2] == ["shell", "df"]:
        print("Filesystem     1K-blocks     Used Available Use% Mounted on\n"
              "/dev/block/dm-9 119537472 67318784  52087936  57% /data"); return 0
    if a[:1] == ["shell"] and len(a) == 2 and a[1].startswith("ls -la "):  # files: a real folder plays /sdcard
        import shlex, time as tm
        path = fs(shlex.split(a[1])[2])
        if not os.path.isdir(path):
            print(f"ls: {shlex.split(a[1])[2]}: No such file or directory"); return 1
        print("total 8")
        for n in sorted(os.listdir(path)):
            f = os.path.join(path, n)
            when = tm.strftime("%Y-%m-%d %H:%M", tm.localtime(os.path.getmtime(f)))
            print(f"{'d' if os.path.isdir(f) else '-'}rwxrwx--x 2 root sdcard_rw {os.path.getsize(f):>8} {when} {n}")
        return 0
    if a[:1] == ["push"]:
        dst = fs(a[2])
        if os.path.isdir(dst):
            dst = os.path.join(dst, os.path.basename(a[1]))
        shutil.copyfile(a[1], dst)
        print(f"{a[1]}: 1 file pushed, 0 skipped. 20.1 MB/s (12345 bytes in 0.001s)"); return 0
    if a[:1] == ["shell"] and len(a) == 2:  # console: any other one-string command
        print(f"fake shell: {a[1]}"); return 0
    if a[:1] == ["reboot"]:
        return 0
    if a[:1] == ["pull"]:
        src, dst = a[1], a[2]
        if os.path.isdir(dst):  # like real adb: into the folder
            dst = os.path.join(dst, os.path.basename(src.rstrip("/")))
        try:
            if os.path.isdir(fs(src)):
                shutil.copytree(fs(src), dst, dirs_exist_ok=True)
            elif os.path.isfile(fs(src)):  # a file of the fake /sdcard
                shutil.copyfile(fs(src), dst)
            else:
                with open(dst, "wb") as f:
                    f.write(b"PK\x03\x04fakeapk " + src.encode())
        except OSError as e:
            print(f"adb: error: cannot create '{dst}': {e}"); return 1
        print(f"{src}: 1 file pulled, 0 skipped. 12.3 MB/s (4567890 bytes in 0.354s)")
        return 0
    if a[:1] in (["install"], ["install-multiple"]):
        for path in [x for x in a[1:] if not x.startswith("-")]:
            if not os.path.isfile(path):
                print(f"adb: failed to stat {path}: No such file or directory"); return 1
        if a[0] == "install" and "split_config" in a[-1]:
            print("Performing Streamed Install\nadb: failed to install " + a[-1] + ": Failure [INSTALL_FAILED_MISSING_SPLIT: Missing split for com.facebook.katana]"); return 1
        name = "com.example.apptest"
        if os.path.basename(a[-1]) == "adb-helper.apk":
            if os.path.exists(os.path.join(D, "helper_oldsig")):
                print(f"Performing Streamed Install\nadb: failed to install {a[-1]}: Failure [INSTALL_FAILED_UPDATE_INCOMPATIBLE: "
                      f"Existing package {HELPER} signatures do not match newer version; ignoring!]"); return 1
            name = HELPER
        st[name] = {"system": False, "installed": True, "enabled": True}; save(st)
        import time; time.sleep(float(os.environ.get("SLOW","0"))); print("Performing Streamed Install\nSuccess"); return 0
    print(f"adb: unknown command {' '.join(a)}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
