V1 = "Em | Em | D | Em | Em"
V2 = "G | Em | G:1 A:2 | Em | Em | Em | Em"
V3 = "Em | G | G F#m Em | D | D"
SPEC = dict(
    song="Scarborough Fair/Canticle", key="E", mode="dorian",
    scale_fingering={"rh": [1, 2, 3, 1, 2, 3, 4, 5], "lh": [5, 4, 3, 2, 1, 3, 2, 1]},
    source="Chords and bars follow the Simon and Garfunkel's Greatest Hits piano-vocal book.",
    extra_note="This song is in three: every bar has 3 beats. Its scale is E Dorian: E minor with a raised 6th, C sharp. That one note is why A is a major chord here, and it gives the tune its old, open sound. The songbook prints one sharp and writes each C sharp in by hand.",
    form=["Intro", "Verse 1", "Verse 2", "Verse 3", "Verse 4", "Verse 5"],
    rows=[
        dict(part="Intro", section=1, meter=3, bars="Em | Em | Em | Em", note="no chord symbols in the book; the left hand plays an E minor pattern"),
        dict(part="Verse, line 1", section=1, meter=3, bars=V1),
        dict(part="Verse, line 2", section=2, meter=3, bars=V2, note="the herbs line"),
        dict(part="Verse, line 3", section=3, meter=3, bars=V3),
        dict(part="Verse, line 4", section=4, meter=3, bars="Em | D:2 Em | D Em D | Em | Em | Em | Em"),
        dict(part="Last verse, line 4", section=4, meter=3, bars="Em | D:2 Em | D Em D | Em | Em | Em:2 D | Em", note="hold the last chord"),
    ],
    full=[("Intro", [0]), ("Verse 1", [1, 2, 3, 4]), ("Verse 2", [1, 2, 3, 4]), ("Verse 3", [1, 2, 3, 4]),
          ("Verse 4", [1, 2, 3, 4]), ("Verse 5", [1, 2, 3, 5], "the ending")],
    sections=[
        dict(title="The opening line", where="Line 1 of every verse, and the intro", chords="Em D Em", loop=False,
             note="Em steps down to D and straight back. D is the VII chord, one whole step below home."),
        dict(title="The herbs line", where="Line 2 of every verse", chords="G Em G A Em", loop=False,
             note="G is the relative major. Then A major appears with its C sharp: the bright Dorian note of the scale you warmed up with."),
        dict(title="The third line", where="Line 3 of every verse", chords="Em G F#m Em D", loop=False,
             note="From G the chords step down one beat at a time: G, F#m, Em, and land on D."),
        dict(title="The last line", where="Line 4 of every verse", chords="Em D Em D Em", loop=False,
             note="Em and D trade places quickly, a beat or two each, before the long Em that ends the verse."),
    ],
)
