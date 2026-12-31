#!/usr/bin/env python3
"""
render_presentation_plate3.py
Deterministic standalone presentation renderer for `paper/plate3_presentation_neutral.jpg`.

Preserves archived Phase-7 benchmark output `figures/plate3_waney_fore_edges_and_bifolium_codicology.jpg`
(SHA-256: 3106c9b1c2db0d471d58f2bd6d74a11afcdfc73aea8ebbc9ebcdc2966064e299) 100% untouched while
generating the presentation-aligned composite figure from the same SHA-256-pinned Beinecke IIIF
scans (`scans/f30r_1600w.jpg`, `scans/f38r_800w.jpg`, `scans/f53r_800w.jpg`) with an updated
neutral sub-banner describing the external vertical border band on `f38r/v` as consistent with a
scanner/backdrop artifact (superseding the older archived raster phrase).
"""

from __future__ import annotations
import argparse
import hashlib
import io
from pathlib import Path
import sys
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
SCANS = ROOT / "scans"
DEFAULT_OUT = ROOT / "paper" / "plate3_presentation_neutral.jpg"

BANNER_LINES = [
    "Observed Outer-Margin Profiles in Bound-Volume Beinecke IIIF Photographs (f30r, f38r, f53r; Uncalibrated sRGB)",
    "Note: Red boxes include stacked fore-edges of underlying bound text-block leaves (plus underlying f39r and an external",
    "vertical border band on f38r/v consistent with a scanner/backdrop artifact); single-leaf perimeter geometry and",
    "spine-creasing history cannot be established from these photographs alone.",
]


def load_scan(folio: str) -> Image.Image:
    for suffix in ("1600w", "1000w", "800w"):
        p = SCANS / f"f{folio}_{suffix}.jpg"
        if p.is_file():
            return Image.open(p).convert("RGB")
    raise FileNotFoundError(f"Missing pinned IIIF scan for f{folio} in {SCANS}")


def draw_banner(im: Image.Image, lines: list[str]) -> Image.Image:
    w, h = im.size
    bar_h = 26 + 18 * len(lines)
    out = Image.new("RGB", (w, h + bar_h), (24, 28, 36))
    out.paste(im, (0, bar_h))
    d = ImageDraw.Draw(out)
    for idx, tline in enumerate(lines):
        d.text((14, 12 + 18 * idx), tline, fill=(242, 238, 226))
    return out


def render_plate3_bytes() -> bytes:
    f30r = load_scan("30r")
    f38r = load_scan("38r")
    f53r = load_scan("53r")
    ph = 640
    r30 = f30r.resize((int(f30r.width * ph / f30r.height), ph))
    r38 = f38r.resize((int(f38r.width * ph / f38r.height), ph))
    r53 = f53r.resize((int(f53r.width * ph / f53r.height), ph))
    for im_r, x_pct in ((r30, 0.78), (r38, 0.74), (r53, 0.77)):
        dr = ImageDraw.Draw(im_r)
        dr.rectangle(
            [int(x_pct * im_r.width), int(0.05 * ph), im_r.width - 4, int(0.85 * ph)],
            outline=(190, 30, 30),
            width=4,
        )
    row_im = Image.new("RGB", (r30.width + r38.width + r53.width + 24, ph), (18, 20, 26))
    row_im.paste(r30, (0, 0))
    row_im.paste(r38, (r30.width + 12, 0))
    row_im.paste(r53, (r30.width + r38.width + 24, 0))
    plate3 = draw_banner(row_im, BANNER_LINES)
    buf = io.BytesIO()
    plate3.save(buf, format="JPEG", quality=90)
    return buf.getvalue()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Render or verify paper/plate3_presentation_neutral.jpg deterministically.")
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT, help="Output JPEG path.")
    ap.add_argument("--check", action="store_true", help="Verify existing output matches rendered bytes without modifying disk.")
    args = ap.parse_args(argv)

    rendered = render_plate3_bytes()
    rendered_sha = hashlib.sha256(rendered).hexdigest()

    if args.check:
        if not args.out.is_file():
            print(f"[render_presentation_plate3] FAIL: Missing expected file {args.out}", file=sys.stderr)
            return 1
        disk = args.out.read_bytes()
        disk_sha = hashlib.sha256(disk).hexdigest()
        if disk != rendered:
            print(
                f"[render_presentation_plate3] FAIL: SHA-256 mismatch on {args.out} (disk={disk_sha} != rendered={rendered_sha})",
                file=sys.stderr,
            )
            return 1
        print(f"[render_presentation_plate3] PASS: {args.out} ({len(disk)} bytes, sha256={disk_sha}) verified deterministic.")
        return 0

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_bytes(rendered)
    print(f"[render_presentation_plate3] Wrote {args.out} ({len(rendered)} bytes, sha256={rendered_sha})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
