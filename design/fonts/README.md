# Fonts

Fraunces (Medium, SemiBold) for titles and DM Sans (Regular, Medium, SemiBold, Bold, Italic) for everything else. Both families are under the SIL Open Font License 1.1. The license texts are `OFL-Fraunces.txt` and `OFL-DMSans.txt` in this folder. Ship them with any app build that embeds the files.

`ShipporiMincho-Medium-latin.ttf` (license `OFL-ShipporiMincho.txt`) stays only as the source the Oura Lab wordmark is outlined from by `tools/build_marks.py`. The wordmark is unchanged. The app does not package this file and no screen is set in it.

Source: the official Google Fonts repository, `ofl/fraunces` and `ofl/dmsans` (variable fonts). The files here are static instances cut from those variable fonts with `fonttools`, then subset to Basic Latin, Latin-1, Latin Extended-A, general punctuation and the minus sign (U+2212):

- Fraunces is pinned at `wght` 500 and 600, `SOFT` 50, `WONK` 0 and `opsz` 30, which suits titles from 20 to 32 sp.
- DM Sans is pinned at `wght` 400, 500, 600 and 700 (and an italic at 400) with `opsz` 14.
- Hinting is removed, and the kerning, ligature and case features are kept.

The Google Fonts builds of both families draw proportional lining figures and carry no `tnum`, `pnum` or `lnum` feature. The type scale still names those features, so a build of the families that has them picks them up. Until then a column of numbers is right aligned and does not rely on equal digit widths.
