#!/usr/bin/env python3
"""Small WebP copies of assets/gallery for the film strip. Needs Pillow.

Run after adding photos. Photos without a copy still show, just slower.
"""
from pathlib import Path

from PIL import Image, ImageOps

SRC = Path(__file__).resolve().parent.parent / "assets" / "gallery"
OUT = SRC / "thumbs"
OUT.mkdir(exist_ok=True)
for path in sorted(SRC.iterdir()):
    if path.suffix.lower() not in {".jpg", ".jpeg", ".png", ".webp", ".avif"}:
        continue
    out = OUT / (path.stem + ".webp")
    if not out.exists():
        img = ImageOps.exif_transpose(Image.open(path)).convert("RGB")
        img.thumbnail((1100, 900))
        img.save(out, quality=78)
        print(out.name, img.size)
