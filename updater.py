"""Delta update for the one-file exe: download only the chunks the installed exe lacks.

The release carries adb-manager.exe and adb-manager.exe.json (manifest: size, sha256 and
content-defined chunks of the new exe). The client chunks its own exe the same way, reuses
every chunk it already has, fetches the rest with HTTP Range requests, checks every chunk and
the whole file with SHA-256, swaps the exe and rolls back if the new one fails its self-test.
CLI for CI:  python updater.py manifest dist/adb-manager.exe dist/adb-manager.exe.json
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.parse
import urllib.request

# shortcut: authenticity = HTTPS from GitHub hosts + SHA-256 in the manifest; no code signature
# (stdlib has no public-key crypto), add Authenticode signing if a certificate becomes available
HOSTS = {"github.com", "objects.githubusercontent.com", "release-assets.githubusercontent.com"}
FULL_RATIO = 0.7  # need more than this share of the file: fetch it in one go
MASK, MIN, MAX = (1 << 13) - 1, 2048, 65536  # ~8 KB average chunk
GEAR = [int.from_bytes(hashlib.sha256(bytes([i])).digest()[:4], "little") for i in range(256)]
WHATS_NEW = {  # shown once after an update, in the interface language
    "1.1.0": "• Новый интерфейс: панель слева, разделы «Приложения», «Инструменты», «Консоль», «Настройки», "
             "«О программе». Тёмная тема по умолчанию.\n"
             "• Подключение по Wi‑Fi (IP и порт) с историей адресов.\n"
             "• В списке видны названия приложений, а не только пакеты.\n"
             "• Инструменты: сведения об устройстве, скриншот, запись экрана, перезагрузка (обычная, Recovery, "
             "Bootloader), кнопки громкости, питания и камеры, размер экрана, управление через scrcpy.\n"
             "• Консоль: Shell, LogCat, Fastboot, быстрые команды, поиск.\n"
             "• Настройки: размер шрифта, прозрачность, тихий режим, выбор adb и другое.\n"
             "• Обновления теперь скачивают только изменённые части программы.",
}


def chunks(data):
    """Content-defined (gear hash) boundaries: an insertion shifts data without changing later chunks."""
    out, start, h, n = [], 0, 0, len(data)
    for i in range(n):
        h = ((h << 1) + GEAR[data[i]]) & 0xFFFFFFFF
        size = i + 1 - start
        if size >= MIN and not h & MASK or size >= MAX:
            out.append((start, size))
            start, h = i + 1, 0
    if start < n:
        out.append((start, n - start))
    return out


def digest(b):
    return hashlib.sha256(b).hexdigest()[:32]  # chunk id; the whole file is checked with the full hash


def make_manifest(path, version):
    data = open(path, "rb").read()
    return {"version": version, "size": len(data), "sha256": hashlib.sha256(data).hexdigest(),
            "chunks": [[o, n, digest(data[o:o + n])] for o, n in chunks(data)]}


def _open(url, start=None, end=None, timeout=60):
    if urllib.parse.urlparse(url).scheme != "https" or urllib.parse.urlparse(url).hostname not in HOSTS:
        raise ValueError(f"Недоверенный адрес обновления: {url}")
    hdr = {"User-Agent": "adb-manager"}
    if start is not None:
        hdr["Range"] = f"bytes={start}-{end}"
    r = urllib.request.urlopen(urllib.request.Request(url, headers=hdr), timeout=timeout)
    final = urllib.parse.urlparse(r.geturl())
    if final.scheme != "https" or final.hostname not in HOSTS:  # redirect left GitHub
        r.close()
        raise ValueError(f"Недоверенный адрес обновления: {r.geturl()}")
    return r


def fetch_manifest(url):
    with _open(url, timeout=30) as r:
        try:
            m = json.loads(r.read(5_000_000))
        except ValueError:
            raise ValueError("Повреждённый манифест обновления") from None
    try:  # untrusted input: chunks must tile the file, ids are hex (they become file names in the cache)
        pos = 0
        for o, n, cid in m["chunks"]:
            if o != pos or not 0 < n <= MAX or not re.fullmatch("[0-9a-f]{32}", cid):
                raise ValueError
            pos += n
        if pos != m["size"] or not re.fullmatch("[0-9a-f]{64}", m["sha256"]):
            raise ValueError
    except (KeyError, TypeError, ValueError):
        raise ValueError("Повреждённый манифест обновления") from None
    return m


def plan(manifest, old):
    """Chunks of the new file the old file lacks; and a map id -> bytes we can reuse."""
    have = {digest(old[o:o + n]): (o, n) for o, n in chunks(old)}
    need = [c for c in manifest["chunks"] if c[2] not in have]
    return need, have


def runs(need):
    """Merge chunks that touch each other into one Range request."""
    out = []
    for c in need:
        if out and out[-1][-1][0] + out[-1][-1][1] == c[0]:
            out[-1].append(c)
        else:
            out.append([c])
    return out


def download(url, need, cache, progress=None):
    """Fetch the needed chunks into cache/<id> (kept between attempts: resume), each one checked."""
    os.makedirs(cache, exist_ok=True)
    todo = [c for c in need if not os.path.exists(os.path.join(cache, c[2]))]
    total, done = sum(c[1] for c in need), sum(c[1] for c in need if c not in todo)
    for run in runs(todo):
        start, end = run[0][0], run[-1][0] + run[-1][1] - 1
        with _open(url, start, end) as r:
            if r.status == 200:  # server ignored Range: skip to our part of the whole file
                skip = start
                while skip:
                    b = r.read(min(skip, 1 << 20))
                    if not b:  # body shorter than expected: the size check below reports it
                        break
                    skip -= len(b)
            for o, n, cid in run:
                b = r.read(n)
                if len(b) != n or digest(b) != cid:
                    raise ValueError("Загруженная часть обновления повреждена, попробуйте ещё раз")
                with open(os.path.join(cache, cid + ".tmp"), "wb") as f:
                    f.write(b)
                os.replace(os.path.join(cache, cid + ".tmp"), os.path.join(cache, cid))
                done += n
                if progress:
                    progress(done, total)


def build(manifest, old, have, cache):
    parts = []
    for o, n, cid in manifest["chunks"]:
        if cid in have:
            ho, hn = have[cid]
            parts.append(old[ho:ho + hn])
        else:
            parts.append(open(os.path.join(cache, cid), "rb").read())
    data = b"".join(parts)
    if len(data) != manifest["size"] or hashlib.sha256(data).hexdigest() != manifest["sha256"]:
        raise ValueError("Собранный файл не совпадает с контрольной суммой, обновление не установлено")
    return data


def install(exe, data, selftest=True):
    """Swap the running exe (Windows allows renaming it), self-test the new one, roll back on failure."""
    exe = os.path.abspath(exe)  # a bare name would be looked up in PATH when started
    new, old = exe + ".new", exe + ".old"
    try:  # read-only folder (Program Files), full disk, old copy still running: keep the current exe
        with open(new, "wb") as f:
            f.write(data)
        shutil.copymode(exe, new)  # keep the executable bit (non-Windows)
        if os.path.exists(old):
            os.remove(old)
        os.replace(exe, old)
        try:
            os.replace(new, exe)
        except OSError:
            os.replace(old, exe)
            raise
    except OSError as e:
        try:
            os.remove(new)
        except OSError:
            pass
        raise RuntimeError(f"Не удалось заменить файл программы ({e}). Проверьте свободное место и права на папку "
                           f"{os.path.dirname(exe)} или переместите программу в другую папку.") from None
    if selftest:
        try:
            ok = subprocess.run([exe, "--selftest"], timeout=60, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                                env=dict(os.environ, PYINSTALLER_RESET_ENVIRONMENT="1")).returncode == 0
        except (OSError, subprocess.SubprocessError):
            ok = False
        if not ok:
            os.replace(old, exe)  # rollback: the old version stays
            raise RuntimeError("Новая версия не запустилась, оставлена текущая версия")


def update(exe_url, exe, cache, progress=None, selftest=True):
    """Returns (downloaded_bytes, full_size). Raises with a Russian message on any failure."""
    m = fetch_manifest(exe_url + ".json")
    old = open(exe, "rb").read()
    need, have = plan(m, old)
    if sum(c[1] for c in need) > FULL_RATIO * m["size"]:  # little to reuse: one request for everything
        need, have = m["chunks"], {}
    download(exe_url, need, cache, progress)
    install(exe, build(m, old, have, cache), selftest)
    for f in os.listdir(cache):
        os.remove(os.path.join(cache, f))
    os.rmdir(cache)
    return sum(c[1] for c in need), m["size"]


def cleanup(exe):
    """New version started: drop the previous exe kept for rollback."""
    try:
        os.remove(exe + ".old")
    except OSError:
        pass


if __name__ == "__main__":
    if sys.argv[1:2] == ["manifest"]:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import adbcore
        with open(sys.argv[3], "w", encoding="utf-8") as f:  # a file, not stdout: PowerShell ">" may re-encode
            json.dump(make_manifest(sys.argv[2], adbcore.VERSION), f)
