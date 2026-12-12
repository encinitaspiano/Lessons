#!/usr/bin/env python3
"""Section pages and 7th-chord pages for the full-song Chord Journey workbook.

Rod's rules for 7th chords:
  1. An extra step shows the triad getting its 7th added.
  2. Inversion runs for 7th chords go through all four positions before coming back down.
  3. In voice leading, a chord with a 7th is played as root in the left hand and only the
     upper notes in the right hand (3rd, 5th, 7th; or just 3rd and 7th). Triads stay three notes.

`B` is the chord-journey-workbook skill's build_workbook module (Note, Key, LilyPond helpers).
"""
import os, subprocess
from itertools import combinations
from reportlab.lib.pagesizes import letter
from reportlab.lib.colors import HexColor, white
from reportlab.lib.utils import ImageReader, simpleSplit

W, H = letter
X0 = 54
INK = HexColor("#2C2C2A"); MUTED = HexColor("#7A7972"); LINE = HexColor("#C9C7BE")
FAINT = HexColor("#E4E2DA"); EMPTY = HexColor("#FAF9F6"); ACCENT = HexColor("#6A3FB5")
NEU_F = HexColor("#F1EFE8"); NEU_S = HexColor("#6B6A64")
GOLD = "#C99700"
# voice slots, bottom to top: (stroke, fill, text, word)
VOICES = [("#C62828", "#FDECEC", "#8E1B1B", "red", "Bottom"),
          ("#6A3FB5", "#F0EAFB", "#4A2A85", "purple", "Middle"),
          ("#2E8B3E", "#E7F5EA", "#1D5E28", "green", "Top")]
IV = {0: "S", 1: "H", 2: "W", 3: "m3", 4: "M3", 5: "P4", 6: "TT", 7: "P5", 8: "m6", 9: "M6", 10: "m7", 11: "M7", 12: "P8"}
SEV = {"maj7": ("", 11), "m7b5": ("dim", 10), "dim7": ("dim", 9), "m7": ("m", 10), "7": ("", 10)}
SEV_WORD = {("maj", 10): "dominant 7th", ("min", 10): "minor 7th", ("maj", 11): "major 7th",
            ("dim", 10): "half-diminished 7th", ("dim", 9): "diminished 7th"}
QUAL_WORD = {"maj": "major", "min": "minor", "dim": "diminished", "aug": "augmented"}
ORD = ["1st", "2nd", "3rd", "4th", "5th", "6th", "7th"]
TONE_LABEL = ["root", "3rd", "5th", "7th"]


def split7(sym):
    """'Dm7' -> ('Dm', 10); 'G7' -> ('G', 10); 'Cmaj7' -> ('C', 11); 'F' -> ('F', None)."""
    for suf, (tri, semi) in SEV.items():
        if sym.endswith(suf):
            return sym[:-len(suf)] + tri, semi
    return sym, None


def is7(sym):
    return split7(sym)[1] is not None


def nice(sym):
    def one(s):
        return s[0] + s[1:].replace("b", "♭", 1).replace("#", "♯", 1) if len(s) > 1 and s[1] in "b#" else s
    return "/".join(one(x) for x in sym.split("/"))


def analyse(B, key, item):
    """Everything the pages need to know about one chord of a progression."""
    sym = item["chord"]; tri, semi = split7(sym.split("/")[0])
    root, q = B.parse_chord(tri)
    tones = B.chord_tones(root, q)
    if semi is not None:
        tones = tones + [B.spell(B.LET.index(root.letter) + 6, (root.pc + semi) % 12)]
    deg = key.degree_of(root.pc)
    roman = item.get("roman") or ((key.roman(deg, q) if deg is not None else "?") + ("" if semi is None else ("maj7" if semi == 11 else "7")))
    rh = sorted([B.Note.parse(n) for n in item["rh"]], key=lambda n: n.midi)
    pcs = [B.Note(t[0], t[1], 4).pc for t in tones]
    for n in rh:
        assert n.pc in pcs, f"{item['rh']} has a note outside {sym}"
    return dict(sym=sym, name=nice(sym), root=root, q=q, sev=semi, tones=tones, deg=deg, roman=roman,
                slash=("/" in sym), in_key=all(p in key.pcs for p in pcs),
                rh=rh, fingers=item["rh_fingers"], lh=B.Note.parse(item["lh"]), lh_finger=item.get("lh_finger", 1),
                tone_of=[pcs.index(n.pc) for n in rh],
                quality=(SEV_WORD.get((q, semi), "7th") if semi is not None else QUAL_WORD[q]))


