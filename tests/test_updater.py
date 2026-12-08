import io
import json
import os
import random
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import updater  # noqa: E402

URL = "https://github.com/o/r/releases/download/v9/adb-manager.exe"


def blob(n, seed=1):
    return random.Random(seed).randbytes(n)


class Server:
    """Fake GitHub asset host: Range support, byte counter, optional faults."""

    def __init__(self, new, manifest, ranges=True):
        self.files = {URL: new, URL + ".json": json.dumps(manifest).encode()}
        self.sent, self.calls, self.ranges, self.fail_after, self.corrupt = 0, 0, ranges, None, False

    def __call__(self, url, start=None, end=None, timeout=60):
        self.calls += 1
        if self.fail_after is not None and self.calls > self.fail_after:
            raise OSError("connection reset")
        data = self.files[url]
        status = 200
        if start is not None and self.ranges:
            data, status = data[start:end + 1], 206
        if self.corrupt and url == URL:
            data = bytes([data[0] ^ 1]) + data[1:]
        r = io.BytesIO(data)
        r.status = status
        if url == URL:
            self.sent += len(data)
        return r


@pytest.fixture
def env(tmp_path, monkeypatch):
    old = blob(400_000)
    new = old[:150_000] + blob(5_000, seed=2) + old[150_000:]  # insertion shifts everything after it
    exe = tmp_path / "adb-manager.exe"
    exe.write_bytes(old)
    newf = tmp_path / "built.exe"
    newf.write_bytes(new)
    srv = Server(new, updater.make_manifest(str(newf), "9.0.0"))
    monkeypatch.setattr(updater, "_open", srv)
    return dict(old=old, new=new, exe=str(exe), cache=str(tmp_path / "cache"), srv=srv)


def test_chunks_cover_file_and_survive_insertion():
    data = blob(300_000)
    cs = updater.chunks(data)
    assert cs[0][0] == 0 and sum(n for _, n in cs) == len(data)
    assert all(updater.MIN <= n <= updater.MAX for _, n in cs[:-1])
    shifted = b"xyz" + data
    a = {updater.digest(data[o:o + n]) for o, n in cs}
    b = [updater.digest(shifted[o:o + n]) for o, n in updater.chunks(shifted)]
    assert sum(1 for d in b if d not in a) <= 2  # only the chunk around the insertion is new


def test_delta_update_downloads_only_changes(env):
    progress = []
    got, size = updater.update(URL, env["exe"], env["cache"], lambda d, t: progress.append((d, t)), selftest=False)
    assert open(env["exe"], "rb").read() == env["new"] and open(env["exe"] + ".old", "rb").read() == env["old"]
    assert got == env["srv"].sent and env["srv"].sent < size * 0.1  # ~5 KB changed of 405 KB
    assert progress[-1][0] == progress[-1][1] == got and not os.path.exists(env["cache"])
    updater.cleanup(env["exe"])
    assert not os.path.exists(env["exe"] + ".old")


def test_resume_after_broken_connection(env):
    env["new"] = env["new"][:300_000] + blob(4_000, seed=3) + env["new"][300_000:]  # two changed places
    p = os.path.join(os.path.dirname(env["exe"]), "built2.exe")
    open(p, "wb").write(env["new"])
    srv = env["srv"]
    srv.files = {URL: env["new"], URL + ".json": json.dumps(updater.make_manifest(p, "9")).encode()}
    srv.fail_after = 2  # manifest + first range, then the network drops
    with pytest.raises(OSError):
        updater.update(URL, env["exe"], env["cache"], selftest=False)
    assert open(env["exe"], "rb").read() == env["old"]  # nothing installed
    first = srv.sent
    srv.fail_after = None
    updater.update(URL, env["exe"], env["cache"], selftest=False)
    m = json.loads(srv.files[URL + ".json"])
    need, _ = updater.plan(m, env["old"])
    assert srv.sent == sum(c[1] for c in need) and first < srv.sent  # second run fetched only the rest
    assert open(env["exe"], "rb").read() == env["new"]


def test_corrupt_chunk_not_installed(env):
    env["srv"].corrupt = True
    with pytest.raises(ValueError, match="повреждена"):
        updater.update(URL, env["exe"], env["cache"], selftest=False)
    assert open(env["exe"], "rb").read() == env["old"]


def test_wrong_total_hash_not_installed(env):
    m = json.loads(env["srv"].files[URL + ".json"])
    m["sha256"] = "0" * 64
    env["srv"].files[URL + ".json"] = json.dumps(m).encode()
    with pytest.raises(ValueError, match="контрольной суммой"):
        updater.update(URL, env["exe"], env["cache"], selftest=False)
    assert open(env["exe"], "rb").read() == env["old"]


