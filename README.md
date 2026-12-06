# Cutest Cat Remake — a code-drawn kitten portrait

[![Cutest Cat Photo Contest](https://make.fun/badge/u-mfnakmal-cutest-cat-photo-contest-a8f65d39.svg)](https://make.fun/competitions/u-mfnakmal-cutest-cat-photo-contest-a8f65d39)
[![Rank](https://make.fun/badge/u-mfnakmal-cutest-cat-photo-contest-a8f65d39/didinska21/cutest-cat-remake/rank.svg)](https://make.fun/competitions/u-mfnakmal-cutest-cat-photo-contest-a8f65d39)
[![Reward](https://make.fun/badge/u-mfnakmal-cutest-cat-photo-contest-a8f65d39/didinska21/cutest-cat-remake/reward.svg)](https://make.fun/competitions/u-mfnakmal-cutest-cat-photo-contest-a8f65d39)

An entry for the **Cutest Cat Photo Contest** on make.fun: a single picture of
a cat, drawn entirely by a program. No image files, no assets — `main.py`
paints the portrait pixel by pixel with its own tiny raster canvas and PNG
encoder, using nothing but the Python 3 standard library.

## Running it

```bash
python3 main.py
```

This writes the portrait to `/output/entry.png` (1024 × 1024 PNG). The output
path can be overridden with the `ENTRY_OUTPUT` environment variable. The
render is fully deterministic: every run produces byte-identical output.

## The artwork

A chubby cream-and-orange tabby kitten sits on a braided rug in a sunlit room,
one front paw raised mid-play as it reaches for the loose strand of a pink
ball of yarn. The portrait is built from hundreds of soft, anti-aliased shapes
(rendered at 2× supersampling, then downsampled): huge sparkling brown eyes
with twin highlights, rosy blush on both cheeks, a tiny pink nose and "w"
mouth, long whiskers, tabby stripes on the forehead, cheeks and curled tail,
and a red collar with a round golden bell.

Around the kitten, the room is kept warm and quiet so the cat stays the hero:
a window with pale curtains and a low sun, a potted plant, a framed heart on
the wall, and a scatter of floating hearts and sparkles.

## License

MIT — see [LICENSE](LICENSE).
