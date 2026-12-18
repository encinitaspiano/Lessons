#!/usr/bin/env python3
"""Build a 3-level Lesson Challenge page (approved Oct 4, 2026 layout).

Usage:  python3 tools/make_challenge.py content.json [more.json ...]
Writes: <slug>-<YYYY-MM-DD>.html in the repo root (served by GitHub Pages).

content.json schema (ASCII only):
{
  "student": "Ziggy",                      # first name as shown to the student
  "slug": "ziggy",                         # lowercase, letters/hyphens only
  "date": "2026-10-01",
  "date_label": "Thursday, October 1, 2026",
  "action_items": [                        # REQUIRED - rules in tools/ACTION_ITEMS.md. Shown FIRST (above Terms to Know):
    "Jingle Bells: Start at measure 13 ..." #   4-10 short key points / things to work on, one or two
  ],                                       #   lines each; text before the first ": " is shown in bold
  "terms": [                               # "Terms to Know" box, shown right after Action Items. MAX 10 (Dec 17, 2026):
                                           #   only the words this student most needs; skip basics they already know
    {"name": "Staccato", "lang": "Italian", "meaning": "Means \\"detached\\". ...",
     "sym": "",                             # optional: "sharp" | "flat" | "natural" | ""
     "colorshape": ""}                      # optional color-shape note
  ],
  "sections": [                            # detailed lesson summary, in lesson order. MAX 8 sections, one per piece /
                                           #   book / topic, 1-3 short paragraphs each. It is an OPTIONAL REFERENCE now:
                                           #   each section is a click-to-open topic, searchable by song, book or word,
                                           #   so name the piece or book in the heading. Action Items get a "more
                                           #   details" link to the section whose heading shares their label words.
    {"heading": "...", "paragraphs": ["..."], "bullets": ["..."], "note": "optional highlighted box"}
  ],
                                           # (no "practice" list any more - Action Items replaced it, Nov 13, 2026)
  "questions": [                           # Level 2, 10-12 questions, 12 MAX, depending on how much the lesson covered (Dec 17, 2026); 4 options each
    {"q": "...", "o": ["correct", "wrong", "wrong", "wrong"], "a": 0, "e": "why"}
  ],
  "written": ["...", "..."],               # Level 3, 4-6 explain-in-your-own-words prompts
  "wordbank": "sharp, flat, tie, ..."       # music words for Level 3
}
Options are shuffled in the browser, so listing the correct one first is fine.

Layout since Dec 17, 2026 (students found the page too long and wasteful to print):
Action Items first, then Terms to Know, then the detailed summary as click-to-open topics with a
search box. A "Print or save as PDF" button prints Action Items on page 1 and Terms on page 2 using
the full sheet; the detailed summary and the quiz print only if the reader ticks them.
"""
import html, json, pathlib, re, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
TEMPLATE = (ROOT / "tools" / "template.html").read_text()
SYMS = {"sharp": "&#9839;", "flat": "&#9837;", "natural": "&#9675;"}
e = html.escape


STARRED = ("On your practice log, any starred items are ones we didn't get to today... "
           "so make sure you have those ready for next time. We will do those first next week.")


STOP = set("this that with your from then them they have page pages song week play practice start "
           "measure measures first below time times level book".split())


def _words(s):
    return set(w for w in re.findall(r"[a-z0-9']+", s.lower()) if len(w) > 3) - STOP


def _best_section(item, c):
    """Index of the summary section an Action Item belongs to, or None when nothing clearly matches."""
    head = item.partition(": ")[0]
    best, score = None, 0
    for i, s in enumerate(c["sections"]):
        body = " ".join(s.get("paragraphs", []) + s.get("bullets", []) + [s.get("note", "")])
        sc = 3 * len(_words(head) & _words(s["heading"])) + 0.2 * len(_words(item) & _words(s["heading"] + " " + body))
        if sc > score:
            best, score = i, sc
    return best if score >= 3 else None


def action_items(c):
    out = ['<div class="actions">', '    <h3>Action Items</h3>',
           '    <p class="hint">Key points we covered.</p>', '    <ol>']
    for a in c["action_items"]:
        head, sep, rest = a.partition(": ")
        k = _best_section(a, c)
        more = (f' <a class="more screen-only" href="#sec{k}" data-sec="sec{k}">more details</a>'
                if k is not None else '')
        if sep and len(head) <= 45:
            out.append(f'      <li><b>{e(head)}:</b> {e(rest)}{more}</li>')
        else:
            out.append(f'      <li>{e(a)}{more}</li>')
    out += ['    </ol>', f'    <p class="starred"><b>&#9733;</b> {e(STARRED)}</p>', '  </div>']
    return out


