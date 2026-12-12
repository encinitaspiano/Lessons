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
    # kept away from the red / purple / green used for the three right-hand voices
    "C": ("#2F6DB5", "#DCE8F7", "#1F4F8A"),   # blue
    "D": ("#D9730D", "#FCE8D2", "#8A4705"),   # orange
    "E": ("#0E8A8A", "#D5F0F0", "#085C5C"),   # teal
    "F": ("#C2338B", "#F8DDEE", "#851F5E"),   # pink
    "G": ("#8A5A2B", "#EFE2D3", "#5C3A18"),   # brown
    "A": ("#3F4A6B", "#DFE2EC", "#2A3250"),   # navy
    "B": ("#5A5A55", "#E6E5E0", "#3A3A36"),
}
BLOCK_H = 32
BAR_GAP = 9
TS_W = 13   # room for a stacked time signature


def sig_count(bars):
    """How many time signatures a row shows: one at the start, one at every change."""
    n, meter = 0, None
    for b in bars:
        if bar_beats(b) != meter: n += 1; meter = bar_beats(b)
    return n


def fit_bw(rows, width, cap):
    """Widest beat block (up to cap) that lets every row fit in width."""
    return min([cap] + [(width - BAR_GAP * (len(r) - 1) - TS_W * sig_count(r)) / sum(bar_beats(b) for b in r) for r in rows])


def time_sig(c, x, top, beats, h=None):
    """Stacked time signature, as in sheet music: beats over 4."""
    h = h or BLOCK_H
    c.setFont("DVB", 12.5); c.setFillColor(INK)
    c.drawCentredString(x + TS_W / 2 - 1, top - h / 2 + 2.5, str(beats))
    c.drawCentredString(x + TS_W / 2 - 1, top - h / 2 - 10.5, "4")


SPARE_COLORS = [("#5A5A55", "#E6E5E0", "#3A3A36"), ("#A0522D", "#F3E1D8", "#6B351C"), ("#4E7A8C", "#DCE9EE", "#33525E")]
ROOT_OVERRIDE = {}


def root_of(ch):
    i = 1
    while i < len(ch) and ch[i] in "b#": i += 1
    return ch[:i]


def assign_colors(chords):
    """One color per chord root. Roots that share a letter (F and F#) must not share a color:
    the first one seen keeps the letter's color and the others take a spare."""
    ROOT_OVERRIDE.clear()
    seen = {}; spare = [c for c in SPARE_COLORS]
    if any(root_of(c)[0] == "B" for c in chords): spare = spare[1:]   # gray already belongs to B
    for ch in chords:
        r = root_of(ch)
        if r in ROOT_OVERRIDE or seen.get(r[0]) == r: continue
        if r[0] not in seen: seen[r[0]] = r
        elif spare: ROOT_OVERRIDE[r] = spare.pop(0)


def colors(ch):
    r = root_of(ch)
    s, t, d = ROOT_OVERRIDE.get(r) or ROOT_COLORS.get(r[0], ROOT_COLORS["B"])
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
    top = y - 13  # block top (room above for the bar number)
    meter = None
    for bar, num in zip(bars, numbers):
        beats = bar_beats(bar)
        if beats != meter:   # time signature at the start of the row and at every change
            time_sig(c, x, top, beats); x += TS_W; meter = beats
        if num is not None:
            c.setFont("DVB", 7.5); c.setFillColor(MUTED); c.drawString(x + 1, y - 9, str(num))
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
                    while c.stringWidth(ch, "DVB", fs) > w - 2 and fs > 4: fs -= 0.3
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
KIND = {}   # section labels stay neutral: color only ever means a chord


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
        time_sig(c, x3, y + 2, m, 18)
        lab = f"this bar has {METER_WORDS.get(m, str(m) + ' beats')}"
        c.setFont("DV", 8.5); c.setFillColor(INK); c.drawString(x3 + TS_W + 4, y - 11, lab)
        x3 += TS_W + 4 + c.stringWidth(lab, "DV", 8.5) + 14


def build_beat_map(cfg, out):
    W, H = letter; M = 40
    c = canvas.Canvas(out, pagesize=letter)
    c.setTitle(cfg["title"]); c.setAuthor("Rod Contreras Piano Studio")
    bw = fit_bw([[b["segs"] for b in r] for p in cfg["parts"] for r in p["rows"]], W - 2 * M, 26)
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
            c.setFont("DV", 9.5 if c.stringWidth(cfg["subtitle"], "DV", 9.5) < W - 2 * M else 8); c.setFillColor(MUTED); c.drawString(M, y - 16, cfg["subtitle"])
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
        from reportlab.lib.utils import simpleSplit
        c.setFont("DV", 8.5); c.setFillColor(MUTED)
        for k, ln in enumerate(simpleSplit(cfg["footnote"], "DV", 8.5, W - 2 * M)): c.drawString(M, y - 4 - 11 * k, ln)
    footer(); c.save()


def song_chords(cfg):
    return [ch for row in cfg["song_map"] for bar in row["bars"] for ch, _ in bar]


def from_song(cfg):
    """Turn a full-song workbook file (song.json) into a beat map, so both always agree."""
    assign_colors(song_chords(cfg))
    parts, n = [], 1
    for part in cfg["full_song"]:
        rows = []
        for i in part["rows"]:
            row = []
            for bar in cfg["song_map"][i]["bars"]:
                row.append({"n": n, "segs": bar}); n += 1
            rows.append(row)
        parts.append({"name": part["label"], "rows": rows})
    return {"title": cfg["song"] + " · Complete Beat Map", "subtitle": cfg.get("beat_map_subtitle", ""),
            "footnote": cfg.get("beat_map_footnote", ""), "parts": parts}


if __name__ == "__main__":
    cfg = json.load(open(sys.argv[1]))
    build_beat_map(from_song(cfg) if "full_song" in cfg else cfg, sys.argv[2])
