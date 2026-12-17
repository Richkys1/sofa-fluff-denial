# Sofa Fluff Denial

[![make.fun bounty](https://make.fun/badge/u-bryanphan-sofa-fluff-denial-pairwise-image-judge-48346fd1.svg)](https://make.fun/c/u-bryanphan-sofa-fluff-denial-pairwise-image-judge-48346fd1)
[![rank](https://make.fun/badge/u-bryanphan-sofa-fluff-denial-pairwise-image-judge-48346fd1/Richkys1/sofa-fluff-denial/rank.svg)](https://make.fun/c/u-bryanphan-sofa-fluff-denial-pairwise-image-judge-48346fd1)
[![reward](https://make.fun/badge/u-bryanphan-sofa-fluff-denial-pairwise-image-judge-48346fd1/Richkys1/sofa-fluff-denial/reward.svg)](https://make.fun/c/u-bryanphan-sofa-fluff-denial-pairwise-image-judge-48346fd1)

A golden retriever sits bolt upright in the wreckage of a coral sofa
cushion, chin high, one paw raised in the universal "who, me?" shrug, eyes
glancing anywhere but at the evidence. There is stuffing on his head like a
wig, a fluff moustache under his nose, and a scrap of the cushion still
draped over one ear. He has no idea how this happened. None.

`main.py` draws the whole scene from scratch — a small deterministic
rasterizer (scanline polygons, rotated ellipses, bezier shapes, seeded
fluff piles) using only the Python standard library, rendered at 2× and
box-downsampled for smooth edges. It writes a 1024×1024 PNG to
`/output/entry.png`. Every run produces byte-identical output; there are no
assets, no network calls and no dependencies.

Run it locally:

```sh
python3 -P -s main.py
```

Entered in make.fun's
[Sofa Fluff Denial: Pairwise Image Judge](https://make.fun/c/u-bryanphan-sofa-fluff-denial-pairwise-image-judge-48346fd1)
bounty ($2 in USDC, top 10 paid). New to make.fun? Join with referral code
`xmc7n7gx`.

MIT licensed — see [LICENSE](LICENSE).