def level1(c):
    out = action_items(c) + ['  <div class="terms">', '    <h3>Terms to Know</h3>',
           '    <p class="hint">These are the music words from this lesson. '
           'Some come from Italian, the language of music, so you will see them in music from all over the world.</p>']
    for t in c["terms"]:
        sym = SYMS.get(t.get("sym", ""), "")
        line = '    <div class="term">'
        if sym:
            line += f'<span class="sym">{sym}</span>'
        line += f'<span class="tname">{e(t["name"])}</span><span class="lang">{e(t["lang"])}</span>'
        line += f'\n      <div>{e(t["meaning"])}</div>'
        if t.get("colorshape"):
            line += f'\n      <span class="cs"><b>Color-shape:</b> {e(t["colorshape"])}</span>'
        out.append(line + '</div>')
    out.append('  </div>')
    out += ['  <div class="detail" id="detail">',
            '    <h3>Detailed Lesson Summary <span class="opt-tag">optional reference</span></h3>',
            '    <p class="hint screen-only">You do not need to read all of this. Tap a topic to open it, '
            'or search by song, book or assignment.</p>',
            '    <div class="finder screen-only"><input id="find" type="search" '
            'placeholder="Search: a song, a book, a word..." autocomplete="off">'
            '<button class="mini" id="openAll">Open all</button><button class="mini" id="closeAll">Close all</button></div>',
            '    <p class="hint hidden" id="noHit">Nothing matches that search.</p>']
    for i, s in enumerate(c["sections"]):
        out.append(f'\n  <details class="sec" id="sec{i}"><summary>{e(s["heading"])}</summary>')
        for p in s.get("paragraphs", []):
            out.append(f'  <p>{e(p)}</p>')
        if s.get("bullets"):
            out.append('  <ul>' + ''.join(f'\n    <li>{e(b)}</li>' for b in s["bullets"]) + '\n  </ul>')
        if s.get("note"):
            out.append(f'  <div class="note">{e(s["note"])}</div>')
        out.append('  </details>')
    out.append('  </div>')
    out.append('  <p class="signoff">Keep an open mind and an open heart, and always create with much love.</p>')
    return "\n".join(out)


def build(path):
    c = json.loads(pathlib.Path(path).read_text())
    assert re.fullmatch(r"[a-z-]+", c["slug"]), "slug must be lowercase letters/hyphens"
    assert 4 <= len(c.get("action_items", [])) <= 10, (
        'content JSON needs "action_items": 4-10 short key points / things to work on. '
        "Read tools/ACTION_ITEMS.md, write them from the full transcript, then rebuild. "
        "Do not edit this script or the template to get around it.")
    assert all(len(a) <= 260 for a in c["action_items"]), "keep each Action Item to one or two lines"
    assert 10 <= len(c["questions"]) <= 12, (
        "Level 2 needs 10 to 12 questions, 12 at most (Rod, Dec 17, 2026: 15 was too many). "
        "Use 10 for a lighter lesson and up to 12 when the lesson covered more.")
    assert len(c["terms"]) <= 10, "Terms to Know: 10 at most (Rod, Dec 17, 2026). Drop basics the student already knows."
    assert len(c["sections"]) <= 8, "Detailed summary: 8 sections at most, 1-3 short paragraphs each (Rod, Dec 17, 2026)."
    for q in c["questions"]:
        assert len(q["o"]) == 4 and 0 <= q["a"] < 4 and len(set(q["o"])) == 4, q["q"]
    assert 4 <= len(c["written"]) <= 6, "Level 3 needs 4-6 prompts"
    name = c["student"]
    page = (TEMPLATE
            .replace("__TITLE__", e(f"{name} - Lesson Challenge - {c['date']}"))
            .replace("__H1__", e(f"{name}'s Lesson Challenge"))
            .replace("__DATE_LABEL__", e(c["date_label"]))
            .replace("__LEVEL1__", level1(c))
            .replace("__WORDBANK__", e(c["wordbank"]))
            .replace("__STUDENT_JS__", json.dumps(name))
            .replace("__DATE_JS__", json.dumps(c["date"]))
            .replace("__DATE_LABEL_JS__", json.dumps(c["date_label"]))
            .replace("__QUESTIONS__", json.dumps(c["questions"], indent=1, ensure_ascii=True))
            .replace("__WRITTEN__", json.dumps(c["written"], indent=1, ensure_ascii=True)))
    left = re.findall(r"__[A-Z0-9_]+__", page)
    assert not left, f"unfilled placeholders: {left}"
    page.encode("ascii")  # raises if any non-ASCII slipped in
    out = ROOT / f"{c['slug']}-{c['date']}.html"
    out.write_text(page, encoding="ascii")
    return out


if __name__ == "__main__":
    for p in sys.argv[1:]:
        print(build(p))
