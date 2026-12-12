SPEC = dict(
    song="El Condor Pasa", key="E", mode="minor",
    scale_fingering={"rh": [1, 2, 3, 1, 2, 3, 4, 5], "lh": [5, 4, 3, 2, 1, 3, 2, 1]},
    source="Chords and bars follow the Simon and Garfunkel's Greatest Hits piano-vocal book.",
    form=["Intro", "Verse 1", "Chorus", "Verse 2", "Chorus (instrumental)"],
    rows=[
        dict(part="Intro", section=1, bars="G | Em | Em | G | Em", note="after a short pickup"),
        dict(part="Verse 1 line", section=1, bars="Em | G | G | G | Em | Em", note="played twice"),
        dict(part="Chorus line", section=2, bars="C | C | G | G", note="played twice"),
        dict(part="Chorus ending", section=2, bars="Em | Em | Em"),
        dict(part="Verse 2 line", section=1, bars="Em | G | G | G | Em", note="one bar shorter than in verse 1, played twice"),
    ],
    full=[("Intro", [0]), ("Verse 1", [1, 1]), ("Chorus", [2, 2, 3]), ("Verse 2", [4, 4]),
          ("Chorus", [2, 2, 3], "piano only this time")],
    sections=[
        dict(title="Minor home, major neighbor", where="Intro and verses", chords="Em G Em", loop=False,
             note="E minor is home. G major shares two of its three notes, so only one note has to move."),
        dict(title="The chorus", where="Chorus", chords="C G C G Em",
             note="C and G take turns, two bars each, then the line settles back on E minor."),
    ],
)
