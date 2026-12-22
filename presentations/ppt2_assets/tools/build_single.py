#!/usr/bin/env python3
"""
Build one self-contained HTML file from presentations/ppt2.html, to send to
the organisers. Every stylesheet, script, font and image under ppt2_assets/
is inlined, so the file opens offline on its own.

By default the shared copy leaves out what is only for the team:
  - the internal checklist slide (class "internal"),
  - speaker notes (<aside class="notes">),
  - HTML comments (editing instructions).
Image placeholders whose file does not exist yet stay as placeholders.

Usage:
  python3 presentations/ppt2_assets/tools/build_single.py [-o OUT] [--keep-notes] [--keep-internal]
Default output: presentations/AeroXMD_N2621827_AirMouse_Review2.html
"""

import argparse
import base64
import mimetypes
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.dirname(HERE)                      # presentations/ppt2_assets
PRES = os.path.dirname(ASSETS)                      # presentations
SOURCE = os.path.join(PRES, 'ppt2.html')
DEFAULT_OUT = os.path.join(PRES, 'AeroXMD_N2621827_AirMouse_Review2.html')

MIME = {'.woff2': 'font/woff2', '.png': 'image/png', '.jpg': 'image/jpeg',
        '.jpeg': 'image/jpeg', '.webp': 'image/webp', '.svg': 'image/svg+xml'}


def data_uri(path):
    ext = os.path.splitext(path)[1].lower()
    mime = MIME.get(ext) or mimetypes.guess_type(path)[0] or 'application/octet-stream'
    with open(path, 'rb') as f:
        return f'data:{mime};base64,{base64.b64encode(f.read()).decode("ascii")}'


def read(path):
    with open(path, encoding='utf-8') as f:
        return f.read()


def inline_css(href):
    path = os.path.join(PRES, href)
    css = read(path)

    def url(m):
        ref = m.group(2)
        if ref.startswith(('data:', 'http:', 'https:', '#')):
            return m.group(0)
        return f"url('{data_uri(os.path.normpath(os.path.join(os.path.dirname(path), ref)))}')"
    css = re.sub(r"url\((['\"]?)([^'\")]+)\1\)", url, css)
    return f'<style>/* {href} */\n{css}\n</style>'


def inline_js(src):
    js = read(os.path.join(PRES, src))
    js = js.replace('</script', '<\\/script')        # never close the inline element early
    return f'<script>/* {src} */\n{js}\n</script>'


def drop_sections(html, cls):
    """Remove every <section ...class="... cls ..."> ... </section> (sections are not nested).
    Backup slides (class "backup", e.g. the detailed wiring) stay: they are hidden behind I but fit to show."""
    out, pos = [], 0
    for m in re.finditer(r'<section\b[^>]*\bclass="([^"]*)"[^>]*>', html):
        if m.start() < pos or cls not in m.group(1).split() or 'backup' in m.group(1).split():
            continue
        end = html.index('</section>', m.end()) + len('</section>')
        out.append(html[pos:m.start()])
        pos = end
    out.append(html[pos:])
    return ''.join(out)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('-o', '--out', default=DEFAULT_OUT)
    ap.add_argument('--keep-notes', action='store_true', help='keep speaker notes (N panel)')
    ap.add_argument('--keep-internal', action='store_true', help='keep the internal checklist slide')
    args = ap.parse_args()

    html = read(SOURCE)
    html = re.sub(r'<!--[\s\S]*?-->\n?', '', html)
    if not args.keep_internal:
        html = drop_sections(html, 'internal')
    if not args.keep_notes:
        html = re.sub(r'\s*<aside class="notes">[\s\S]*?</aside>', '', html)

    # images: inline the ones that exist; a missing placeholder image is left out
    missing = []

    def img(m):
        tag, src = m.group(0), m.group(1)
        path = os.path.join(PRES, src)
        if os.path.isfile(path):
            return tag.replace(f'src="{src}"', f'src="{data_uri(path)}"')
        if 'onerror="this.remove()"' in tag:
            missing.append(src)
            return ''
        sys.exit(f'error: image not found: {src}')
    html = re.sub(r'<img\b[^>]*\bsrc="(ppt2_assets/[^"]+)"[^>]*>', img, html)

    # video: inline the file and its poster (the deck stays one self-contained file)
    def media(m):
        path = os.path.join(PRES, m.group(2))
        if not os.path.isfile(path):
            sys.exit(f'error: media not found: {m.group(2)}')
        return f'{m.group(1)}="{data_uri(path)}"'
    html = re.sub(r'<video\b[^>]*>', lambda t: re.sub(r'\b(src|poster)="(ppt2_assets/[^"]+)"', media, t.group(0)), html)

    html = re.sub(r'<link rel="stylesheet" href="(ppt2_assets/[^"]+)">', lambda m: inline_css(m.group(1)), html)
    html = re.sub(r'<script src="(ppt2_assets/[^"]+)"></script>', lambda m: inline_js(m.group(1)), html)

    left = re.findall(r'(?:href|src|poster)="ppt2_assets/[^"]*"', html)
    if left:
        sys.exit(f'error: references not inlined: {left[:5]}')

    with open(args.out, 'w', encoding='utf-8') as f:
        f.write(html)
    slides = len(re.findall(r'<section class="slide\b', html))
    print(f'wrote {os.path.relpath(args.out, os.getcwd())}: {os.path.getsize(args.out) / 1e6:.2f} MB, {slides} slides'
          f'{", notes kept" if args.keep_notes else ""}{", internal slide kept" if args.keep_internal else ""}')
    for src in missing:
        print(f'  placeholder kept (file not found): {src}')
    confirm = re.findall(r'class="tag confirm">([^<]*)<', html)
    if confirm:
        print(f'  note: {len(confirm)} CONFIRM-style tag(s) still visible: {", ".join(sorted(set(confirm)))}')


if __name__ == '__main__':
    main()
