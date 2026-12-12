L = "Eb Bb/D | Cm7 Bb | Eb Bb/D | Cm7 Bb"
SPEC = dict(
    song="The 59th Street Bridge Song", key="Bb",
    source="Chords and bars follow the Simon and Garfunkel's Greatest Hits piano-vocal book.",
    extra_note="The book writes Cm7sus in most bars. Here it is shown as plain Cm7 so the right hand keeps three voices. The book's chord symbol for the second chord is Bb; its left hand plays D under it, so it is written Bb/D here.",
    form=["Intro", "Verse 1", "Verse 2", "Verse 3", "Outro (repeat and fade)"],
    rows=[
        dict(part="Intro", section=1, bars=L, note="no chord symbols in the book; same pattern as the verse"),
        dict(part="Verse, lines 1 and 2", section=1, bars=L),
        dict(part="Verse, lines 3 and 4", section=1, bars=L),
        dict(part="Outro", section=1, bars=L, note="repeat and fade"),
    ],
    full=[("Intro", [0]), ("Verse 1", [1, 2]), ("Verse 2", [1, 2]), ("Verse 3", [1, 2]), ("Outro", [3], "repeat and fade")],
    sections=[
        dict(title="The whole song in four chords", where="Every bar of the song", chords="Eb Bb/D Cm7 Bb", loop=True,
             note="The bass walks down the scale one step at a time: Eb, D, C, Bb. Two beats on each chord, over and over. It starts on IV and ends on I, which is why it always feels like it is strolling home."),
    ],
)
