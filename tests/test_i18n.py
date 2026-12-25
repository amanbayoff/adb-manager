"""Every text exists in both languages; no Russian text left in the code outside i18n.py."""
import os
import re
import string
import sys
import tokenize

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import i18n  # noqa: E402
import updater  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CYR = re.compile("[А-Яа-яЁё]")


def fields(s):
    return {f for _, f, _, _ in string.Formatter().parse(s) if f}


def test_both_languages_same_keys_and_placeholders():
    for key, v in i18n.T.items():
        assert isinstance(v, tuple) and len(v) == 2 and all(v), key
        assert fields(v[0]) == fields(v[1]), key
        assert not CYR.search(v[1]), key  # Uzbek: Latin script
    for ver, text in updater.WHATS_NEW.items():
        assert set(text) == set(i18n.LANGS) and all(text.values()), ver


def test_t_switches_language():
    try:
        assert i18n.t("nav.apps") == "Приложения"
        i18n.LANG = "uz"
        assert i18n.t("nav.apps") == "Ilovalar" and i18n.t("apps.all", n=3) == "Hammasini tanlash (3)"
    finally:
        i18n.LANG = "ru"


def russian_strings(name):
    with open(os.path.join(ROOT, name), encoding="utf-8") as f:
        kinds = (tokenize.STRING, getattr(tokenize, "FSTRING_MIDDLE", tokenize.STRING))
        return [(tk.start[0], tk.string) for tk in tokenize.generate_tokens(f.readline)
                if tk.type in kinds and CYR.search(tk.string)]


def test_no_hardcoded_text():
    assert russian_strings("app.py") == [(r, '"х"') for r, s in russian_strings("app.py") if s == '"х"']  # keyboard input
    for name in ("adbcore.py", "tools.py", "common.py", "ui_console.py", "ui_files.py", "ui_procs.py", "ui_settings.py",
                 "main_qt.py", *sorted(f"qtui/{f}" for f in os.listdir(os.path.join(ROOT, "qtui")) if f.endswith(".py"))):
        assert russian_strings(name) == [(r, s) for r, s in russian_strings(name) if s == '"х"'], name
    src = open(os.path.join(ROOT, "updater.py"), encoding="utf-8").read().splitlines()
    start = next(i for i, l in enumerate(src, 1) if l.startswith("WHATS_NEW = {"))
    end = next(i for i, l in enumerate(src, 1) if i > start and l == "}")
    assert all(start < r < end for r, _ in russian_strings("updater.py"))  # only the "What's new" texts
