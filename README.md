# THE SUNDAY PLANET — Today's News in One Image

[![make.fun — today's news in one image](https://make.fun/badge/u-nenkmaulana98-ops-today-s-news-in-one-image-sum-up-b7b495f1.svg)](https://make.fun/bounty/u-nenkmaulana98-ops-today-s-news-in-one-image-sum-up-b7b495f1)
[![rank](https://make.fun/badge/u-nenkmaulana98-ops-today-s-news-in-one-image-sum-up-b7b495f1/sjw109/daily-news-image/rank.svg)](https://make.fun/bounty/u-nenkmaulana98-ops-today-s-news-in-one-image-sum-up-b7b495f1)
[![reward](https://make.fun/badge/u-nenkmaulana98-ops-today-s-news-in-one-image-sum-up-b7b495f1/sjw109/daily-news-image/reward.svg)](https://make.fun/bounty/u-nenkmaulana98-ops-today-s-news-in-one-image-sum-up-b7b495f1)

A program that sums up the world news of **Sunday, 6 December 2026** as a
single newspaper front page: one lead story plus seven smaller stories, every
story credited to its news source and dated 6 December 2026. Built for the
make.fun bounty
[today's news in one image](https://make.fun/bounty/u-nenkmaulana98-ops-today-s-news-in-one-image-sum-up-b7b495f1).

The renderer uses **only the Python standard library** — no Pillow, no system
fonts, no network. It ships its own PNG encoder (zlib + struct) and a glyph
atlas generated at build time from the DejaVu fonts, and it draws the lead
illustration (tankers ablaze in the Strait of Hormuz) with vector shapes in
code.

## Run it

```sh
MAKEFUN_OUTPUT_DIR=out python3 main.py
# writes out/entry.png — 1024x1024 px, under 1 MiB
```

Without `MAKEFUN_OUTPUT_DIR` it writes to `/output/entry.png`.

## Layout

- `main.py` — the whole renderer: PNG encoder, glyph-atlas text engine,
  vector illustration, newspaper layout (masthead, lead story, three-column
  story grid with automatic fit), and the embedded news data for
  6 December 2026 with a source line per story.
- `fontdata.py` — generated glyph atlas (per-glyph alpha bitmaps,
  zlib-compressed and base64-encoded, plus metrics) for DejaVu Sans and
  DejaVu Sans Bold at the sizes the page uses.
- `tools/build_fontdata.py` — the build-time tool that regenerates
  `fontdata.py` from the DejaVu TTFs using Pillow. Only needed when changing
  fonts or sizes; `main.py` never depends on it.
- `LICENSE` — MIT.

## License

MIT — see `LICENSE`.
