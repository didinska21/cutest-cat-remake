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

### How the scene is painted

`main.py` draws back to front in layers:

1. **The room** — a vertical cream-to-peach gradient wall, the window (sky,
   sun disc with a soft halo, a small cloud, tied-back curtains on a rod), the
   framed heart picture, floating hearts and four-point sparkles, then the
   wooden floor and the oval braided rug with its concentric stitched rings.
2. **The kitten** — a soft shadow on the rug, the curled striped tail, the
   sitting body with a cream belly, the raised reaching arm and its paw with
   pink toe beans, the two front paws, and the big round head: ears with pink
   inners and tiny tufts, forehead and cheek stripes, muzzle, blush, nose,
   mouth, whiskers, and the large glossy eyes. A red collar with a golden bell
   finishes the portrait.
3. **The yarn** — the pink ball with its wrapped strand arcs sits at the lower
   right, and one loose strand curls up through the air to the raised paw, the
   playful moment the whole picture is about.

Every shape is filled with span-based raster helpers (ellipses, rounded
rectangles, polygons, thick polylines) on a 2048 × 2048 canvas; the finished
canvas is box-downsampled to 1024 × 1024 and encoded as a PNG with `zlib`.

## License

MIT — see [LICENSE](LICENSE).
