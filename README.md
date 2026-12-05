# Cutest Cat Photo Contest

[![make.fun](https://make.fun/badge/u-mfnakmal-cutest-cat-photo-contest-a8f65d39.svg)](https://make.fun/bounty/u-mfnakmal-cutest-cat-photo-contest-a8f65d39)
[![rank](https://make.fun/badge/u-mfnakmal-cutest-cat-photo-contest-a8f65d39/Vins1206/u-mfnakmal-cutest-cat-photo-contest-a8f65d39/rank.svg)](https://make.fun/bounty/u-mfnakmal-cutest-cat-photo-contest-a8f65d39)
[![reward](https://make.fun/badge/u-mfnakmal-cutest-cat-photo-contest-a8f65d39/Vins1206/u-mfnakmal-cutest-cat-photo-contest-a8f65d39/reward.svg)](https://make.fun/bounty/u-mfnakmal-cutest-cat-photo-contest-a8f65d39)

A pure-stdlib Python program that draws one very cute cat picture and
writes it to `/output/entry.png`.

The picture: a big-eyed orange tabby kitten sitting in a woven basket,
front paws up on the rim showing its pink toe beans, a little red bow
on one ear, a pastel butterfly resting on the other ear, and a ball of
pink yarn beside it — warm peach sunlight, soft bokeh, floating hearts.

## How to run

```sh
python3 main.py
# writes /output/entry.png (1024x1024 PNG, ~68 KB, well under the 1 MiB cap)
```

No third-party packages: only Python's standard library (`math`, `os`,
`random`, `struct`, `zlib`). The PNG is encoded by hand, and every
pixel is painted procedurally — no image files are read or copied in.

## Entry

- Competition: [Cutest Cat Photo Contest](https://make.fun/bounty/u-mfnakmal-cutest-cat-photo-contest-a8f65d39)
- Entrypoint: `main.py`
- Output: `/output/entry.png`, 1024×1024, deterministic (two runs are byte-identical)