def test_mostly_new_file_fetched_in_one_request(env, tmp_path):
    other = blob(400_000, seed=9)
    p = tmp_path / "o.exe"
    p.write_bytes(other)
    env["srv"].files = {URL: other, URL + ".json": json.dumps(updater.make_manifest(str(p), "9")).encode()}
    env["srv"].ranges = False  # also: a server that ignores Range
    got, size = updater.update(URL, env["exe"], env["cache"], selftest=False)
    assert got == size and env["srv"].calls == 2 and open(env["exe"], "rb").read() == other


def test_rollback_when_new_version_fails(tmp_path):
    exe = tmp_path / "app.exe"
    exe.write_bytes(b"old")
    with pytest.raises(RuntimeError, match="оставлена текущая"):
        updater.install(str(exe), b"not runnable")  # self-test cannot start it
    assert exe.read_bytes() == b"old"


@pytest.mark.parametrize("url", ["http://github.com/x", "https://evil.example/x", "file:///etc/passwd"])
def test_only_github_https(url):
    with pytest.raises(ValueError, match="Недоверенный"):
        updater._open(url)


def test_bad_manifest(env):
    env["srv"].files[URL + ".json"] = b'{"chunks": 5}'
    with pytest.raises(ValueError, match="манифест"):
        updater.update(URL, env["exe"], env["cache"], selftest=False)


def test_whats_new_has_current_version():
    import adbcore
    assert adbcore.VERSION in updater.WHATS_NEW or adbcore.VERSION == "1.0.0"


@pytest.mark.skipif(os.name == "nt", reason="shell script stands in for the exe")
def test_install_keeps_exec_bit_and_relative_path(tmp_path, monkeypatch):
    exe = tmp_path / "app.exe"
    exe.write_text("#!/bin/sh\nexit 1\n")
    exe.chmod(0o755)
    monkeypatch.chdir(tmp_path)
    updater.install("app.exe", b"#!/bin/sh\nexit 0\n")  # new version passes its self-test
    assert exe.read_bytes() == b"#!/bin/sh\nexit 0\n" and os.access(exe, os.X_OK)


@pytest.mark.parametrize("bad", [lambda m: m["chunks"][0].__setitem__(1, 10**12),  # huge length: memory, 416
                                 lambda m: m["chunks"][0].__setitem__(2, "../../settings.json"),  # file name
                                 lambda m: m["chunks"].pop(1),  # gap
                                 lambda m: m.__setitem__("size", 1)])
def test_untrusted_manifest_values_rejected(env, bad):
    m = json.loads(env["srv"].files[URL + ".json"])
    bad(m)
    env["srv"].files[URL + ".json"] = json.dumps(m).encode()
    with pytest.raises(ValueError, match="манифест"):
        updater.update(URL, env["exe"], env["cache"], selftest=False)
    assert open(env["exe"], "rb").read() == env["old"] and env["srv"].sent == 0


def test_short_full_body_does_not_hang(env):
    import threading
    env["srv"].ranges = False
    env["srv"].files[URL] = env["new"][:1000]  # server ignores Range and cuts the body
    err = []
    t = threading.Thread(target=lambda: err.append(pytest.raises(ValueError, updater.update, URL, env["exe"],
                                                                 env["cache"], selftest=False)), daemon=True)
    t.start()
    t.join(10)
    assert not t.is_alive() and "повреждена" in str(err[0].value)


def test_install_cannot_write_keeps_exe(tmp_path):
    exe = tmp_path / "app.exe"
    exe.write_bytes(b"old")
    (tmp_path / "app.exe.new").mkdir()  # stands in for a read-only folder: the new file cannot be written
    with pytest.raises(RuntimeError, match="Не удалось заменить файл программы"):
        updater.install(str(exe), b"new", selftest=False)
    assert exe.read_bytes() == b"old"


def test_install_swap_fails_restores_exe(tmp_path, monkeypatch):
    exe = tmp_path / "app.exe"
    exe.write_bytes(b"old")
    real, calls = os.replace, []

    def replace(a, b):
        calls.append(a)
        if len(calls) == 2:  # new -> exe fails (antivirus lock)
            raise PermissionError("locked")
        real(a, b)
    monkeypatch.setattr(updater.os, "replace", replace)
    with pytest.raises(RuntimeError, match="Не удалось заменить"):
        updater.install(str(exe), b"new", selftest=False)
    assert exe.read_bytes() == b"old" and not os.path.exists(str(exe) + ".new")


def test_manifest_not_json(env):
    env["srv"].files[URL + ".json"] = b"<html>"
    with pytest.raises(ValueError, match="манифест"):
        updater.update(URL, env["exe"], env["cache"], selftest=False)
