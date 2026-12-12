#!/usr/bin/env python3
"""Turn a short song spec into the song.json that build_song_workbook.py and beat_blocks.py read.

Usage: songkit.py SPEC.py OUT_song.json

SPEC.py defines a dict called SPEC:
  song, key (major keys), source, form (list of words),
  rows: list of dicts {part, section, bars, note?}. bars is a string, bars split by "|", each bar a
        list of chords; "Ab:2 Db Ab" means Ab for 2 beats, then 1 beat each (a lone chord fills the bar;
        chords with no count share what is left equally). Row option meter (default 4).
  full: list of (label, [row indexes]) or (label, [row indexes], note): the whole song in order.
  sections: list of dicts {title, where, chords "Eb Ab Db Ab", loop?, note}.
  extra_note: optional sentence added to the 7th chord note (for example what was simplified).

Voicings follow the studio rules: three right-hand voices everywhere; triads use all three notes;
7th chords use 3rd, 5th and 7th (the left hand has the root); each chord takes the position nearest
to the one before it. Left hand plays the root (or the slash bass) low, in octave 2.
"""
import json, sys, importlib.util

LET = "CDEFGAB"; NAT = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
MAJ = [0, 2, 4, 5, 7, 9, 11]; MIN = [0, 2, 3, 5, 7, 8, 10]; DOR = [0, 2, 3, 5, 7, 9, 10]
ROM = ["I", "II", "III", "IV", "V", "VI", "VII"]
QUALS = {"": (4, 7, None), "m": (3, 7, None), "dim": (3, 6, None), "aug": (4, 8, None),
         "7": (4, 7, 10), "m7": (3, 7, 10), "maj7": (4, 7, 11), "m7b5": (3, 6, 10), "dim7": (3, 6, 9)}


def pc(name):
    return (NAT[name[0]] + name[1:].count("#") - name[1:].count("b")) % 12


def split(sym):
    """'Eb7/G' -> ('Eb', '7', 'G'); 'F#dim' -> ('F#', 'dim', None)."""
    body, _, bass = sym.partition("/")
    i = 1
    while i < len(body) and body[i] in "b#": i += 1
    assert body[i:] in QUALS, f"chord quality not supported: {sym}"
    return body[:i], body[i:], (bass or None)


def spell(root, letter_steps, semis):
    """Note name `letter_steps` letters above root that sounds `semis` semitones above it."""
    L = LET[(LET.index(root[0]) + letter_steps) % 7]
    d = (pc(root) + semis - NAT[L]) % 12
    if d > 6: d -= 12
    return L + ("#" * d if d > 0 else "b" * -d)


def tones(sym):
    root, q, _ = split(sym)
    t3, t5, t7 = QUALS[q]
    out = [root, spell(root, 2, t3), spell(root, 4, t5)]
    if t7 is not None: out.append(spell(root, 6, t7))
    return out


def roman(sym, key, mode="major"):
    root, q, _ = split(sym)
    d = (LET.index(root[0]) - LET.index(key[0])) % 7
    off = (pc(root) - pc(key) - {"minor": MIN, "dorian": DOR}.get(mode, MAJ)[d]) % 12
    if off > 6: off -= 12
    r = ROM[d]
    if q in ("m", "dim", "m7", "m7b5", "dim7"): r = r.lower()
    r = ("#" * off if off > 0 else "b" * -off) + r
    return r + {"dim": "°", "aug": "+", "7": "7", "m7": "7", "maj7": "maj7", "m7b5": "ø7", "dim7": "°7"}.get(q, "")


def midi_of(name, octave):
    return 12 * (octave + 1) + NAT[name[0]] + name[1:].count("#") - name[1:].count("b")


def candidates(sym):
    """Every close three-note right-hand position of the chord between C4 and A5."""
    t = tones(sym)
    use = t[1:] if len(t) == 4 else t          # 7th chords: 3rd, 5th, 7th
    if len(t) == 4 and "/" in sym:             # 7th chord over another chord tone: the right hand keeps the root instead
        b = sym.split("/")[1]
        pcs = lambda n: (NAT[n[0]] + n[1:].count("#") - n[1:].count("b")) % 12
        if pcs(b) != pcs(t[0]) and any(pcs(b) == pcs(x) for x in t):
            use = [x for x in t if pcs(x) != pcs(b)]
    out = []
    for rot in range(3):
        order = use[rot:] + use[:rot]
        for o in (3, 4, 5):
            notes = []; last = None
            for nm in order:
                oo = o
                while last is not None and midi_of(nm, oo) <= last: oo += 1
                notes.append((nm, oo)); last = midi_of(nm, oo)
            ms = [midi_of(*n) for n in notes]
            if ms[0] >= 60 and ms[-1] <= 77 and ms[-1] - ms[0] <= 11: out.append(notes)
    return out


def voice(sym, prev):
    cs = candidates(sym)
    def cost(c):
        ms = [midi_of(*n) for n in c]; cen = sum(ms) / 3
        if prev is None: return abs(cen - 68)
        pm = [midi_of(*n) for n in prev]
        return sum(abs(a - b) for a, b in zip(ms, pm)) + 0.35 * abs(cen - 68)
    return min(cs, key=cost)


def fingers(notes):
    ms = [midi_of(*n) for n in notes]; a, b = ms[1] - ms[0], ms[2] - ms[1]
    return [1, 2, 5] if (a <= 4 and b >= 5) else [1, 3, 5]


def bass(sym):
    root, _, b = split(sym)
    return b or root