def root_stack(B, ch, mid):
    """Root-position stack (3 or 4 notes) whose middle is nearest to midi pitch `mid`."""
    best = None
    for o in range(2, 7):
        r = B.Note(ch["tones"][0][0], ch["tones"][0][1], o)
        st = [r] + [B.Note(t[0], t[1], (r.dn + step) // 7) for step, t in zip((2, 4, 6), ch["tones"][1:])]
        cen = sum(n.midi for n in st) / len(st)
        if best is None or abs(cen - mid) < best[0]: best = (abs(cen - mid), st)
    return best[1]


def assign_slots(chords):
    """Give every right-hand note a voice slot (0 bottom, 1 middle, 2 top). Triads fill all
    three. A two-note 7th-chord shell takes the two slots that move the least; one voice rests."""
    last = [None, None, None]
    sounding = {0, 1, 2}   # slots that played in the chord before
    for ch in chords:
        n = len(ch["rh"])
        if n == 3:
            slots = (0, 1, 2)
        else:
            def cost(c):   # smallest movement, and keep the voices that are already playing
                return sum((abs(note.midi - last[s]) if last[s] is not None else 0) + (0 if s in sounding else 6)
                           for note, s in zip(ch["rh"], c))
            opts = list(combinations(range(3), n))
            slots = min(opts, key=lambda c: (cost(c), c != (0, 2)))
        ch["slots"] = list(slots)
        for note, s in zip(ch["rh"], slots): last[s] = note.midi
        sounding = set(slots)
    return chords


# ---------------------------------------------------------------- drawing helpers
class Draw:
    def __init__(self, pages):
        self.p = pages; self.c = pages.c

    def text(self, x, y, s, font="DV", size=10, color=INK, anchor="l"):
        self.p.text(x, y, s, font, size, color, anchor)

    def title(self, s, alt=None):
        """Page title at 16pt; falls back to a shorter wording, then to a smaller size, to stay on the page."""
        c = self.c; fs = 16
        if alt and c.stringWidth(s, "DVB", fs) > W - 2 * X0: s = alt
        while c.stringWidth(s, "DVB", fs) > W - 2 * X0 and fs > 10: fs -= 0.5
        self.text(X0, H - 70, s, "DVB", fs)

    def rows_for(self, key, notes):
        lo = min(n.dn for n in notes); hi = max(n.dn for n in notes)
        rows = {}
        for dn in range(lo, hi + 1):
            k = dn - key.base.dn; n = key.note(k)
            rows[n.midi] = (n.name, str(k % 7 + 1))
        for n in notes:
            rows.setdefault(n.midi, (n.name, "–"))
        return [(m,) + rows[m] for m in sorted(rows, reverse=True)]

    def frame(self, ytop, rows, ch, colx, CW, ncol):
        c = self.c; yc = {}
        for i, (m, lab, deg) in enumerate(rows):
            y = ytop - (i + 1) * ch; yc[m] = y + ch / 2
            self.text(X0, y + ch / 2 - 3.5, lab, "DVB", 9.5)
            self.text(X0 + 38, y + ch / 2 - 3.5, deg, "DV", 8.5, MUTED, "c")
            c.setStrokeColor(FAINT); c.setLineWidth(0.5); c.line(X0, y, colx(ncol - 1) + CW, y)
            for j in range(ncol):
                c.setFillColor(EMPTY); c.setStrokeColor(FAINT); c.setLineWidth(0.6)
                c.roundRect(colx(j) + 2, y + 2, CW - 4, ch - 4, 3, fill=1, stroke=1)
        c.setStrokeColor(FAINT); c.line(X0, ytop, colx(ncol - 1) + CW, ytop)
        return yc

    def header(self, ytop, cols, colx, CW, loop):
        self.text(X0, ytop + 5, "Note", "DVB", 7, MUTED); self.text(X0 + 38, ytop + 5, "Deg.", "DVB", 7, MUTED, "c")
        for j, (nm, rom) in enumerate(cols):
            ghost = loop and j == len(cols) - 1
            fs = 12 if len(nm) <= 3 else 10.5
            wname = self.c.stringWidth(nm, "DVB", fs); wr = self.c.stringWidth(rom, "DV", 8)
            x = colx(j) + CW / 2 - (wname + 4 + wr) / 2
            self.text(x, ytop + 6, nm, "DVB", fs, MUTED if ghost else INK)
            self.text(x + wname + 4, ytop + 6, rom, "DV", 8, MUTED)


# ---------------------------------------------------------------- section page A (right hand only)
def page_right_hand(p, B, key, sec, chords, loop, song, shells=None):
    """`chords` are the voicings for Step 2. When `shells` is given, `chords` are the full three-note
    voicings and the two-note shapes (`shells`) get their own Step 3 page."""
    d = Draw(p); c = p.c
    d.title(f"{song}  ·  Section {sec['n']}: {sec['title']}", f"Section {sec['n']}: {sec['title']}")
    d.text(X0, H - 88, "RIGHT HAND ONLY on this page. Circled numbers are right-hand fingers.", "DVB", 10, ACCENT)
    has7 = any(ch["sev"] is not None for ch in chords)
    LBLW = 50
    ncol = len(chords) + (1 if loop else 0)
    CW = (W - 2 * X0 - LBLW) / ncol
    colx = lambda j: X0 + LBLW + j * CW
    cols = [(ch["name"], ch["roman"]) for ch in chords]
    if loop: cols.append(("(" + chords[0]["name"] + ")", "(" + chords[0]["roman"] + ")"))
    seq = chords + ([chords[0]] if loop else [])
    mid = sum(n.midi for ch in chords for n in ch["rh"]) / sum(len(ch["rh"]) for ch in chords)

    # ---- Step 1: root position
    d.text(X0, H - 114, "Step 1  ·  Right hand: each chord in root position", "DVB", 12.5)
    d.text(X0, H - 128, "Each chord stacked in 3rds from its root (dark outline)."
           + (" A 7th chord has four notes: the gold one is the 7th." if has7 else ""), "DV", 9, MUTED)
    stacks = [root_stack(B, ch, mid) for ch in seq]
    rows = d.rows_for(key, [n for st in stacks for n in st])
    ch1 = 11 if len(rows) <= 11 else (9.5 if len(rows) <= 15 else 8)
    P1 = H - 152
    d.header(P1, cols, colx, CW, loop)
    yc = d.frame(P1, rows, ch1, colx, CW, ncol)
    for j, st in enumerate(stacks):
        ghost = loop and j == ncol - 1
        for i, n in enumerate(st):
            y = yc[n.midi]
            c.setFillColor(HexColor("#FBF3D6") if i == 3 else NEU_F)
            c.setStrokeColor(HexColor(GOLD) if i == 3 else (INK if i == 0 else NEU_S))
            c.setLineWidth(1.6 if i == 0 else (1.2 if i == 3 else 0.8)); c.setDash(2, 2) if ghost else c.setDash()
            c.roundRect(colx(j) + CW * 0.2, y - ch1 / 2 + 1.5, CW * 0.6, ch1 - 3, 3, fill=1, stroke=1); c.setDash()
            d.text(colx(j) + CW / 2, y - 2.8, ("(" + n.name + ")") if ghost else n.name, "DVB", 7.5, HexColor("#7A5C00") if i == 3 else INK, "c")
    ybot = P1 - len(rows) * ch1
    if loop:
        xa = colx(ncol - 1) + CW / 2; xb = colx(0) + CW / 2
        c.setStrokeColor(NEU_S); c.setLineWidth(0.8)
        pth = c.beginPath(); pth.moveTo(xa, ybot - 2); pth.curveTo(xa, ybot - 18, xb, ybot - 18, xb, ybot - 3); c.drawPath(pth)
        c.setFillColor(NEU_S); t = c.beginPath(); t.moveTo(xb, ybot - 1); t.lineTo(xb - 3, ybot - 7); t.lineTo(xb + 3, ybot - 7); t.close(); c.drawPath(t, fill=1, stroke=0)
        lbl = f"repeat: the loop goes back to {chords[0]['name']}"
        wl = c.stringWidth(lbl, "DV", 8.5) + 10
        c.setFillColor(white); c.rect((xa + xb) / 2 - wl / 2, ybot - 21, wl, 10, fill=1, stroke=0)
        d.text((xa + xb) / 2, ybot - 19, lbl, "DV", 8.5, NEU_S, "c")

    # ---- Step 2: voice leading
    y2 = ybot - (44 if loop else 30)
    two = all(len(ch["rh"]) == 2 for ch in chords)
    gold = HexColor("#7A5C00")
    if shells is not None:
        d.text(X0, y2, "Step 2  ·  Right hand: voice leading with all three voices", "DVB", 12.5)
        d.text(X0, y2 - 14, "Each voice keeps its own color. The arrow shows where that voice goes next, and the label says how far.", "DV", 9, MUTED)
        d.text(X0, y2 - 26, "Here the 7th chords keep three notes, so every voice keeps moving. Dashed box = the note you leave out in Step 3.", "DVB", 7.8, gold)
        extra = 12
    else:
        d.text(X0, y2, "Step 2  ·  Right hand: the shapes you play in the song", "DVB", 12.5)
        d.text(X0, y2 - 14, "Each voice keeps its own color. The arrow shows where that voice goes next, and the label says how far.", "DV", 9, MUTED)
        extra = 0
        if two:
            d.text(X0, y2 - 26, "Two voices all the way through: the 3rd and 7th of each 7th chord, the low and high note of the triad.", "DVB", 8.5, gold)
            extra = 12
        elif has7:
            d.text(X0, y2 - 26, "7th chords: the right hand plays only the 3rd and the 7th, so one color rests. The left hand adds the root later."
                   if any(len(ch["rh"]) < 3 for ch in chords) else
                   "7th chords: the right hand plays the 3rd, 5th and 7th. No root here: the left hand adds it on the next page.", "DVB", 8.5, gold)
            extra = 12
    voice_grid(p, B, key, seq, cols, colx, CW, ncol, loop, y2 - 40 - extra)
    p.footer()
    if shells is not None:
        page_shells(p, B, key, sec, shells, loop, song)


def page_shells(p, B, key, sec, chords, loop, song):
    """Step 3 for sections with 7th chords: the two-note shapes, same colors as Step 2."""
    d = Draw(p)
    d.text(X0, H - 70, f"Section {sec['n']}: {sec['title']}  ·  Step 3: two-note shapes", "DVB", 16)
    d.text(X0, H - 88, "RIGHT HAND ONLY on this page. Circled numbers are right-hand fingers.", "DVB", 10, ACCENT)
    LBLW = 50
    ncol = len(chords) + (1 if loop else 0)
    CW = (W - 2 * X0 - LBLW) / ncol
    colx = lambda j: X0 + LBLW + j * CW
    cols = [(ch["name"], ch["roman"]) for ch in chords]
    if loop: cols.append(("(" + chords[0]["name"] + ")", "(" + chords[0]["roman"] + ")"))
    seq = chords + ([chords[0]] if loop else [])
    y = H - 112
    for ln in ["These are the shapes you play in the song. Same shapes and colors as Step 2, without the dashed notes.",
               "Each 7th chord keeps only its 3rd and its 7th, so one color rests there. The left hand adds the root",
               "on the next page. Hear the missing voice in your head."]:
        d.text(X0, y, ln, "DV", 9.5, INK); y -= 13
    voice_grid(p, B, key, seq, cols, colx, CW, ncol, loop, y - 22, cap=30)
    p.footer()


def voice_grid(p, B, key, seq, cols, colx, CW, ncol, loop, P2, cap=27):
    d = Draw(p); c = p.c
    rows2 = d.rows_for(key, [n for ch in seq for n in ch["rh"]])
    bottom_need = 118
    ch2 = max(12.5, min(cap, (P2 - 48 - bottom_need) / len(rows2)))
    d.header(P2, cols, colx, CW, loop)
    yc2 = d.frame(P2, rows2, ch2, colx, CW, ncol)
    bw = min(CW * 0.62, 46); bh = min(ch2 - 5, 20)
    moves = {0: [], 1: [], 2: []}
    place = {}   # (col, slot) -> (note, y)
    for j, chd in enumerate(seq):
        ghost = loop and j == ncol - 1
        for k, (note, f, s, t) in enumerate(zip(chd["rh"], chd["fingers"], chd["slots"], chd["tone_of"])):
            dropped = k in chd.get("drop", ())
            S, F, T = HexColor(VOICES[s][0]), HexColor(VOICES[s][1]), HexColor(VOICES[s][2])
            y = yc2[note.midi]; x = colx(j) + CW / 2 - bw / 2
            c.setFillColor(white if dropped else F); c.setStrokeColor(S); c.setLineWidth(1.2); c.setDash(2.5, 2) if (ghost or dropped) else c.setDash()
            c.roundRect(x, y - bh / 2, bw, bh, 4, fill=1, stroke=1); c.setDash()
            lab = ("(" + note.name + ")") if ghost else note.name
            d.text(x + bw * 0.34, y - 3.2, lab, "DVB", 9, T, "c")
            c.setFillColor(S); c.circle(x + bw * 0.76, y, 5.2, fill=1, stroke=0)
            d.text(x + bw * 0.76, y - 2.6, str(f), "DVB", 7.5, white, "c")
            if chd["sev"] is not None and bh >= 15:   # which chord tone this is
                d.text(x + bw / 2, y - bh / 2 - 6.5, TONE_LABEL[t], "DV", 5.8, T, "c")
            place[(j, s)] = (note, y)
    for s in range(3):
        S = HexColor(VOICES[s][0])
        for j in range(ncol - 1):
            if (j, s) in place and (j + 1, s) in place:
                (a, ya), (b, yb) = place[(j, s)], place[(j + 1, s)]
                diff = b.midi - a.midi; lab = IV.get(abs(diff), str(abs(diff)))
                moves[s].append((a, b, diff, lab))
                xa = colx(j) + CW / 2 + bw / 2 + 1; xb = colx(j + 1) + CW / 2 - bw / 2 - 1
                c.setStrokeColor(S); c.setLineWidth(1.1); c.line(xa, ya, xb - 3, yb)
                import math
                ang = math.atan2(yb - ya, xb - xa); c.setFillColor(S)
                t = c.beginPath(); t.moveTo(xb, yb)
                t.lineTo(xb - 5.5 * math.cos(ang) + 2.6 * math.sin(ang), yb - 5.5 * math.sin(ang) - 2.6 * math.cos(ang))
                t.lineTo(xb - 5.5 * math.cos(ang) - 2.6 * math.sin(ang), yb - 5.5 * math.sin(ang) + 2.6 * math.cos(ang)); t.close()
                c.drawPath(t, fill=1, stroke=0)
                mx, my = (xa + xb) / 2, (ya + yb) / 2
                wl = max(11, c.stringWidth(lab, "DVB", 6.5) + 6)
                c.setFillColor(white); c.setStrokeColor(S); c.setLineWidth(0.9); c.roundRect(mx - wl / 2, my - 5, wl, 10, 5, fill=1, stroke=1)
                d.text(mx, my - 2.3, lab, "DVB", 6.5, S, "c")
            elif (j, s) in moves and False:
                pass

    # ---- voice by voice + tally
    y = P2 - len(rows2) * ch2 - 20
    d.text(X0, y, "Voice by voice", "DVB", 10.5)
    kinds = ["S", "H", "W", "m3", "M3", "P4", "TT", "P5"]
    tx = W - X0 - 8 * 24
    for k, kd in enumerate(kinds): d.text(tx + k * 24 + 12, y, kd, "DVB", 8, INK, "c")
    total = {k: 0 for k in kinds}
    for s in (2, 1, 0):
        if not any(sl == s for (_, sl) in place): continue   # a voice that never plays here
        y -= 15
        S = HexColor(VOICES[s][0])
        c.setFillColor(S); c.roundRect(X0, y - 1.5, 8, 8, 2, fill=1, stroke=0)
        d.text(X0 + 13, y, f"{VOICES[s][4]} ({VOICES[s][3]})", "DVB", 8.5, HexColor(VOICES[s][2]))
        parts = []
        for j in range(ncol):
            if (j, s) in place:
                nm = place[(j, s)][0].name
                if (j - 1, s) in place:
                    a, b = place[(j - 1, s)][0], place[(j, s)][0]
                    df = b.midi - a.midi
                    parts.append(IV.get(abs(df), "") + ("→" if df == 0 else ("↗" if df > 0 else "↘")))
                parts.append(nm)
            else:
                parts.append("rest")
        line = " ".join(parts)
        fs = 8
        while c.stringWidth(line, "DV", fs) > tx - (X0 + 118) - 6 and fs > 5.5: fs -= 0.3
        d.text(X0 + 118, y, line, "DV", fs, INK)
        for k, kd in enumerate(kinds):
            n = sum(1 for m in moves[s] if m[3] == kd); total[kd] += n
            d.text(tx + k * 24 + 12, y, str(n) if n else "·", "DVB" if n else "DV", 8.5, HexColor(VOICES[s][2]) if n else LINE, "c")
    y -= 6; c.setStrokeColor(LINE); c.setLineWidth(0.6); c.line(X0, y, W - X0, y); y -= 12
    d.text(X0 + 13, y, f"Total moves: {sum(total.values())}", "DVB", 8.5)
    for k, kd in enumerate(kinds):
        d.text(tx + k * 24 + 12, y, str(total[kd]) if total[kd] else "0", "DVB", 8.5, INK if total[kd] else LINE, "c")
    y -= 15
    d.text(X0, y, "Key:  S same note · H half step · W whole step · m3 minor 3rd · M3 major 3rd · P4 perfect 4th · TT tritone · P5 perfect 5th", "DV", 7.8, MUTED)


# ---------------------------------------------------------------- section page B (hands together)
METER = [4]   # beats per bar of the song (set by the builder)

def staff_png(B, key, chords, loop, out, tag):
    rh, lh, top, bot = [], [], [], []
    D = "2." if METER[0] == 3 else "1"; TS = "3/4" if METER[0] == 3 else "4/4"
    def rhc(ch): return B.ly_chord(ch["rh"], ch["fingers"], D, [VOICES[s][0] for s in ch["slots"]])
    def lhc(ch): return f"<{ch['lh'].ly}-{ch['lh_finger']}>{D}" if ch.get("lh_finger") else f"<{ch['lh'].ly}>{D}"
    for ch in chords:
        rh.append(rhc(ch)); lh.append(lhc(ch))
        top.append((f'\\markup \\bold "{B.ly_markup_text(ch["name"])}"', D)); bot.append((f'\\markup \\bold "{ch["roman"]}"', D))
    if loop:
        f = chords[0]
        rh_s = "\\repeat volta 2 { " + " ".join(rh) + " } " + rhc(f) + ' \\bar "|."'
        lh_s = "\\repeat volta 2 { " + " ".join(lh) + " } " + lhc(f) + ' \\bar "|."'
        top.append(top[0]); bot.append(bot[0])
    else:
        rh_s = " ".join(rh) + ' \\bar "|."'; lh_s = " ".join(lh) + ' \\bar "|."'
    nb = len(chords) + (1 if loop else 0)
    size = 27 if nb <= 5 else (23 if nb <= 7 else (19 if nb <= 8 else 16))
    ly = rf"""\version "2.24.0"
#(set-global-staff-size {size})
\paper {{
  #(define fonts (make-pango-font-tree "DejaVu Sans" "DejaVu Sans" "DejaVu Sans Mono" (/ staff-height pt 20)))
  indent = 0 line-width = 190\mm system-count = 1
}}
\header {{ tagline = ##f }}
\score {{ <<
  \new Lyrics {B.lyr(top)}
  \new PianoStaff <<
    \new Staff {{ \clef treble {key.ly} \time {TS} \set fingeringOrientations = #'(left) {rh_s} }}
    \new Staff {{ \clef bass {key.ly} \time {TS} \set fingeringOrientations = #'(left) {lh_s} }}
  >>
  \new Lyrics {B.lyr(bot)}
>>
\layout {{ indent = 0 ragged-right = ##f {B.SPACING} }}
}}
"""
    base = os.path.join(out, tag); open(base + ".ly", "w").write(ly)
    subprocess.run(["lilypond", "-s", "--png", "-dresolution=300", "-o", base, base + ".ly"], check=True)
    from PIL import Image, ImageOps
    im = Image.open(base + ".png").convert("RGB"); bb = ImageOps.invert(im).getbbox()
    crop = base + "_crop.png"; im.crop((bb[0] - 6, bb[1] - 20, bb[2] + 6, bb[3] + 20)).save(crop)
    return crop


def page_hands_together(p, B, key, sec, chords, loop, song, png, step=3):
    d = Draw(p); c = p.c
    d.title(f"Section {sec['n']}: {sec['title']}  ·  Step {step}: hands together")
    d.text(X0, H - 88, f"HANDS TOGETHER. Left hand: the {'bass note' if any(ch['slash'] for ch in chords) else 'root'}, down low. Right hand: the shapes from Step {step - 1}.", "DVB", 9.5, ACCENT)
    d.text(X0, H - 102, f"Roman numerals show which step of the {key.name} scale each chord is built on. Uppercase is major, lowercase is minor.", "DV", 9, MUTED)
    img = ImageReader(png); iw, ih = img.getSize()
    dw = W - 2 * X0; dh = dw * ih / iw
    if dh > 190: dh = 190; dw = dh * iw / ih
    c.drawImage(img, X0, H - 114 - dh, dw, dh)
    y = H - 114 - dh - 12
    d.text(X0, y, "Right-hand colors match the voice leading page. The number beside each note is the finger.", "DV", 8.5, MUTED)
    # table
    y -= 24
    colsx = [X0, X0 + 52, X0 + 104, X0 + 176, X0 + 272, X0 + 352, X0 + 418]
    for x, hd in zip(colsx, ["Chord", "Numeral", "Built on", "Quality", "Chord notes", "RH plays", "Shared with next"]):
        d.text(x, y, hd, "DVB", 8.5, MUTED)
    y -= 6; c.setStrokeColor(LINE); c.setLineWidth(0.7); c.line(X0, y, W - X0, y)
    rh_ = 16 if len(chords) <= 6 else 14.5
    commons = []
    for j, ch in enumerate(chords):
        y -= rh_
        nxt = chords[(j + 1) % len(chords)] if (loop or j < len(chords) - 1) else None
        d.text(colsx[0], y, ch["name"], "DVB", 10); d.text(colsx[1], y, ch["roman"], "DVB", 10)
        d.text(colsx[2], y, (f"{ORD[ch['deg']]} step ({ch['root'].name})" if ch["deg"] is not None else ch["root"].name), "DV", 9)
        d.text(colsx[3], y, ch["quality"], "DV", 9)
        d.text(colsx[4], y, "  ".join(B.disp(t) for t in ch["tones"]), "DV", 9)
        d.text(colsx[5], y, "  ".join(n.name for n in ch["rh"]), "DVB", 9)
        if nxt:
            sh = [B.disp(t) for t in ch["tones"] if t in nxt["tones"]]; commons.append(len(sh))
            d.text(colsx[6], y, (", ".join(sh) + f"  ({len(sh)})") if sh else "none  (0)", "DV", 9)
        else:
            d.text(colsx[6], y, "–", "DV", 9, MUTED)
        c.setStrokeColor(FAINT); c.setLineWidth(0.5); c.line(X0, y - 5, W - X0, y - 5)
    # notes
    y -= 30
    d.text(X0, y, "What to notice", "DVB", 11.5)
    uniq = []
    for ch in chords:
        if ch["sym"] not in [u["sym"] for u in uniq]: uniq.append(ch)
    notes = []
    if all(ch["in_key"] for ch in uniq):
        notes.append(f"Every chord here is built from notes of the {key.name} scale.")
    else:
        out = [u for u in uniq if not u["in_key"]]
        notes.append(("Borrowed colors: " + ", ".join(u["name"] for u in out) + (" use" if len(out) > 1 else " uses")
                      + f" a note from outside the {key.name} scale. Find that note and listen for the new color it brings."))
    sl = [u for u in uniq if u["slash"]]
    if sl:
        notes.append(f"{sl[0]['name']} is a slash chord: the right hand plays {sl[0]['name'].split('/')[0]} while the left hand plays {sl[0]['lh'].name}, not the root.")
    sevs = [u for u in uniq if u["sev"] is not None]
    slash7 = [u for u in sevs if u["slash"]]
    sevs = [u for u in sevs if not u["slash"]]
    for u in slash7:
        notes.append(f"{u['name']} is a 7th chord with {u['lh'].name} in the left hand instead of the root, so the right hand keeps the root: three voices, and no note of the chord goes missing.")
    if sevs:
        names = " and ".join([", ".join(u["name"] for u in sevs[:-1]), sevs[-1]["name"]]) if len(sevs) > 1 else sevs[0]["name"]
        notes.append(f"{names} {'are 7th chords' if len(sevs) > 1 else 'is a 7th chord'}. The left hand has the root, so the right hand "
                     + ("plays the 3rd, the 5th and the 7th. No root: the left hand takes care of that."
                        if all(len(ch["rh"]) == 3 for ch in chords) else
                        "only needs the 3rd and the 7th. Those two notes tell your ear what kind of chord it is. The 5th is left out."))
    if commons:
        notes.append("Chords that share notes with the next chord are easy joins: the shared note can stay where it is. "
                     f"Shared notes in this section: {' + '.join(map(str, commons))} = {sum(commons)}.")
    seqn = chords + ([chords[0]] if loop else [])
    for a, b in zip(seqn, seqn[1:]):
        if a["roman"] in ("V", "V7") and b["roman"] == "I":
            if a["sev"] is not None:
                third, sev = B.disp(a["tones"][1]), B.disp(a["tones"][3])
                notes.append(f"{a['name']} ({a['roman']}) pulls home to {b['name']} (I). Its 3rd, {third}, wants to rise to {b['root'].name}, "
                             f"and its 7th, {sev}, wants to fall to {B.disp(b['tones'][1])}. Listen for both.")
            else:
                notes.append(f"{a['name']} ({a['roman']}) is the chord that pulls you home to {b['name']} (I). Listen for that pull.")
            break
    y -= 4
    for ln in notes:
        for k, part in enumerate(simpleSplit(ln, "DV", 9.5, W - 2 * X0 - 14)):
            y -= 13.5
            if k == 0: d.text(X0, y, "•", "DV", 9.5)
            d.text(X0 + 12, y, part, "DV", 9.5)
        y -= 3
    y -= 24
    d.text(X0, y, "Try it", "DVB", 11.5)
    steps = ["1.  Left hand alone: play the bass notes in order and say the chord names.",
             f"2.  Hands together, slowly: left hand on the bass note, right hand on the shape from Step {step - 1}.",
             "3.  Play it again and listen to one color at a time: "
             + ", then ".join(f"the {VOICES[v][3]} line" for v in range(3) if any(v in ch["slots"] for ch in chords)) + "."]
    y -= 4
    for ln in steps:
        for k, part in enumerate(simpleSplit(ln, "DV", 9.5, W - 2 * X0 - 14)):
            y -= 14; d.text(X0 + (14 if k else 0), y, part, "DV", 9.5)
    p.footer()


# ---------------------------------------------------------------- 7th chords: add the 7th
def keyboard(p, x, y, w, marks, lo, hi):
    """Keyboard from midi lo to hi (white keys). marks: {midi: (hex color, label)}."""
    c = p.c
    whites = [m for m in range(lo, hi + 1) if m % 12 in (0, 2, 4, 5, 7, 9, 11)]
    kw = w / len(whites); kh = min(kw * 4.2, 46)
    for i, m in enumerate(whites):
        col = marks.get(m)
        c.setFillColor(HexColor(col[0]) if col else white); c.setStrokeColor(LINE); c.setLineWidth(0.5)
        c.rect(x + i * kw, y, kw, kh, fill=1, stroke=1)
        if col:
            p.text(x + i * kw + kw / 2, y + 3, col[1], "DVB", min(7, kw * 0.75), white, "c")
        elif m % 12 == 0:
            p.text(x + i * kw + kw / 2, y + 2, f"C{m // 12 - 1}", "DV", 4.5, MUTED, "c")
    for i, m in enumerate(whites):
        b = m + 1
        if b % 12 in (1, 3, 6, 8, 10) and b <= hi:
            col = marks.get(b)
            c.setFillColor(HexColor(col[0]) if col else INK)
            c.rect(x + (i + 1) * kw - kw * 0.25, y + kh * 0.4, kw * 0.5, kh * 0.6, fill=1, stroke=0)
    return kh


def page_add_seventh(p, B, key, sevs, num, lh_tip=""):
    """sevs: analysed 7th chords (first voicing of each as used in the song)."""
    y = p.header(num, "From triad to 7th chord",
                 "Some chords in this song have a 7th. A 7th chord is a triad with one more 3rd stacked on top: root, 3rd, 5th, 7th. "
                 "The new note is seven scale steps above the root. Follow each chord from left to right.")
    d = Draw(p); c = p.c
    DARK = "#77756E"
    gap = 14; w1 = 132; w3 = W - 2 * X0 - 2 * w1 - 2 * gap
    cardh = 140
    for ch in sevs:
        tri_name = nice(split7(ch["sym"].split("/")[0])[0])
        if y - cardh < 110:
            p.footer(); y = p.header("", "From triad to 7th chord (continued)", "") + 6
        c.setFillColor(EMPTY); c.setStrokeColor(LINE); c.setLineWidth(0.8)
        c.roundRect(X0, y - cardh, W - 2 * X0, cardh, 8, fill=1, stroke=1)
        d.text(X0 + 12, y - 20, f"{tri_name}  →  {ch['name']}", "DVB", 14)
        d.text(X0 + 12 + c.stringWidth(f"{tri_name}  →  {ch['name']}", "DVB", 14) + 10, y - 20,
               f"{ch['roman']}  ·  {ch['quality']}", "DVB", 10, ACCENT)
        st = root_stack(B, ch, 64)
        lo = min(st[0].midi - 3, 55); lo -= {1: 1, 3: 1, 6: 1, 8: 1, 10: 1}.get(lo % 12, 0)
        hi = st[3].midi + 2; hi += {1: 1, 3: 1, 6: 1, 8: 1, 10: 1}.get(hi % 12, 0)
        xs = [X0 + 12, X0 + 12 + w1 + gap, X0 + 12 + 2 * (w1 + gap)]
        cap_y = y - 40
        d.text(xs[0], cap_y, f"1. The triad: {' '.join(n.name for n in st[:3])}", "DVB", 8.5)
        d.text(xs[1], cap_y, f"2. Add the 7th: {st[3].name}", "DVB", 8.5, HexColor("#7A5C00"))
        d.text(xs[2], cap_y, "3. How you play it in the song", "DVB", 8.5)
        ky = y - cardh + 34
        keyboard(p, xs[0], ky, w1 - 12, {n.midi: (DARK, n.name) for n in st[:3]}, lo, hi)
        m2 = {n.midi: (DARK, n.name) for n in st[:3]}; m2[st[3].midi] = (GOLD, st[3].name)
        keyboard(p, xs[1], ky, w1 - 12, m2, lo, hi)
        m3 = {ch["lh"].midi: ("#3A3A36", ch["lh"].name)}
        for n, t in zip(ch["rh"], ch["tone_of"]):
            m3[n.midi] = (GOLD if t == 3 else DARK, n.name)
        lo3 = min(ch["lh"].midi, 36); hi3 = max(n.midi for n in ch["rh"]) + 2
        hi3 += {1: 1, 3: 1, 6: 1, 8: 1, 10: 1}.get(hi3 % 12, 0)
        keyboard(p, xs[2], ky, w3 - 24, m3, lo3, hi3)
        d.text(xs[0], ky - 11, "right hand, fingers 1-3-5", "DV", 7.5, MUTED)
        d.text(xs[1], ky - 11, "right hand, fingers 1-2-3-5", "DV", 7.5, MUTED)
        parts = [f"{n.name} ({TONE_LABEL[t]})" for n, t in zip(ch["rh"], ch["tone_of"])]
        rhn = ", ".join(parts[:-1]) + " and " + parts[-1]
        left_out = "no root" if 0 not in ch["tone_of"] else "no 5th"
        d.text(xs[2], ky - 11, f"left hand: low {ch['lh'].name} (root)", "DV", 7.5, MUTED)
        d.text(xs[2], ky - 21, f"right hand: {rhn}, {left_out}", "DV", 7.5, MUTED)
        y -= cardh + 10
    y -= 4
    three = all(len(ch["rh"]) == 3 for ch in sevs)
    d.text(X0, y, "Why no root in the right hand?" if three else "Why only two notes in the right hand?", "DVB", 10); y -= 14
    ex = next((ch for ch in sevs if ch["q"] == "min" and ch["sev"] == 10), None)
    tips3 = ["The left hand already plays the root down low, so the right hand leaves it out.",
             "That leaves the 3rd, the 5th and the 7th: three notes, so the right hand keeps three voices, just like a triad.",
             "The 3rd tells you if the chord is major or minor, and the 7th gives it the 7th-chord color."]
    if ex: tips3.append(f"Look closely: {ex['name']} without its root is {' '.join(B.disp(t) for t in ex['tones'][1:])}, a shape you already know as the {B.disp(ex['tones'][1])} chord.")
    for t in tips3 if three else ["The left hand already plays the root, so the right hand doesn't need to repeat it.",
              "The 3rd tells you if the chord is major or minor. The 7th gives it the 7th-chord color. The 5th adds the least, so it's left out.",
              "The 3rd and 7th can go either way up (3rd below 7th, or 7th below 3rd). Pick the one closest to the chord before it."]:
        y = p.wrap(X0 + 10, y, "•  " + t, W - 2 * X0 - 10, "DV", 9) - 3
    p.footer()


def page_fifth_optional(p, B, key, sevs, num):
    """A note before the whole-song pages: pianists often leave the 5th out of a 7th chord."""
    y = p.header(num, "A pianist's secret: the 5th is optional",
                 "In this workbook the right hand plays three notes in every 7th chord: the 3rd, the 5th and the 7th. "
                 "Many times, pianists don't play the 5th of a chord that has a 7th in it. Here is why, and a way to hear it for yourself.")
    d = Draw(p); c = p.c
    y -= 6
    d.text(X0, y, "Why the 5th can go", "DVB", 11.5); y -= 16
    ex = sevs[-1]; r = ex["root"].name; fifth = B.disp(ex["tones"][2]); third = B.disp(ex["tones"][1])
    for t in [f"Every piano string sings more than one note. Play one low {r} and hold it. Along with that {r}, the string rings softly with "
              f"higher notes: {r} an octave up, then {fifth}, then {r} again, then {third}. Musicians call this the overtone series, or the harmonic series.",
              f"{fifth} is the 5th of the {r} chord, and it is one of the strongest overtones. So when your left hand plays the root, the 5th is already in the air before the right hand plays anything.",
              "The 3rd and the 7th are different. The 3rd tells your ear if the chord is major or minor, and the 7th gives it the 7th-chord color. Nothing else supplies them clearly, so those two notes stay."]:
        y = p.wrap(X0 + 10, y, "•  " + t, W - 2 * X0 - 10, "DV", 9.5) - 5
    y -= 10
    d.text(X0, y, "Explore: with the 5th and without it", "DVB", 11.5); y -= 14
    d.text(X0, y, "HANDS TOGETHER. Left hand holds the low root. Right hand plays the chord both ways. Listen.", "DVB", 9, ACCENT); y -= 14
    DARK = "#77756E"; LIGHT = "#B4B1A6"
    cardh = 98; gap = 18; kw_ = (W - 2 * X0 - 24 - gap) / 2
    more = len(sevs) > 3
    for ch in sevs[:3]:
        c.setFillColor(EMPTY); c.setStrokeColor(LINE); c.setLineWidth(0.8)
        c.roundRect(X0, y - cardh, W - 2 * X0, cardh, 8, fill=1, stroke=1)
        d.text(X0 + 12, y - 18, ch["name"], "DVB", 13)
        d.text(X0 + 12 + c.stringWidth(ch["name"], "DVB", 13) + 8, y - 18, f"{ch['roman']}  ·  {ch['quality']}", "DVB", 9.5, ACCENT)
        lo = min(ch["lh"].midi, 36); hi = max(n.midi for n in ch["rh"]) + 2
        hi += {1: 1, 3: 1, 6: 1, 8: 1, 10: 1}.get(hi % 12, 0)
        ky = y - cardh + 24
        for k, drop in enumerate((False, True)):
            x = X0 + 12 + k * (kw_ + gap)
            marks = {ch["lh"].midi: ("#3A3A36", ch["lh"].name)}
            names = []
            for n, t in zip(ch["rh"], ch["tone_of"]):
                if drop and t == 2: continue
                marks[n.midi] = (GOLD if t == 3 else (LIGHT if t == 2 else DARK), n.name); names.append(n.name)
            keyboard(p, x, ky, kw_, marks, lo, hi)
            d.text(x, ky - 11, (f"{k + 1}. Without the 5th" if drop else f"{k + 1}. With the 5th") + f":  low {ch['lh'].name}  +  {' '.join(names)}", "DVB", 8.5)
        y -= cardh + 8
    y -= 6
    d.text(X0, y, "What to listen for", "DVB", 11.5); y -= 16
    for t in (["Try the same thing with the other 7th chords in this song."] if more else []) + [
              "Does the chord still sound complete without the 5th? Does it sound clearer, or thinner?",
              "Try both ways in the whole song on the next pages, and in other songs you learn. Neither one is wrong. Choose with your ears.",
              "If you leave the 5th out, the other two notes keep their colors and their paths. One voice simply rests on that chord."]:
        y = p.wrap(X0 + 10, y, "•  " + t, W - 2 * X0 - 10, "DV", 9.5) - 4
    p.footer()


# ---------------------------------------------------------------- 7th chord inversion runs (LilyPond)
INV7 = [((0, 2, 4, 6), (1, 2, 3, 5), (5, 3, 2, 1), "Root"),
        ((2, 4, 6, 7), (1, 2, 4, 5), (5, 3, 2, 1), "1st"),
        ((4, 6, 7, 9), (1, 2, 3, 5), (5, 3, 2, 1), "2nd"),
        ((6, 7, 9, 11), (1, 2, 3, 5), (5, 4, 2, 1), "3rd"),
        ((7, 9, 11, 13), (1, 2, 3, 5), (5, 3, 2, 1), "Root")]
RUN7 = [0, 1, 2, 3, 4, 3, 2, 1, 0]


def seventh_runs_pdf(B, key, sevs, num, year, out):
    """One line per 7th chord: root, 1st, 2nd, 3rd inversion, root an octave up, then back down."""
    rh3, lh3, top3, bot3 = [], [], [], []
    for idx, ch in enumerate(sevs):
        def stack(o):
            r = B.Note(ch["tones"][0][0], ch["tones"][0][1], o)
            return [r] + [B.Note(t[0], t[1], (r.dn + step) // 7) for step, t in zip((2, 4, 6), ch["tones"][1:])]
        def up(n): return B.Note(n.letter, n.acc, n.octave + 1)
        def position(st, i):
            return [up(n) for n in st] if i == 4 else st[i:] + [up(n) for n in st[:i]]
        best = None
        for o in (3, 4):
            st = stack(o)
            pen = sum(B.ledger_penalty(position(st, i), *B.TREBLE) for i in RUN7)
            if best is None or pen < best[0]: best = (pen, st)
        st0 = best[1]
        rh, lh = [], []
        # left hand: the root in octaves, low (four-note chords in both hands sound muddy)
        low = B.Note(ch["root"].letter, ch["root"].acc, 2); high = B.Note(ch["root"].letter, ch["root"].acc, 3)
        for n, inv in enumerate(RUN7):
            offs, frh, flh, lab = INV7[inv]
            dur = "1" if n == len(RUN7) - 1 else "2"
            lbl = f'\\markup {{ \\bold "{B.ly_markup_text(ch["name"])}" \\hspace #0.6 "({ch["roman"]})" }}' if n == 0 else None
            # inversion names go above the right hand: it is the right hand that changes position
            inv_m = f'\\small "{lab}"'
            top3.append(((f'\\markup \\column {{ \\line {{ \\bold "{B.ly_markup_text(ch["name"])}" \\hspace #0.6 "({ch["roman"]})" }} {inv_m} }}'
                          if n == 0 else f'\\markup \\column {{ \\transparent \\bold "X" {inv_m} }}'), dur)); bot3.append((None, dur))
            rh.append(B.ly_chord(position(st0, inv), frh, dur))
            lh.append(B.ly_chord([low, high], [5, 1], dur))
        last = idx == len(sevs) - 1
        end = ' \\bar "|."' if last else ' \\bar "||"'
        rh3.append(" ".join(rh) + end + ("" if last else " \\break")); lh3.append(" ".join(lh) + end)
    score = B.ly_staff(key, " ".join(rh3), " ".join(lh3), top3, bot3)
    doc = rf"""\version "2.24.0"
#(set-global-staff-size {18 if len(sevs) <= 5 else 15.5})
\paper {{
  #(set-paper-size "letter")
  top-margin = 12\mm bottom-margin = 10\mm left-margin = 16\mm right-margin = 16\mm
  #(define fonts (make-pango-font-tree "DejaVu Sans" "DejaVu Sans" "DejaVu Sans Mono" (/ staff-height pt 20)))
  print-page-number = ##f ragged-bottom = ##t ragged-last-bottom = ##t
  markup-system-spacing.padding = #2 score-markup-spacing.padding = #3 system-system-spacing.padding = #3
  oddFooterMarkup = \markup \fill-line {{ \column \center-align {{
    \with-color "#7A7972" \fontsize #-2 "© {year} Rod Contreras Piano Studio · All rights reserved"
    \with-color "#7A7972" \fontsize #-2 "For more info visit www.encinitaspiano.com" }} }}
  evenFooterMarkup = \oddFooterMarkup oddHeaderMarkup = \markup "" evenHeaderMarkup = \markup ""
}}
\header {{ tagline = ##f }}
\layout {{ \context {{ \Score \override BarNumber.break-visibility = ##(#f #f #f) }} }}
\markup {{ \column {{
  \line {{ \fontsize #-0.5 \with-color "#6A3FB5" \bold "THE HIDDEN ARCHITECTURE OF MUSIC  ·  CHORD JOURNEY EDITION" }}
  \vspace #0.3
}} }}
"""
    doc += B.ly_heading(num, "7th chord inversion runs",
                        "HANDS TOGETHER. A 7th chord has four notes, so it has four positions: root, 1st, 2nd and 3rd inversion. "
                        "The right hand climbs through all four to the root an octave higher, then comes back down. The left hand "
                        "plays the root in octaves under every chord. The position names above the staff are for the right hand. Fingering is to the left of each note.")
    doc += score
    base = os.path.join(out, "seventh_runs"); open(base + ".ly", "w").write(doc)
    subprocess.run(["lilypond", "-s", "-o", base, base + ".ly"], check=True)
    return base + ".pdf"
