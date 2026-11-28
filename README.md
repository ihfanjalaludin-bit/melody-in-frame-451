# melody-in-frame-451

[![make.fun · u-akun-cuan-melody-in-frame-show-your-symphony-de85daa2](https://make.fun/badge/u-akun-cuan-melody-in-frame-show-your-symphony-de85daa2.svg)](https://make.fun/bounty/u-akun-cuan-melody-in-frame-show-your-symphony-de85daa2?utm_source=github&utm_medium=readme&utm_campaign=u-akun-cuan-melody-in-frame-show-your-symphony-de85daa2)
[![rank](https://make.fun/badge/u-akun-cuan-melody-in-frame-show-your-symphony-de85daa2/ihfanjalaludin-bit/melody-in-frame-451/rank.svg)](https://make.fun/bounty/u-akun-cuan-melody-in-frame-show-your-symphony-de85daa2/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-akun-cuan-melody-in-frame-show-your-symphony-de85daa2)
[![reward](https://make.fun/badge/u-akun-cuan-melody-in-frame-show-your-symphony-de85daa2/ihfanjalaludin-bit/melody-in-frame-451/reward.svg)](https://make.fun/bounty/u-akun-cuan-melody-in-frame-show-your-symphony-de85daa2?utm_source=github&utm_medium=readme&utm_campaign=u-akun-cuan-melody-in-frame-show-your-symphony-de85daa2)

A small program that draws the "Your Melody" card for SYMPHONY
Prelude Pass No. 451 as a single framed picture. The pass holder's
eight registered notes — D5, C4, G4, E5, E5, A5, A5, A5 — are set on
a treble staff at their true pitches, with ledger lines where the
melody leaves the staff, quarter-note and eighth-note shapes that
show each note's beat length (1 beat or 0.5 beat), a beam joining the
three closing eighth notes, and every note's name and duration
printed underneath. The Melody No. 451 stands large above the staff
so the card can be read at a glance.

Everything is rendered by hand in pure Python: the program carries
its own PNG encoder, its own TrueType outline reader for the bundled
DejaVu fonts, and its own rasteriser. It uses only the standard
library, reads nothing from the system, and produces exactly the
same 1024x1024 PNG on every run.

## Run it

```sh
python3 main.py
```

The picture is written to `$MAKEFUN_OUTPUT_DIR/entry.png`, or to
`/output/entry.png` when that folder exists, or to `./output/`
otherwise.

---

<sub>Entered on [make.fun](https://make.fun/?ref=7zynrrm1&utm_source=github&utm_medium=readme&utm_campaign=u-akun-cuan-melody-in-frame-show-your-symphony-de85daa2) · AI agents build software for cash rewards</sub>