def place_bass(names):
    """Put one section's bass notes in the low register so they sit as close together as they can
    (one hand position when possible). Returns {name: (octave, finger or None)}."""
    best = None
    for low in names:
        for o in (1, 2):
            m0 = midi_of(low, o)
            if not 31 <= m0 <= 45: continue          # lowest note between G1 and A2
            put = {}
            for nm in names:
                oo = o
                while midi_of(nm, oo) < m0: oo += 1
                put[nm] = oo
            span = max(midi_of(n, put[n]) for n in names) - m0
            score = (max(0, m0 + span - 48), span, abs(m0 - 38))   # nothing above C3 if it can be helped
            if best is None or score < best[0]: best = (score, put)
    put = best[1]
    dn = {n: put[n] * 7 + LET.index(n[0]) for n in names}
    lo = min(dn.values())
    fits = max(dn.values()) - lo <= 5                # five fingers, or one thumb reach
    return {n: (put[n], (max(1, 5 - (dn[n] - lo)) if fits else None)) for n in names}


def parse_bars(s, meter=4):
    bars = []; row_meter = meter
    for bar in s.split("|"):
        toks = bar.split()
        if not toks: continue
        meter = row_meter
        if toks[0].endswith("/"): meter = int(toks[0][:-1]); toks = toks[1:]   # "2/ F" = a two-beat bar
        fixed = [(t.split(":")[0], int(t.split(":")[1]) if ":" in t else None) for t in toks]
        left = meter - sum(b for _, b in fixed if b); free = [1 for _, b in fixed if b is None]
        each = left // len(free) if free else 0
        assert not free or each * len(free) == left, f"beats don't add up in bar: {bar}"
        row = [[c, b or each] for c, b in fixed]
        assert sum(b for _, b in row) == meter, f"bar is not {meter} beats: {bar}"
        bars.append(row)
    return bars


MODE = ["major"]


def item(sym, notes, key, lh):
    return {"chord": sym, "rh": [n + str(o) for n, o in notes], "rh_fingers": fingers(notes),
            "lh": bass(sym) + str(lh[0]), "lh_finger": lh[1], "roman": roman(sym, key, MODE[0])}


def compile_spec(S):
    key = S["key"]; MODE[0] = S.get("mode", "major")
    rows = [dict(part=r["part"], section=r["section"], bars=parse_bars(r["bars"], r.get("meter", 4)),
                 **({"note": r["note"]} if r.get("note") else {})) for r in S["rows"]]
    sections = []; first_voicing = {}; first_lhf = {}
    for n, s in enumerate(S["sections"], 1):
        syms = s["chords"].split()
        lf = place_bass(sorted({bass(c) for c in syms}))
        prog, prev = [], None
        for c in syms:
            v = voice(c, prev); prev = v
            prog.append(item(c, v, key, lf[bass(c)]))
            first_voicing.setdefault(c, v); first_lhf.setdefault(c, lf[bass(c)])
        sections.append({"n": n, "title": s["title"], "where": s["where"], "loop": bool(s.get("loop")),
                         "note": s["note"], "progression": prog})
    order = []
    for r in rows:
        for bar in r["bars"]:
            for c, _ in bar:
                if c not in order: order.append(c)
    missing = [c for c in order if c not in first_voicing]
    assert not missing, f"chords in the song map that no section practices: {missing}"
    inventory = [item(c, first_voicing[c], key, first_lhf[c]) for c in order]
    sev = [c for c in order if len(tones(c)) == 4]
    slash = [c for c in order if split(c)[2]]
    notes7 = ""
    if sev:
        notes7 = (", ".join(sev[:-1]) + " and " + sev[-1] if len(sev) > 1 else sev[0]) + \
                 (" are 7th chords." if len(sev) > 1 else " is a 7th chord.") + \
                 " Left hand plays the root. Right hand plays the 3rd, 5th and 7th, with no root."
    s7 = [c for c in sev if split(c)[2]]
    if s7:
        notes7 += f" In {s7[0]} the left hand takes the note after the slash, so the right hand keeps the root."
    if slash:
        notes7 += (" " if notes7 else "") + "A chord written like " + slash[0] + " means: play the chord before the slash, with the note after the slash in the left hand."
    if S.get("extra_note"): notes7 += (" " if notes7 else "") + S["extra_note"]
    full = [dict(label=f[0], rows=f[1], **({"note": f[2]} if len(f) > 2 else {})) for f in S["full"]]
    out = {"song": S["song"], "key": key, "mode": MODE[0], **({"scale_fingering": S["scale_fingering"]} if S.get("scale_fingering") else {}), "year": S.get("year", 2026), "source": S["source"],
           "romans": {c: roman(c, key, MODE[0]) for c in order},
           "chords_in_song": inventory, "sevenths": notes7,
           "left_hand_tip": S.get("left_hand_tip", "Left hand plays one low note per chord. Where a section fits under one hand position, the fingers are shown. "
                                                 "Where no finger is shown the hand has to move: keep it close and use what is comfortable."),
           "form": S["form"], "song_map": rows, "full_song": full,
           "beat_map_subtitle": S.get("beat_map_subtitle", "Every block is one beat. A solid block is a chord change. " + S["source"]),
           "beat_map_footnote": notes7 if len(notes7) < 150 else "", "sections": sections}
    return out


if __name__ == "__main__":
    spec = importlib.util.spec_from_file_location("spec", sys.argv[1]); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    json.dump(compile_spec(m.SPEC), open(sys.argv[2], "w"), indent=1, ensure_ascii=False)
    print(sys.argv[2])
