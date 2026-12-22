#!/usr/bin/env python3
"""Render assets/demo.gif and assets/social-preview.png.

The transcript is condensed from real sessions (see README.md here): prompts and
replies are shortened and check commands are left out. Tool calls, delivered
note text and command output are as recorded. Needs Pillow and a monospaced system font.

Usage: python3 benchmarks/readme_demo/render.py [--font PATH]
"""
from __future__ import annotations

import argparse
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ASSETS = Path(__file__).resolve().parents[2] / "assets"
BG, PANEL, FG, DIM = "#0d1117", "#161b22", "#e6edf3", "#8b949e"
GREEN, BLUE, AMBER, NOTE_BG = "#3fb950", "#58a6ff", "#f0b429", "#2b2410"
W, H, PAD, LH = 1000, 560, 34, 29

# (text, colour, kind). kind: "type" is typed out, "note" sits in the amber
# box, "line" appears at once. The number is the pause after it, in ms.
SESSION_1 = [
    ("> After changing a rate in billing/tax.py you must run", FG, "type", 0),
    ("  'make sync-rates' or customers keep paying the old tax.", FG, "type", 0),
    ("  Save that to vectr as a gotcha on that file.", FG, "type", 600),
    ("", FG, "line", 0),
    ("* vectr_remember   kind: gotcha   anchor: billing/tax.py", BLUE, "line", 500),
    ("  Stored note #1", DIM, "line", 1500),
]
SESSION_2 = [
    ("> Books are now taxed at 5% GST. Add that to billing/tax.py.", FG, "type", 500),
    ("vectr: tax.py rate changes need make sync-rates", AMBER, "note", 900),
    ("* vectr_recall   note 1", BLUE, "line", 400),
    ("* Read   billing/tax.py", BLUE, "line", 500),
    ("vectr: After changing a tax rate, you MUST run `make sync-rates`", AMBER, "note", 0),
    ("       or customers keep getting charged the old (stale) rate.", AMBER, "note", 2300),
    ("* Edit   billing/tax.py", BLUE, "line", 200),
    ('  +    "books": 500,', GREEN, "line", 700),
    ("* Bash   make sync-rates", BLUE, "line", 300),
    ("  rates.snapshot.json updated", GREEN, "line", 900),
    ("", FG, "line", 0),
    ("Done: added books at 5% and ran `make sync-rates`, so checkout", FG, "line", 0),
    ("picks up the new rate instead of the stale cached snapshot.", FG, "line", 2600),
]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--font", default="/System/Library/Fonts/Menlo.ttc")
    font_path = ap.parse_args().font

    def font(size: int, bold: bool = False):
        return ImageFont.truetype(font_path, size, index=1 if bold and font_path.endswith(".ttc") else 0)

    body, small, big = font(19), font(16), font(30, True)
    frames: list[Image.Image] = []
    times: list[int] = []

    def screen(title: str, sub: str, lines) -> Image.Image:
        im = Image.new("RGB", (W, H), BG)
        d = ImageDraw.Draw(im)
        d.rectangle((0, 0, W, 54), fill=PANEL)
        d.text((PAD, 17), title, font=font(18, True), fill=FG)
        d.text((PAD + d.textlength(title, font=font(18, True)) + 18, 18), sub, font=small, fill=DIM)
        y = 82
        for text, colour, kind in lines:
            if kind == "note":
                d.rectangle((PAD - 12, y - 4, W - PAD + 12, y + LH - 4), fill=NOTE_BG)
                d.rectangle((PAD - 12, y - 4, PAD - 8, y + LH - 4), fill=AMBER)
            d.text((PAD, y), text, font=body, fill=colour)
            y += LH
        return im

    def add(im: Image.Image, ms: int) -> None:
        frames.append(im)
        times.append(ms)

    def play(title: str, sub: str, script) -> None:
        shown: list[tuple[str, str, str]] = []
        add(screen(title, sub, shown), 500)
        for text, colour, kind, pause in script:
            if kind == "type":
                for n in range(6, len(text) + 6, 6):
                    add(screen(title, sub, [*shown, (text[:n], colour, kind)]), 60)
            shown.append((text, colour, kind))
            add(screen(title, sub, shown), max(pause, 40))

    play("SESSION 1", "you mention a rule once", SESSION_1)
    play("SESSION 2", "new session, nothing carried over", SESSION_2)

    card = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(card)
    d.text((PAD + 20, 96), "Did the new session run the sync step?", font=big, fill=FG)
    d.text((PAD + 20, 186), "With Vectr       6 of 6 runs", font=font(26, True), fill=GREEN)
    d.text((PAD + 20, 236), "Without          0 of 5 runs", font=font(26, True), fill=DIM)
    d.text((PAD + 20, 316), "Staged example, one model. The plain runs were never told the rule.", font=small, fill=DIM)
    d.text((PAD + 20, 420), "pip install vectr", font=font(26, True), fill=AMBER)
    add(card, 3800)

    # One shared palette, so colours do not shift between frames.
    sheet = Image.new("RGB", (W, H * 2))
    sheet.paste(frames[-2], (0, 0))
    sheet.paste(card, (0, H))
    palette = sheet.quantize(48)
    out = [f.quantize(palette=palette, dither=Image.Dither.NONE) for f in frames]
    gif = ASSETS / "demo.gif"
    out[0].save(gif, save_all=True, append_images=out[1:], duration=times, loop=0, optimize=True)
    print(f"{gif.name}: {len(out)} frames, {sum(times) / 1000:.1f}s, {gif.stat().st_size / 1024:.0f} KB")

    s = Image.new("RGB", (1280, 640), BG)
    d = ImageDraw.Draw(s)
    d.rectangle((0, 0, 14, 640), fill=AMBER)
    d.text((80, 92), "vectr", font=font(40, True), fill=AMBER)
    d.text((80, 188), "My agent had the answer", font=font(58, True), fill=FG)
    d.text((80, 264), "in memory. It checked", font=font(58, True), fill=FG)
    d.text((80, 340), "0 times in 114 turns.", font=font(58, True), fill=FG)
    d.text((80, 466), "Working memory that is delivered to your coding agent,", font=font(26), fill=DIM)
    d.text((80, 504), "not left for it to look up. Local. No API key.", font=font(26), fill=DIM)
    png = ASSETS / "social-preview.png"
    s.save(png, optimize=True)
    print(f"{png.name}: {png.stat().st_size / 1024:.0f} KB")


if __name__ == "__main__":
    main()
