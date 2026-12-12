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
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.colors import HexColor, white
from pypdf import PdfReader, PdfWriter

pdfmetrics.registerFont(TTFont("DV", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"))
pdfmetrics.registerFont(TTFont("DVB", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"))
INK = HexColor("#2C2C2A"); MUTED = HexColor("#7A7972"); LINE = HexColor("#C9C7BE")
FAINT = HexColor("#E4E2DA"); ACCENT = HexColor("#6A3FB5")
VOICE = [HexColor("#C62828"), HexColor("#6A3FB5"), HexColor("#2E8B3E")]  # bottom, middle, top
SEC_TINT = {1: "#EAF2FB", 2: "#FDF3E3", 3: "#E7F5EA", 4: "#F0EAFB", 5: "#FCEBEB"}
SEC_EDGE = {1: "#2F6DB5", 2: "#C27A00", 3: "#2E8B3E", 4: "#6A3FB5", 5: "#B3261E"}
W, H = letter
X0 = 54

LET = "CDEFGAB"; NAT = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
ROMAN = {"C": "I", "Dm": "ii", "Em": "iii", "F": "IV", "G": "V", "Am": "vi", "Bdim": "vii°"}
QUAL = {"": "major", "m": "minor", "dim": "diminished"}


def midi(n):
    letter, acc, octv = n[0], n[1:-1], int(n[-1])
    return 12 * (octv + 1) + NAT[letter] + {"": 0, "b": -1, "#": 1}[acc]


def roman(ch, key_cfg):
    return ROMAN.get(ch, "?") if key_cfg["key"] == "C" and key_cfg.get("mode", "major") == "major" else "?"


class Pages:
    def __init__(self, path, cfg):
        self.c = canvas.Canvas(path, pagesize=letter)
        self.c.setTitle(cfg["song"] + " - Chord Journey"); self.c.setAuthor("Rod Contreras Piano Studio")
        self.year = cfg.get("year", 2026)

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
        c.showPage()

    def keyboard(self, x, y, w, rh, lh, lo="C3", hi="E5"):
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


def page_inventory(p, cfg, num):
    y = p.header(num, f"Every chord in {cfg['song']}",
                 f"{cfg['song']} uses {len(cfg['chords_in_song'])} chords, and every one of them comes from the "
                 f"{cfg['key']} major scale you warmed up with. Learn each one as a shape: right hand in the voice colors, "
                 "left hand root in gray.")
    secs_of = {}
    for row in cfg["song_map"]:
        for bar in row["bars"]:
            for ch, _ in bar:
                secs_of.setdefault(triad(ch), set()).add(row["section"])
    bw, bh, gap = (W - 2 * X0 - 18) / 2, 150, 12
    for i, item in enumerate(cfg["chords_in_song"]):
        ch = item["chord"]; col, row = i % 2, i // 2
        bx = X0 + col * (bw + 18); by = y - (row + 1) * bh - row * gap
        p.c.setStrokeColor(LINE); p.c.setFillColor(HexColor("#FAF9F6")); p.c.setLineWidth(0.8)
        p.c.roundRect(bx, by, bw, bh, 8, fill=1, stroke=1)
        q = ch[1:] if len(ch) > 1 else ""
        p.text(bx + 12, by + bh - 24, ch, "DVB", 18)
        p.text(bx + 12 + p.c.stringWidth(ch, "DVB", 18) + 8, by + bh - 24, f"{roman(ch, cfg)}  ·  {QUAL[q]}", "DVB", 11, ACCENT)
        names = " ".join(n[:-1] for n in sorted(item["rh"], key=midi))
        p.text(bx + 12, by + bh - 42, f"Right hand: {names}   fingers {'-'.join(map(str, item['rh_fingers']))}", "DV", 8.5)
        p.text(bx + 12, by + bh - 54, f"Left hand: {item['lh'][:-1]} (finger {item['lh_finger']})", "DV", 8.5)
        p.keyboard(bx + 12, by + 30, bw - 24, item["rh"], item["lh"])
        where = ", ".join(f"Section {s}" for s in sorted(secs_of.get(ch, [])))
        p.text(bx + 12, by + 12, f"Found in: {where}", "DV", 8, MUTED)
    y = y - 3 * bh - 2 * gap - 22
    if cfg.get("sevenths"):
        p.text(X0, y, "What about Dm7, Em7 and G7?", "DVB", 9.5)
        p.wrap(X0, y - 13, cfg["sevenths"], W - 2 * X0, "DV", 9, MUTED)
    p.footer()


def triad(ch):
    return ch[:-1] if ch.endswith("7") else ch


def rn(ch, cfg):
    r = roman(triad(ch), cfg)
    return r + "7" if ch.endswith("7") else r


def map_rows(p, cfg, y, answers):
    lblw, chw = 88, 124
    area = W - 2 * X0 - lblw - chw
    maxb = max(sum(sum(b for _, b in bar) for bar in row["bars"]) for row in cfg["song_map"])
    bw = area / maxb; rowh = 44
    for row in cfg["song_map"]:
        s = row["section"]
        p.c.setFillColor(HexColor(SEC_TINT[s])); p.c.rect(X0, y - rowh, W - 2 * X0, rowh, fill=1, stroke=0)
        p.c.setFillColor(HexColor(SEC_EDGE[s])); p.c.rect(X0, y - rowh, 3, rowh, fill=1, stroke=0)
        p.text(X0 + 8, y - 15, row["part"], "DVB", 9)
        p.text(X0 + 8, y - 27, f"Section {s}", "DV", 7.5, HexColor(SEC_EDGE[s]))
        seq = []
        for bar in row["bars"]:
            for ch, _ in bar:
                if not seq or seq[-1] != ch: seq.append(ch)
        p.text(X0 + lblw, y - 15, "  ".join(seq), "DVB", 9.5)
        p.text(X0 + lblw, y - 27, "  ".join(rn(c, cfg) for c in seq), "DV", 7.5, MUTED)
        if row.get("note"):
            p.text(X0 + 8, y - 38, row["note"], "DV", 6.3, MUTED)
        bx = X0 + lblw + chw; prev = None
        for bar in row["bars"]:
            beats = sum(b for _, b in bar); bwid = beats * bw
            p.c.setStrokeColor(INK); p.c.setLineWidth(0.6); p.c.line(bx, y - rowh + 7, bx, y - 17)
            if beats != 4:
                p.text(bx + bwid / 2, y - rowh + 1, f"{beats}/4 bar", "DVB", 6, HexColor("#B3261E"), "c")
            k = 0; pb = None
            for ch, b in bar:
                for j in range(b):
                    sx = bx + bw * (k + 0.5)
                    p.text(sx, y - 34, "/", "DVB", 11, MUTED, "c")
                    if answers and j == 0 and ch != prev:
                        p.text(sx - 3, y - (13 if pb == 1 else 23), ch, "DVB", 7.5, INK)
                    k += 1
                prev = ch; pb = b
            bx += bwid
        p.c.setStrokeColor(INK); p.c.line(bx - 0.5, y - rowh + 7, bx - 0.5, y - 17)
        y -= rowh + 4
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
                 "Each slash is one beat. Write each chord name above the beat where it changes. Most bars have four "
                 "beats. Watch out for the short bar marked 2/4.")
    y = form_strip(p, cfg, y)
    p.text(X0, y, "Line by line", "DVB", 10); y -= 8
    y = map_rows(p, cfg, y, False) - 8
    p.text(X0, y, "Listening tips", "DVB", 10); y -= 14
    for t in ["Tap the beat and count 1 2 3 4 out loud. Listen to the bass: it moves when the chord moves.",
              "Write what you hear in pencil first, then check with the answer key on the next page.",
              "Long chords are where the song breathes. Changes every two beats are where it pushes forward."]:
        y = p.wrap(X0 + 10, y, "•  " + t, W - 2 * X0 - 10, "DV", 8.5) - 2
    p.footer()


def page_song_map_key(p, cfg, num):
    y = p.header(num, "Song map: answer key",
                 "Here's where every chord change falls. " + cfg.get("source", ""))
    y = form_strip(p, cfg, y)
    y = map_rows(p, cfg, y, True) - 8
    if cfg.get("sevenths"):
        p.text(X0, y, "About the 7ths", "DVB", 10)
        p.wrap(X0, y - 14, cfg["sevenths"], W - 2 * X0, "DV", 8.5, MUTED)
    p.footer()


def page_sections_intro(p, cfg, num):
    y = p.header(num, "Working in sections",
                 "Instead of learning the whole song at once, learn it in short sections. In each one the right hand "
                 "stays close to home: shared notes stay put and the other notes move by the smallest step. The next "
                 "pages give each section its own note grid, voice leading grid and harmonic analysis.")
    for s in cfg["sections"]:
        n = s["n"]; bh = 74
        p.c.setFillColor(HexColor(SEC_TINT[n])); p.c.setStrokeColor(HexColor(SEC_EDGE[n])); p.c.setLineWidth(1)
        p.c.roundRect(X0, y - bh, W - 2 * X0, bh, 8, fill=1, stroke=1)
        p.text(X0 + 14, y - 22, f"Section {n}  ·  {s['title']}", "DVB", 13, HexColor(SEC_EDGE[n]))
        p.text(W - X0 - 14, y - 22, s["where"], "DV", 9, MUTED, "r")
        chs = [c["chord"] for c in s["progression"]]
        p.text(X0 + 14, y - 42, "   ".join(chs) + ("   (back to " + chs[0] + ")" if s.get("loop") else ""), "DVB", 11)
        p.text(X0 + 14, y - 56, "   ".join(roman(c, cfg) for c in chs), "DV", 9, MUTED)
        p.wrap(X0 + 14, y - 68, s["note"], W - 2 * X0 - 28, "DV", 8.5, INK)
        y -= bh + 9
    y -= 6
    p.text(X0, y, "How to practice each section", "DVB", 10); y -= 15
    for i, t in enumerate(["Play the section's chords slowly, right hand only, saying the chord names.",
                           "Add the left hand root. Keep both hands relaxed and close to the keys.",
                           "Play it along with the recording, holding each chord for as many beats as your song map shows.",
                           "Link it to the next section: play the last chord of one and the first chord of the next until the join is smooth."]):
        y = p.wrap(X0 + 10, y, f"{i + 1}.  {t}", W - 2 * X0 - 10, "DV", 9) - 3
    p.footer()


def page_together(p, cfg, num):
    y = p.header(num, "Put it together: the whole song",
                 "Every line with the right-hand voicing from its section. Each box is one bar. Play intro, then "
                 "verse and turnaround three times, then verse 4 and the ending. Top, middle and bottom notes are in the voice colors.")
    ptr = {s["n"]: 0 for s in cfg["sections"]}
    prog = {s["n"]: s["progression"] for s in cfg["sections"]}
    last = None
    lblw = 92; area = W - 2 * X0 - lblw
    maxbars = max(len(r["bars"]) for r in cfg["song_map"])
    bw = area / maxbars; rh = 60
    for row in cfg["song_map"]:
        s = row["section"]
        p.c.setFillColor(HexColor(SEC_TINT[s])); p.c.rect(X0, y - rh, W - 2 * X0, rh, fill=1, stroke=0)
        p.c.setFillColor(HexColor(SEC_EDGE[s])); p.c.rect(X0, y - rh, 3, rh, fill=1, stroke=0)
        p.text(X0 + 10, y - 15, row["part"], "DVB", 9)
        p.text(X0 + 10, y - 27, f"Section {s}", "DV", 7.5, HexColor(SEC_EDGE[s]))
        bx = X0 + lblw
        for bar in row["bars"]:
            p.c.setStrokeColor(LINE); p.c.setLineWidth(0.6); p.c.line(bx, y - rh + 4, bx, y - 4)
            sub = bw / len(bar)
            for i, (ch, b) in enumerate(bar):
                cx = bx + 4 + i * sub
                if ch == last:
                    p.text(cx, y - 15, "%", "DV", 9, MUTED); continue
                pr = prog[s]; v = pr[ptr[s] % len(pr)]; ptr[s] += 1; last = ch
                p.text(cx, y - 15, ch, "DVB", 9.5)
                notes = sorted(v["rh"], key=midi)
                for k, n in enumerate(reversed(notes)):
                    p.text(cx, y - 27 - k * 9, n[:-1], "DVB", 7.5, VOICE[2 - k])
                p.text(cx + 11, y - 36, f"LH {v['lh'][:-1]}", "DV", 6, MUTED)
            bx += bw
        y -= rh + 4
    y -= 6
    p.text(X0, y, "Before you play it through", "DVB", 10); y -= 14
    for t in ["Join the sections two at a time (1 into 2, 2 into 3, and so on) before playing everything.",
              "% means keep holding the same chord. Use your song map for the beats.",
              "When it feels easy, play along with the recording all the way through."]:
        y = p.wrap(X0 + 10, y, "•  " + t, W - 2 * X0 - 10, "DV", 8.5) - 2
    p.footer()


def main():
    cfg = json.load(open(sys.argv[1])); out = sys.argv[2]; base = sys.argv[3]
    os.makedirs(out, exist_ok=True)
    # Patched copy of the base script: lets section pages carry their own title.
    src = open(base).read().replace(
        "f\"{cfg['song']}  ·  The song's chords\"",
        "f\"{cfg['song']}  ·  {cfg.get('page_title', 'The song' + chr(39) + 's chords')}\"")
    pbase = os.path.join(out, "_base.py"); open(pbase, "w").write(src)

    def run(sub, c):
        d = os.path.join(out, sub); os.makedirs(d, exist_ok=True)
        jp = os.path.join(d, "config.json"); json.dump(c, open(jp, "w"))
        return subprocess.run([sys.executable, pbase, jp, d], check=True, capture_output=True, text=True).stdout.strip().splitlines()[-1]

    common = {k: cfg[k] for k in ("song", "key", "mode", "year") if k in cfg}
    whole = run("whole", dict(common, loop=False, progression=cfg["chords_in_song"]))
    secs = [run(f"section{s['n']}", dict(common, loop=s.get("loop", False), progression=s["progression"],
                                          page_title=f"Section {s['n']}: {s['title']}"))
            for s in cfg["sections"]]

    extra = os.path.join(out, "extra.pdf"); p = Pages(extra, cfg)
    page_inventory(p, cfg, "A"); page_song_map(p, cfg, "B"); page_song_map_key(p, cfg, "B"); page_sections_intro(p, cfg, "C"); page_together(p, cfg, "D")
    p.c.save()
    ex = PdfReader(extra)

    w = PdfWriter()
    wr = PdfReader(whole)
    for i in (0, 1): w.add_page(wr.pages[i])           # key: scale, triads, inversion runs
    for i in range(4): w.add_page(ex.pages[i])         # chords, song map, answer key, sections
    for f in secs:
        r = PdfReader(f)
        w.add_page(r.pages[2]); w.add_page(r.pages[3])  # grid + harmonic analysis
    w.add_page(ex.pages[4])                             # put it together
    w.add_metadata({"/Title": f"{cfg['song']} - Chord Journey Workbook (Full Song)", "/Author": "Rod Contreras Piano Studio"})
    final = os.path.join(out, f"{cfg['song']} - Chord Journey Workbook (Full Song).pdf")
    w.write(final); print(final)


if __name__ == "__main__":
    main()
