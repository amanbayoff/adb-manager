"""Write the CHANGELOG.md section for tag vX.Y.Z to notes.md; fail if it is missing."""
import re, sys

v = sys.argv[1].lstrip("vV")
m = re.search(r"^## \[" + re.escape(v) + r"\][^\n]*\n(.*?)(?=^## \[|\Z)",
              open("CHANGELOG.md", encoding="utf-8").read(), re.S | re.M)
if not m or not m.group(1).strip():
    sys.exit("CHANGELOG.md: no section for " + v)
open("notes.md", "w", encoding="utf-8").write(m.group(1).strip() + "\n")
