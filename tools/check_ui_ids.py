# -*- coding: utf-8 -*-
"""Weryfikuje kontrakt ID miedzy index.html a app.js w AC Mirror."""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
UI = ROOT / "app" / "src" / "main" / "assets" / "ui"
ID_ATTR = re.compile(r"""id=["']([A-Za-z0-9_-]+)["']""")


def main() -> int:
    html = (UI / "index.html").read_text("utf-8")
    js = (UI / "app.js").read_text("utf-8")
    html_ids = set(ID_ATTR.findall(html))
    used = set(re.findall(r"""\$\(\s*['"]([A-Za-z0-9_-]+)['"]\s*\)""", js))
    missing = sorted(used - html_ids)
    unbalanced = {}
    for tag in ("div", "section", "header", "nav", "main", "select"):
        opens = len(re.findall(r"<%s\b" % tag, html, re.IGNORECASE))
        closes = len(re.findall(r"</%s>" % tag, html, re.IGNORECASE))
        if opens != closes:
            unbalanced[tag] = (opens, closes)
    print(f"ID w index.html     : {len(html_ids)}")
    print(f"ID uzyte w app.js   : {len(used)}")
    print(f"Brakujace ID        : {missing or 'BRAK'}")
    print(f"Niezbalansowane tagi: {unbalanced or 'BRAK'}")
    return 1 if (missing or unbalanced) else 0


if __name__ == "__main__":
    sys.exit(main())
