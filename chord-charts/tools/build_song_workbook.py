#!/usr/bin/env python3
"""Build a full-song Chord Journey workbook, section by section.

Usage: build_song_workbook.py SONG.json OUT_DIR BASE_SCRIPT

BASE_SCRIPT is the chord-journey-workbook skill's build_workbook.py. It makes
the key pages (scale, triads, inversions) for the whole song and the grid and
analysis pages for each section. This script adds the pages a longer song
needs: every chord in the song, a song map for finding the harmonic rhythm,
and a put-it-together page.
"""
import json, os, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.colors import HexColor, white
from pypdf import PdfReader, PdfWriter
import section_pages as sp

pdfmetrics.registerFont(TTFont("DV", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"))
pdfmetrics.registerFont(TTFont("DVB", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"))
INK = HexColor("#2C2C2A"); MUTED = HexColor("#7A7972"); LINE = HexColor("#C9C7BE")
FAINT = HexColor("#E4E2DA"); ACCENT = HexColor("#6A3FB5")
VOICE = [HexColor("#C62828"), HexColor("#6A3FB5"), HexColor("#2E8B3E")]  # bottom, middle, top
SEC_TINT = {i: "#F1EFE8" for i in range(1, 13)}   # sections are neutral: color only ever means a chord
SEC_EDGE = {i: "#3A3A36" for i in range(1, 13)}
W, H = letter
X0 = 54

LET = "CDEFGAB"; NAT = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
ROMAN = {"C": "I", "Dm": "ii", "Em": "iii", "F": "IV", "G": "V", "Am": "vi", "Bdim": "vii°"}
QUAL = {"": "major", "m": "minor", "dim": "diminished"}


def midi(n):
    letter, acc, octv = n[0], n[1:-1], int(n[-1])
    return 12 * (octv + 1) + NAT[letter] + {"": 0, "b": -1, "#": 1}[acc]


def roman(ch, key_cfg):
    if ch in key_cfg.get("romans", {}): return key_cfg["romans"][ch]
    return ROMAN.get(ch, "?") if key_cfg["key"] == "C" and key_cfg.get("mode", "major") == "major" else "?"


class Pages:
    def __init__(self, path, cfg):
        self.c = canvas.Canvas(path, pagesize=letter)
        self.c.setTitle(cfg["song"] + " - Chord Journey"); self.c.setAuthor("Rod Contreras Piano Studio")
        self.year = cfg.get("year", 2026)
        self.n = 0   # pages finished so far

    def text(self, x, y, s, font="DV", size=10, color=INK, anchor="l"):
        c = self.c; c.setFont(font, size); c.setFillColor(color)
        {"c": c.drawCentredString, "r": c.drawRightString}.get(anchor, c.drawString)(x, y, s)

    def wrap(self, x, y, s, width, font="DV", size=10, color=INK, lead=None):
        from reportlab.lib.utils import simpleSplit
        lead = lead or size * 1.35
        for ln in simpleSplit(s, font, size, width):
            self.text(x, y, ln, font, size, color); y -= lead
        return y

    def header(self, num, title, sub):
        self.text(X0, H - 54, "THE HIDDEN ARCHITECTURE OF MUSIC  ·  CHORD JOURNEY EDITION", "DVB", 8, ACCENT)
        self.text(X0, H - 76, f"{num}  ·  {title}" if num else title, "DVB", 16)
        return self.wrap(X0, H - 94, sub, W - 2 * X0, "DV", 9.5, MUTED) - 6

    def footer(self):
        c = self.c; c.setStrokeColor(FAINT); c.setLineWidth(0.6); c.line(X0, 36, W - X0, 36)
        self.text(W / 2, 24, f"© {self.year} Rod Contreras Piano Studio · All rights reserved", "DV", 8.5, MUTED, "c")
        self.text(W / 2, 13, "For more info visit www.encinitaspiano.com", "DV", 8.5, MUTED, "c")
        c.showPage(); self.n += 1

    def keyboard(self, x, y, w, rh, lh, lo="C2", hi="E5"):
        """Small keyboard. RH notes in voice colors (bottom→top), LH note in gray."""
        c = self.c
        m0, m1 = midi(lo), midi(hi)
        whites = [m for m in range(m0, m1 + 1) if m % 12 in (0, 2, 4, 5, 7, 9, 11)]
        kw = w / len(whites); kh = kw * 4.2
        col = {midi(n): VOICE[i] for i, n in enumerate(sorted(rh, key=midi))}
        lhm = midi(lh)
        for i, m in enumerate(whites):
            fill = col.get(m) or (HexColor("#8C8A82") if m == lhm else white)
            c.setFillColor(fill); c.setStrokeColor(LINE); c.setLineWidth(0.5)
            c.rect(x + i * kw, y, kw, kh, fill=1, stroke=1)
            if m % 12 == 0:
                self.text(x + i * kw + kw / 2, y + 2, f"C{m // 12 - 1}", "DV", 4.5, white if m in col or m == lhm else MUTED, "c")
        for i, m in enumerate(whites):
            b = m + 1
            if b % 12 in (1, 3, 6, 8, 10) and b <= m1:
                fill = col.get(b) or (HexColor("#8C8A82") if b == lhm else INK)
                c.setFillColor(fill); c.rect(x + (i + 1) * kw - kw * 0.25, y + kh * 0.4, kw * 0.5, kh * 0.6, fill=1, stroke=0)
        return kh


def quality_word(ch):
    tri, semi = sp.split7(ch.split("/")[0])
    i = 1
    while i < len(tri) and tri[i] in "b#": i += 1
    q = {"": "maj", "m": "min", "dim": "dim", "aug": "aug"}[tri[i:]]
    return sp.SEV_WORD.get((q, semi), "7th") if semi is not None else sp.QUAL_WORD[q]


def page_inventory(p, cfg, num):
    import beat_blocks as bb
    items = cfg["chords_in_song"]
    in_key = "romans" not in cfg or all(not r.startswith(("b", "#")) and r in (("i", "ii°", "III", "iv", "v", "VI", "VII", "i7", "iv7", "v7", "VII7", "IIImaj7", "VImaj7") if cfg.get("mode") == "minor" else ("i", "ii", "III", "IV", "v", "vi°", "VII", "i7", "ii7", "IV7", "v7", "IIImaj7", "VIImaj7") if cfg.get("mode") == "dorian" else
                                                   ("I", "ii", "iii", "IV", "V", "vi", "vii°", "V7", "ii7", "iii7", "vi7", "Imaj7", "IVmaj7"))
                                         for r in cfg["romans"].values())
    def head(first):
        if not first:
            return p.header("", f"Every chord in {cfg['song']} (continued)", "") + 6
        y = p.header(num, f"Every chord in {cfg['song']}",
                     f"{cfg['song']} uses {len(items)} chords" + (f", and every one of them comes from the {cfg['key']} {cfg.get('mode', 'major').replace('dorian', 'Dorian')} scale you warmed up with. "
                     if in_key else f". Most come from the {cfg['key']} {cfg.get('mode', 'major').replace('dorian', 'Dorian')} scale you warmed up with, and a few borrow a note from outside it. ")
                     + "Both hands are shown. Right hand plays the three colored keys: "
                     "red is the bottom note, purple the middle, green the top. Left hand plays the one gray key, the bass note, down low. "
                     "Finger numbers: 1 is the thumb and 5 is the pinky, in both hands. The small C4 on the keyboard is middle C.")
        if cfg.get("left_hand_tip"):
            y = p.wrap(X0, y, cfg["left_hand_tip"], W - 2 * X0, "DVB", 9, ACCENT) - 6
        return y
    secs_of = {}
    for row in cfg["song_map"]:
        for bar in row["bars"]:
            for ch, _ in bar:
                secs_of.setdefault(ch, set()).add(row["section"]); secs_of.setdefault(triad(ch), set()).add(row["section"])
    bw, bh, gap = (W - 2 * X0 - 18) / 2, 138, 10
    y = head(True); k = 0
    for i, item in enumerate(items):
        ch = item["chord"]
        if k and k % 2 == 0 and y - (k // 2 + 1) * bh - (k // 2) * gap < 60:
            p.footer(); y = head(False); k = 0
        col, row = k % 2, k // 2
        bx = X0 + col * (bw + 18); by = y - (row + 1) * bh - row * gap
        p.c.setStrokeColor(LINE); p.c.setFillColor(HexColor("#FAF9F6")); p.c.setLineWidth(0.8)
        p.c.roundRect(bx, by, bw, bh, 8, fill=1, stroke=1)
        nm = sp.nice(ch)
        p.text(bx + 12, by + bh - 24, nm, "DVB", 18)
        p.text(bx + 12 + p.c.stringWidth(nm, "DVB", 18) + 8, by + bh - 24, f"{roman(ch, cfg)}  ·  {quality_word(ch)}", "DVB", 11, ACCENT)
        names = " ".join(sp.nice(n[:-1]) for n in sorted(item["rh"], key=midi))
        uses = [(s_["n"], q) for s_ in cfg["sections"] for q in s_["progression"] if q["chord"] == ch]
        many_rh = len({tuple(q["rh"]) for _, q in uses}) > 1
        many_lh = len({(q["lh"], q.get("lh_finger")) for _, q in uses}) > 1
        first_sec = next((n_ for n_, q in uses if q["rh"] == item["rh"]), None)
        p.text(bx + 12, by + bh - 42, f"Right hand: {names}   fingers {'-'.join(map(str, item['rh_fingers']))}"
               + (f"  (Section {first_sec} shape)" if many_rh and first_sec else ""), "DV", 8.5)
        p.text(bx + 12, by + bh - 54, f"Left hand: low {sp.nice(item['lh'][:-1])}"
               + ("   finger: see each section" if many_lh else f"   finger {item['lh_finger']}" if item.get("lh_finger") else ""), "DV", 8.5)
        lo = "C2" if midi(item["lh"]) >= midi("C2") else "C1"
        hi = "E5" if max(midi(n) for n in item["rh"]) <= midi("E5") else "C6"
        p.keyboard(bx + 12, by + 26, bw - 24, item["rh"], item["lh"], lo, hi)
        ss = sorted(secs_of.get(ch, []))
        where = ("Sections " if len(ss) > 1 else "Section ") + ", ".join(map(str, ss))
        p.text(bx + 12, by + 12, f"Found in: {where}", "DV", 8, MUTED)
        k += 1
    y = y - ((k + 1) // 2) * (bh + gap) - 12
    if cfg.get("sevenths"):
        if y < 90: p.footer(); y = head(False)
        p.text(X0, y, "Good to know", "DVB", 9.5)
        p.wrap(X0, y - 13, cfg["sevenths"], W - 2 * X0, "DV", 9, MUTED)
    p.footer()


def triad(ch):
    return ch[:-1] if ch.endswith("7") else ch


def rn(ch, cfg):
    if ch in cfg.get("romans", {}): return cfg["romans"][ch]
    r = roman(triad(ch), cfg)
    return r + "7" if ch.endswith("7") else r


def map_rows(p, cfg, y, answers):
    import beat_blocks as bb
    bb.assign_colors(bb.song_chords(cfg))
    bw = bb.fit_bw([row["bars"] for row in cfg["song_map"]], W - 2 * X0, 26)
    prev = None
    for row in cfg["song_map"]:
        s = row["section"]; col = HexColor(SEC_EDGE[s])
        lab = row["part"]
        if y - bb.ROW_H - 10 < 56:
            p.footer(); y = p.header("", "Song map (continued)", "") + 4
        p.c.setFillColor(col); p.c.roundRect(X0, y - 13, p.c.stringWidth(lab, "DVB", 8.5) + 12, 14, 4, fill=1, stroke=0)
        p.text(X0 + 6, y - 9.5, lab, "DVB", 8.5, white)
        x2 = X0 + p.c.stringWidth(lab, "DVB", 8.5) + 20
        info = f"Section {s}" + (f"  ·  {row['note']}" if row.get("note") else "")
        p.text(x2, y - 9.5, info, "DV", 7.5, MUTED)
        if not answers:
            seq = []
            for bar in row["bars"]:
                for ch, _ in bar:
                    if not seq or seq[-1] != ch: seq.append(ch)
            p.text(W - X0, y - 9.5, "Chords in order:  " + "  ".join(seq), "DVB", 8, INK, "r")
        prev = bb.draw_row(p.c, X0, y - 12, row["bars"], bw, prev, None, "answer" if answers else "blank")
        y -= bb.ROW_H + 10
    return y


def form_strip(p, cfg, y):
    p.text(X0, y, "The form", "DVB", 10); y -= 22
    fx, fw = X0, (W - 2 * X0) / len(cfg["form"])
    for part in cfg["form"]:
        p.c.setFillColor(HexColor("#F1EFE8")); p.c.setStrokeColor(LINE)
        p.c.roundRect(fx + 2, y - 4, fw - 4, 20, 4, fill=1, stroke=1)
        p.text(fx + fw / 2, y + 2, part, "DV", 7, INK, "c"); fx += fw
    return y - 30


def page_song_map(p, cfg, num):
    y = p.header(num, "Song map: find the harmonic rhythm",
                 "The chords don't change on every bar. Listen to the recording with this page in front of you. "
                 "Every block is one beat, and the number is the count. Write the chord name in the block where the "
                 "chord changes, and shade in the blocks where it keeps holding. Watch out for the short bars marked 2/4.")
    y = map_rows(p, cfg, y - 4, False) - 4
    p.text(X0, y, "Listening tips", "DVB", 10); y -= 14
    for t in ["Tap the beat and count 1 2 3 4 out loud. Listen to the bass: it moves when the chord moves.",
              "Write what you hear in pencil first, then check with the answer key on the next page.",
              "Long chords are where the song breathes. Changes every two beats are where it pushes forward."]:
        y = p.wrap(X0 + 10, y, "•  " + t, W - 2 * X0 - 10, "DV", 8.5) - 2
    p.footer()


def page_song_map_key(p, cfg, num):
    import beat_blocks as bb
    y = p.header(num, "Song map: where the chords change",
                 "The chords don't change on every bar. Every block is one beat and the number is the count. "
                 "No playing yet: listen to the recording, point to each block and count out loud. " + cfg.get("source", ""))
    bb.legend(p.c, X0, y + 2, 24, bb.odd_meters([r["bars"] for r in cfg["song_map"]])); y -= 26
    y = map_rows(p, cfg, y, True) - 8
    if cfg.get("sevenths"):
        if y < 62: p.footer(); y = p.header("", "Song map (continued)", "") + 4
        p.text(X0, y, "Good to know", "DVB", 10)
        p.wrap(X0, y - 14, cfg["sevenths"], W - 2 * X0, "DV", 8.5, MUTED)
    p.footer()


def page_sections_intro(p, cfg, num):
    y = p.header(num, "Working in sections",
                 "Instead of learning the whole song at once, learn it in short sections. In each one the right hand "
                 "stays close to home: shared notes stay put and the other notes move by the smallest step. Every "
                 "section starts RIGHT HAND ONLY and ends HANDS TOGETHER, where the left hand adds the root of each "
                 "chord down low."
                 + (" In the song a 7th chord is played with only its 3rd and 7th in the right hand, so those sections "
                    "have one extra right-hand page: first all three voices, then the two-note shapes."
                    if any("rh_full" in c for s in cfg["sections"] for c in s["progression"]) else "")
                 + (" In a 7th chord the left hand has the root, so the right hand plays the 3rd, 5th and 7th: three voices, like a triad."
                    if any(sp.is7(c["chord"]) and len(c["rh"]) == 3 for s in cfg["sections"] for c in s["progression"]) else ""))
    from reportlab.lib.utils import simpleSplit
    for s in cfg["sections"]:
        n = s["n"]
        lines = simpleSplit(s["note"], "DV", 8.5, W - 2 * X0 - 28)
        bh = 64 + 11 * len(lines)
        if y - bh < 60:
            p.footer(); y = p.header("", "Working in sections (continued)", "") + 6
        p.c.setFillColor(HexColor(SEC_TINT[n])); p.c.setStrokeColor(HexColor(SEC_EDGE[n])); p.c.setLineWidth(1)
        p.c.roundRect(X0, y - bh, W - 2 * X0, bh, 8, fill=1, stroke=1)
        ttl = f"Section {n}  ·  {s['title']}"
        p.text(X0 + 14, y - 22, ttl, "DVB", 13, HexColor(SEC_EDGE[n]))
        room = W - 2 * X0 - 28 - p.c.stringWidth(ttl, "DVB", 13) - 12; ws = 9
        while p.c.stringWidth(s["where"], "DV", ws) > room and ws > 6: ws -= 0.5
        p.text(W - X0 - 14, y - 22, s["where"], "DV", ws, MUTED, "r")
        chs = [c["chord"] for c in s["progression"]]
        p.text(X0 + 14, y - 42, "   ".join(sp.nice(c) for c in chs) + ("   (back to " + sp.nice(chs[0]) + ")" if s.get("loop") else ""), "DVB", 11 if len(chs) <= 7 else 9.5)
        p.text(X0 + 14, y - 56, "   ".join(rn(c, cfg) for c in chs), "DV", 9, MUTED)
        for k, ln in enumerate(lines): p.text(X0 + 14, y - 68 - 11 * k, ln, "DV", 8.5, INK)
        y -= bh + 9
    y -= 6
    if y < 170:
        p.footer(); y = p.header("", "Working in sections (continued)", "") + 6
    p.text(X0, y, "How to practice each section", "DVB", 10); y -= 15
    for i, t in enumerate(["Step 1, right hand only: play each chord in root position and say its name (triads 1-3-5, 7th chords 1-2-3-5).",
                           "Step 2, right hand only: play the voice-leading shapes with the circled fingers and follow each color.",
                           "Step 3, hands together: add the left-hand root under each right-hand shape.",
                           "Play the section with the recording. The song map on the page before this one shows how many beats each chord lasts.",
                           "Join it to the next section: play the last chord of one and the first chord of the next until the join is smooth."]):
        y = p.wrap(X0 + 10, y, f"{i + 1}.  {t}", W - 2 * X0 - 10, "DV", 9) - 3
    p.footer()


def page_together(p, cfg, num):
    """Final pages: the entire song as beat blocks, bar by bar, color-coded by chord."""
    import beat_blocks as bb
    bb.assign_colors(bb.song_chords(cfg))
    fs = cfg["full_song"]
    rows_all = [cfg["song_map"][i] for part in fs for i in part["rows"]]
    bw = bb.fit_bw([r["bars"] for r in rows_all], W - 2 * X0, 30)

    def chips(y):
        # chord key: one chip per chord, with the notes the right hand plays (in chord order, not a shape)
        seen, x = [], X0
        for sec in cfg["sections"]:
            for item in sec["progression"]:
                k = item["chord"]
                if k in seen: continue
                seen.append(k)
                ch = item["chord"]; strong, tint, dark = bb.colors(ch)
                notes = " ".join(n[:-1] for n in sorted(item["rh"], key=midi))
                import songkit as _K
                _t = [x for x in _K.tones(ch.split("/")[0])]; _pc = lambda n: midi(n + "4") % 12
                _have = {midi(n) % 12 for n in item["rh"]}
                notes = " ".join(sp.nice(x) for x in _t if _pc(x) in _have); wname = max(26, p.c.stringWidth(ch, "DVB", 8.5) + 10)
                wch = wname + p.c.stringWidth(notes, "DVB", 8) + 12
                if x + wch > W - X0: x = X0; y -= 23
                p.c.setFillColor(tint); p.c.roundRect(x, y - 18, wch, 18, 4, fill=1, stroke=0)
                p.c.setFillColor(strong); p.c.roundRect(x, y - 18, wname, 18, 4, fill=1, stroke=0)
                p.text(x + wname / 2, y - 12.5, ch, "DVB", 8.5, white, "c")
                p.text(x + wname + 6, y - 12.5, notes, "DVB", 8, dark)
                x += wch + 7
        return y - 30

    first = True; y = None; prev = None; n = 1
    for part in fs:
        need = 22 + (bb.ROW_H + 2) * len(part["rows"])
        if y is None or y - need < 48:
            if y is not None: p.footer()
            if first:
                y = p.header(num, "Put it together: the whole song",
                             "HANDS TOGETHER. The entire song, bar by bar. Every block is one beat and the number is the count. "
                             "A solid block is a chord change: play the chord there. Lighter blocks mean keep holding. The "
                             "thick line marks beat 1. These are the right-hand notes of each chord. Play them in the shape you learned in each section:")
                y = chips(y + 2); first = False
                for tip in (cfg.get("left_hand_tip"), cfg.get("sevenths")):
                    if tip: y = p.wrap(X0, y - 3, tip, W - 2 * X0, "DV", 8.5, MUTED) - 8
            else:
                y = p.header("", f"{cfg['song']}: the whole song (continued)", "") + 10
        p.text(X0, y - 10, " ".join(part["label"].upper()), "DVB", 8.5, MUTED)
        if part.get("note"):
            p.text(X0 + p.c.stringWidth(" ".join(part["label"].upper()), "DVB", 8.5) + 12, y - 10, part["note"], "DV", 7.5, MUTED)
        y -= 16
        for i in part["rows"]:
            bars = cfg["song_map"][i]["bars"]
            prev = bb.draw_row(p.c, X0, y, bars, bw, prev, list(range(n, n + len(bars))))
            n += len(bars); y -= bb.ROW_H + 2
        y -= 6
    p.footer()


def patched_base(base, out):
    """Copy of the skill's build_workbook.py with small changes: section pages get their own
    title, say which hand plays, and number their steps; low bass notes are not dropped again."""
    src = open(base).read()
    sec = 'cfg.get("page_title")'
    pairs = [
        ("f\"{cfg['song']}  ·  The song's chords\"",
         "f\"{cfg['song']}  ·  {cfg.get('page_title', 'The song' + chr(39) + 's chords')}\""),
        ('    text(X0, H - 88, sub, "DV", 10, MUTED)',
         '    if ' + sec + ':\n'
         '        sub = "RIGHT HAND ONLY on this page. Circled numbers are right-hand fingers."\n'
         '    text(X0, H - 88, sub, "DVB" if ' + sec + ' else "DV", 10, HexColor("#6A3FB5") if ' + sec + ' else MUTED)'),
        ("f\"4  ·  The song's {nw(len(chords))} chords in root position\"",
         '("Step 1  ·  Right hand: each chord in root position" if ' + sec +
         " else f\"4  ·  The song's {nw(len(chords))} chords in root position\")"),
        ('"5  ·  Voice leading: follow each voice"',
         '("Step 2  ·  Right hand: the shapes you play in the song" if ' + sec +
         ' else "5  ·  Voice leading: follow each voice")'),
        ('    text(X0, y - 12, "Circled numbers are right-hand fingers."',
         '    if not ' + sec + ': text(X0, y - 12, "Circled numbers are right-hand fingers."'),
        ('text(X0, H - 70, "6  ·  Harmonic analysis", "DVB", 16, INK)',
         'text(X0, H - 70, (cfg["page_title"] + "  ·  Step 3: hands together") if ' + sec +
         ' else "6  ·  Harmonic analysis", "DVB", 16, INK)'),
        ('on page 1 (the ones with a star).")',
         'on page 1" + ("." if ' + sec + ' else " (the ones with a star)."))'),
        ("return m if m.midi >= 28 else n", "return m if n.octave >= 3 and m.midi >= 28 else n"),
        ("    P1 = H - 160", "    P1 = H - 152"),
    ]
    pairs += [("steps = MAJOR_STEPS if mode == \"major\" else MINOR_STEPS",
               "steps = MAJOR_STEPS if mode == \"major\" else ([2, 1, 2, 2, 2, 1, 2] if mode == \"dorian\" else MINOR_STEPS)"),
              ('return self.tonic.name + " " + self.mode', 'return self.tonic.name + " " + self.mode.replace("dorian", "Dorian")')]
    for a, b in pairs:
        assert a in src, "base script changed: " + a[:50]
        src = src.replace(a, b)
    pbase = os.path.join(out, "_base.py"); open(pbase, "w").write(src)
    return pbase


def key_page_chords(cfg, B, key):
    """The song's plain triads that belong to the key (they get a star on the key pages)."""
    out = []
    for it in cfg["chords_in_song"]:
        ch = it["chord"]
        if "/" in ch or sp.is7(ch) or len(it["rh"]) != 3: continue
        root, q = B.parse_chord(ch)
        if any(B.Note(t[0], t[1], 4).pc not in key.pcs for t in B.chord_tones(root, q)): continue
        out.append({k: v for k, v in it.items() if k != "roman"})
    assert out, "no plain triad from the key in this song"
    return out[:6]


def main():
    cfg = json.load(open(sys.argv[1])); out = sys.argv[2]; base = sys.argv[3]
    os.makedirs(out, exist_ok=True)
    if "sections" not in cfg:   # a plain one-progression workbook
        print(subprocess.run([sys.executable, patched_base(base, out), sys.argv[1], out], check=True,
                             capture_output=True, text=True).stdout.strip().splitlines()[-1])
        return
    pbase = patched_base(base, out)
    import importlib.util
    spec = importlib.util.spec_from_file_location("cjbase", pbase); B = importlib.util.module_from_spec(spec); spec.loader.exec_module(B)
    key = B.Key(cfg["key"], cfg.get("mode", "major"))

    # key pages (scale, triads, inversion runs) come from the skill's script
    d = os.path.join(out, "whole"); os.makedirs(d, exist_ok=True)
    jp = os.path.join(d, "config.json")
    json.dump(dict({k: cfg[k] for k in ("song", "key", "mode", "year", "scale_fingering") if k in cfg}, loop=False, progression=key_page_chords(cfg, B, key)), open(jp, "w"))
    whole = subprocess.run([sys.executable, pbase, jp, d], check=True, capture_output=True, text=True).stdout.strip().splitlines()[-1]

    sp.METER[0] = 3 if all(sum(b for _, b in bar) == 3 for r in cfg["song_map"] for bar in r["bars"]) else 4
    # analyse every section; collect the 7th chords (first voicing of each)
    secs, sevs = [], []
    for s in cfg["sections"]:
        chords = sp.assign_slots([sp.analyse(B, key, it) for it in s["progression"]])
        full = None
        if any("rh_full" in it for it in s["progression"]):
            # three-note voice-leading version; the two-note shapes take their colors from it
            full = sp.assign_slots([sp.analyse(B, key, dict(it, rh=it.get("rh_full", it["rh"]), rh_fingers=it.get("rh_fingers_full", it["rh_fingers"])))
                                    for it in s["progression"]])
            for fc, ch in zip(full, chords):
                keep = [n.midi for n in ch["rh"]]; allm = [n.midi for n in fc["rh"]]
                assert all(m in allm for m in keep), f"{ch['sym']}: rh must be part of rh_full"
                fc["drop"] = [k for k, m in enumerate(allm) if m not in keep]
                ch["slots"] = [fc["slots"][allm.index(m)] for m in keep]
        secs.append((s, chords, full))
        for ch in chords:
            if ch["sev"] is not None and ch["sym"].split("/")[0] not in [x["sym"].split("/")[0] for x in sevs]: sevs.append(ch)
    sevs.sort(key=lambda ch: ch["deg"] if ch["deg"] is not None else 9)

    nums = iter(range(4, 20))
    extra = os.path.join(out, "extra.pdf"); p = Pages(extra, cfg)
    order = []                     # ("extra", page index) or ("file", path)
    def add(fn, *a):
        start = p.n; fn(*a); order.extend(("extra", i) for i in range(start, p.n))
    add(page_inventory, p, cfg, str(next(nums)))
    if sevs:
        add(sp.page_add_seventh, p, B, key, sevs, str(next(nums)))
        order.append(("file", sp.seventh_runs_pdf(B, key, sevs[:6], next(nums), p.year, out)))
    add(page_song_map_key, p, cfg, str(next(nums)))
    add(page_sections_intro, p, cfg, str(next(nums)))
    for s, chords, full in secs:
        loop = s.get("loop", False)
        if full: add(sp.page_right_hand, p, B, key, s, full, loop, cfg["song"], chords)
        else: add(sp.page_right_hand, p, B, key, s, chords, loop, cfg["song"])
        png = sp.staff_png(B, key, chords, loop, out, f"staff{s['n']}")
        add(sp.page_hands_together, p, B, key, s, chords, loop, cfg["song"], png, 4 if full else 3)
    if sevs and all(len(c["rh"]) == 3 and 2 in c["tone_of"] for c in sevs):
        add(sp.page_fifth_optional, p, B, key, sevs, str(next(nums)))
    add(page_together, p, cfg, str(next(nums)))
    p.c.save()
    ex = PdfReader(extra)

    w = PdfWriter()
    wr = PdfReader(whole)
    for i in (0, 1): w.add_page(wr.pages[i])           # key: scale, triads, inversion runs
    for kind, v in order:
        if kind == "extra": w.add_page(ex.pages[v])
        else:
            for pg in PdfReader(v).pages: w.add_page(pg)
    w.add_metadata({"/Title": f"{cfg['song']} - Chord Journey Workbook (Full Song)", "/Author": "Rod Contreras Piano Studio"})
    final = os.path.join(out, f"{cfg['song'].replace('/', ' ')} - Chord Journey Workbook (Full Song).pdf")
    w.write(final); print(final)


if __name__ == "__main__":
    main()
