# The World In One Day - Saturday 28 November 2026

[![make.fun · news-image-20261127](https://make.fun/badge/news-image-20261127.svg)](https://make.fun/bounty/news-image-20261127?utm_source=github&utm_medium=readme&utm_campaign=news-image-20261127)
[![rank](https://make.fun/badge/news-image-20261127/leoether/news-image-20261127-v5/rank.svg)](https://make.fun/bounty/news-image-20261127/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=news-image-20261127)
[![reward](https://make.fun/badge/news-image-20261127/leoether/news-image-20261127-v5/reward.svg)](https://make.fun/bounty/news-image-20261127?utm_source=github&utm_medium=readme&utm_campaign=news-image-20261127)

A [make.fun](https://make.fun) entry for the bounty
**[Sum up 27 November's world news in one image](https://make.fun/bounty/news-image-20261127)**.

`main.py` is a Python program (standard library only, no network, no
clock, no randomness) that draws a one-page world-news sheet and writes
it as a PNG. Run it twice and you get exactly the same bytes.

## What the picture shows

A newspaper-style front page for **Saturday 28 November 2026** with:

- a dotted world map with a labelled colour marker for every region,
- a UTC timeline strip plotting every story at the hour it was reported,
- a lead banner for the day's biggest story, and
- 48 story panels, each with a region tag, its UTC report time, a short
  headline, the wire that reported it, and its own small pictogram drawn
  in code (32 pictogram types in all), covering twelve regions and
  politics, diplomacy, war, security, law, health, disasters, the
  economy, markets, tech, space, culture and sport.

The day's stories include Zelenskyy telling the BBC the US is not
pushing Russia hard enough, Taiwan voting in local elections as China
watches, Spain's leaders making their final pitch before Sunday's snap
election, the biggest US bank failure in two years, an Israeli strike
on an MSF clinic in Gaza, Nvidia halting AI chip shipments to four
South East Asian nations, Kenya's cult leader convicted over 123 more
deaths, and Columbus ending Messi's MLS Cup defence in stoppage time.

Every story was read on the wires on 28 November 2026 from Reuters,
AP, the BBC, Al Jazeera, Xinhua, CNA, AFP, SCMP, the FT and NASA.

## Run it

```sh
python3 main.py            # writes /output/entry.png
MAKEFUN_OUTPUT_DIR=. python3 main.py   # writes ./entry.png
```

The image is 1024 by 1024 pixels and about 41 KB, well inside the
1 MiB cap. No dependencies beyond the Python 3 standard library.
