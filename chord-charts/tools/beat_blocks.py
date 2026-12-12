#!/usr/bin/env python3
"""Beat blocks: draw a song's chords as one block per beat (Moises-style).

A colored block with the chord name = the chord changes on this beat.
A light block of the same color = keep holding that chord.
The number in every block is the count. Beat 1 of each bar is bold.

Usage (standalone beat map): beat_blocks.py BEATMAP.json OUT.pdf
"""
import json, sys
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.colors import HexColor, white

pdfmetrics.registerFont(TTFont("DV", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"))
pdfmetrics.registerFont(TTFont("DVB", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"))
INK = HexColor("#2C2C2A"); MUTED = HexColor("#7A7972"); LINE = HexColor("#C9C7BE"); FAINT = HexColor("#E4E2DA")
ODD = HexColor("#B3261E")

# One color per chord root, the same everywhere (strong, tint, text-on-tint)
ROOT_COLORS = {
    "C": ("#2F6DB5", "#DCE8F7", "#1F4F8A"),
    "D": ("#C27A00", "#FBEBCF", "#7A4D00"),
    "E": ("#2E8B3E", "#DDF1E1", "#1D5E28"),
    "F": ("#6A3FB5", "#E8E0F7", "#4A2A85"),
    "G": ("#C62828", "#F9DEDE", "#8E1B1B"),
    "A": ("#0E8A8A", "#D5F0F0", "#085C5C"),
    "B": ("#5A5A55", "#E6E5E0", "#3A3A36"),
}
BLOCK_H = 32
BAR_GAP = 9


def colors(ch):
    s, t, d = ROOT_COLORS.get(ch[0], ROOT_COLORS["B"])
    return HexColor(s), HexColor(t), HexColor(d)


def bar_beats(bar):
    return sum(b for _, b in bar)


def row_width(bars, bw):
    return sum(bar_beats(b) for b in bars) * bw + BAR_GAP * (len(bars) - 1)


def draw_row(c, x, y, bars, bw, prev=None, numbers=None, mode="answer"):
    """Draw one row of bars with its top edge at y. bars: list of [[chord, beats], ...].
    Each bar starts with a thick marker and has its number above, one block per beat.
    mode "answer" fills chords in; mode "blank" leaves every block empty for students.
    Returns the last chord (so the next row knows what is being held)."""
    numbers = numbers or [None] * len(bars)
    top = y - 13  # block top (room above for bar number and meter)
    for bar, num in zip(bars, numbers):
        beats = bar_beats(bar)
        if num is not None:
            c.setFont("DVB", 7.5); c.setFillColor(MUTED); c.drawString(x + 1, y - 9, str(num))
        if beats != 4:
            lab = f"{beats}/4"
            c.setFillColor(ODD); c.roundRect(x + beats * bw - 24, y - 11, 22, 10, 3, fill=1, stroke=0)
            c.setFont("DVB", 7); c.setFillColor(white); c.drawCentredString(x + beats * bw - 13, y - 8.6, lab)
        # thick marker at the start of the bar
        c.setFillColor(INK); c.roundRect(x - 1.5, top - BLOCK_H, 3, BLOCK_H, 1.2, fill=1, stroke=0)
        k = 0
        for ch, b in bar:
            strong, tint, dark = colors(ch)
            for j in range(b):
                bx = x + k * bw + (3.2 if k == 0 else 1.2); w = bw - (4.4 if k == 0 else 2.4)
                change = (j == 0 and ch != prev)
                if mode == "blank":
                    c.setFillColor(white); c.setStrokeColor(LINE); c.setLineWidth(0.8)
                    c.roundRect(bx, top - BLOCK_H, w, BLOCK_H, 4, fill=1, stroke=1)
                    num_col = MUTED
                elif change:
                    c.setFillColor(strong); c.roundRect(bx, top - BLOCK_H, w, BLOCK_H, 4, fill=1, stroke=0)
                    num_col = white
                else:
                    c.setFillColor(tint); c.roundRect(bx, top - BLOCK_H, w, BLOCK_H, 4, fill=1, stroke=0)
                    num_col = dark
                if mode != "blank" and (change or k == 0):
                    # chord name: bold white on a change, dimmed at a bar start while holding
                    fs = min(12, BLOCK_H * 0.36)
                    while c.stringWidth(ch, "DVB", fs) > w - 3: fs -= 0.4
                    c.setFont("DVB", fs); c.setFillColor(white if change else dark)
                    if not change: c.setFillAlpha(0.45)
                    c.drawCentredString(bx + w / 2, top - BLOCK_H * 0.46, ch)
                    c.setFillAlpha(1)
                cnt = str(k + 1)
                c.setFont("DVB" if k == 0 else "DV", 8.5 if k == 0 else 7.5); c.setFillColor(num_col)
                c.drawCentredString(bx + w / 2, top - BLOCK_H + 4.5, cnt)
                k += 1
            prev = ch
        x += beats * bw + BAR_GAP
    return prev


ROW_H = 13 + BLOCK_H + 10
KIND = {"verse": HexColor("#2E6B3A"), "chorus": HexColor("#6A3FB5"), "break": HexColor("#6B6A64")}


METER_WORDS = {1: "one beat", 2: "two beats", 3: "three beats", 5: "five beats", 6: "six beats"}


def odd_meters(rows):
    """Sorted list of the bar lengths (in beats) that are not 4. rows: lists of bars."""
    return sorted({bar_beats(b) for r in rows for b in r if bar_beats(b) != 4})


def legend(c, x, y, bw, meters=()):
    """A small key: one change block, one held block, and a badge for each bar length
    that really occurs in the song (nothing is shown if every bar is 4/4)."""
    s, t, d = colors("C")
    c.setFillColor(s); c.roundRect(x, y - 16, bw, 18, 3, fill=1, stroke=0)
    c.setFont("DVB", 9); c.setFillColor(white); c.drawCentredString(x + bw / 2, y - 10.5, "C")
    c.setFont("DV", 8.5); c.setFillColor(INK); c.drawString(x + bw + 6, y - 11, "chord changes on this beat")
    x2 = x + bw + 136
    c.setFillColor(t); c.roundRect(x2, y - 16, bw, 18, 3, fill=1, stroke=0)
    c.setFont("DV", 8.5); c.setFillColor(INK); c.drawString(x2 + bw + 6, y - 11, "keep holding")
    x3 = x2 + bw + 76
    for m in meters:
        c.setFillColor(ODD); c.roundRect(x3, y - 12, 22, 10, 3, fill=1, stroke=0)
        c.setFont("DVB", 7); c.setFillColor(white); c.drawCentredString(x3 + 11, y - 9.6, f"{m}/4")
        lab = f"this bar has {METER_WORDS.get(m, str(m) + ' beats')}"
        c.setFont("DV", 8.5); c.setFillColor(INK); c.drawString(x3 + 27, y - 11, lab)
        x3 += 27 + c.stringWidth(lab, "DV", 8.5) + 12


def build_beat_map(cfg, out):
    W, H = letter; M = 40
    c = canvas.Canvas(out, pagesize=letter)
    c.setTitle(cfg["title"]); c.setAuthor("Rod Contreras Piano Studio")
    maxb = max(sum(bar_beats(b["segs"]) for b in r) + 0 for p in cfg["parts"] for r in p["rows"])
    maxn = max(len(r) for p in cfg["parts"] for r in p["rows"])
    bw = min(26, (W - 2 * M - BAR_GAP * (maxn - 1)) / maxb)
    page = [1]

    def footer():
        c.setStrokeColor(FAINT); c.setLineWidth(0.6); c.line(M, 36, W - M, 36)
        c.setFont("DV", 8); c.setFillColor(MUTED)
        c.drawCentredString(W / 2, 24, "© 2026 Rod Contreras Piano Studio · All rights reserved")
        c.drawCentredString(W / 2, 13, "For more info visit www.encinitaspiano.com")
        c.drawRightString(W - M, 24, f"page {page[0]}")

    def new_page(first):
        y = H - 46
        if first:
            c.setFont("DVB", 20); c.setFillColor(INK); c.drawString(M, y, cfg["title"])
            c.setFont("DV", 9.5); c.setFillColor(MUTED); c.drawString(M, y - 16, cfg["subtitle"])
            legend(c, M, y - 30, bw, odd_meters([[b["segs"] for b in r] for p in cfg["parts"] for r in p["rows"]])); return y - 62
        c.setFont("DVB", 12); c.setFillColor(INK); c.drawString(M, y, cfg["title"] + " (continued)")
        return y - 24

    y = new_page(True); prev = None
    for part in cfg["parts"]:
        need = 20 + ROW_H * len(part["rows"])
        if y - need < 50:
            footer(); c.showPage(); page[0] += 1; y = new_page(False)
        col = KIND.get(part.get("kind"), INK)
        c.setFillColor(col); c.roundRect(M, y - 15, c.stringWidth(part["name"], "DVB", 10) + 16, 16, 4, fill=1, stroke=0)
        c.setFont("DVB", 10); c.setFillColor(white); c.drawString(M + 8, y - 11, part["name"])
        y -= 20
        for r in part["rows"]:
            prev = draw_row(c, M, y, [b["segs"] for b in r], bw, prev, [b["n"] for b in r])
            y -= ROW_H
        y -= 4
    if cfg.get("footnote"):
        c.setFont("DV", 8.5); c.setFillColor(MUTED); c.drawString(M, y - 4, cfg["footnote"])
    footer(); c.save()


if __name__ == "__main__":
    build_beat_map(json.load(open(sys.argv[1])), sys.argv[2])
