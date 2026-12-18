"""QA-5: broken-link check over a locally built site. Usage: python tests/check_links.py public"""
import re
import sys
from pathlib import Path

root = Path(sys.argv[1] if len(sys.argv) > 1 else "public")
files = {"/" + str(p.relative_to(root)).replace("index.html", "") for p in root.rglob("*") if p.is_file()}
files |= {f for f in list(files)}
bad = {}
for p in root.rglob("*.html"):
    html = p.read_text(encoding="utf-8")
    for href in re.findall(r'(?:href|src)="(/[^"#?]*)', html):
        if href not in files and href.rstrip("/") + "/" not in files:
            bad.setdefault(href, str(p.relative_to(root)))
    # simple validity checks
    assert html.count("<h1") == 1, f"{p}: expected one h1"
    assert "<title>" in html and 'lang="en"' in html, p
print(f"checked {sum(1 for _ in root.rglob('*.html'))} pages; broken links: {len(bad)}")
for k, v in list(bad.items())[:20]:
    print("  ", k, "on", v)
sys.exit(1 if bad else 0)
