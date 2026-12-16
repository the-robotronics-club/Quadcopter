#!/usr/bin/env python3
"""AEROXMD single-file compiler: website.html + css/*.css + js/*.js -> index.html.

Usage:
    python3 build.py                    # website.html -> index.html
    python3 build.py [src] [out]

Inlines every local <link rel="stylesheet" href="css/..."> and <script src="js/..."> in page order.
Google Fonts <link>s are left external on purpose (never inlined).
Never edit index.html directly -- it is generated output.
"""
import re
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent
LINK = re.compile(r'<link\b[^>]*href=["\'](?:\./)?(css/[^"\']+\.css)["\'][^>]*>', re.IGNORECASE)
SCRIPT = re.compile(r'<script\b[^>]*src=["\'](?:\./)?(js/[^"\']+\.js)["\'][^>]*>\s*</script>', re.IGNORECASE)


def main(args):
    src = Path(args[0]) if len(args) > 0 else BASE / "website.html"
    out = Path(args[1]) if len(args) > 1 else BASE / "index.html"
    if not src.is_file():
        sys.exit(f"build.py: missing source file: {src}")
    if out.resolve() == src.resolve():
        sys.exit("build.py: output would overwrite the source -- refusing.")
    used = []

    def inline(tag):
        def put(match):
            path = BASE / match.group(1)
            if not path.is_file():
                sys.exit(f"build.py: missing source file: {path}")
            text = path.read_text(encoding="utf-8")
            if f"</{tag}" in text:
                sys.exit(f"build.py: {path.name} contains literal '</{tag}' -- refusing (would break inline block).")
            used.append(match.group(1))
            return f"<{tag}>\n{text}\n</{tag}>"
        return put

    html = src.read_text(encoding="utf-8")
    for pattern, tag in ((LINK, "style"), (SCRIPT, "script")):
        if not pattern.search(html):
            sys.exit(f"build.py: no local {tag} files found in {src.name}.")
        html = pattern.sub(inline(tag), html)
    out.write_text(html, encoding="utf-8")
    print(f"OK: {src.name} + {' + '.join(used)} -> {out.name} ({out.stat().st_size} bytes)")


if __name__ == "__main__":
    main(sys.argv[1:])
