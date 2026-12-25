# quilt

**A collaborative quilt. One patch each. 256 bytes of SVG, maximum.**

![the quilt](quilt.svg)

Every square above is one file, contributed by one person, and it can be at
most 256 bytes. That's the whole project.

Hover a patch to see whose it is, or [browse all patches by author and byte count](PATCHES.md).

---

## Add yours

1. Fork this repo.
2. Create `patches/<your-github-username>.svg`.
3. Make something in **256 bytes or fewer**, on a `viewBox="0 0 100 100"` canvas.
4. Run `python3 tools/build.py` to check it. No dependencies, Python 3 only.
5. Open a pull request with **just your patch file**.

That's it. Don't commit `quilt.svg` — CI restitches it when your PR merges, and
if everyone committed it every PR would conflict with every other one.

## The rules

A patch must:

- be **≤ 256 bytes** — this is the whole game
- be well-formed XML with `<svg>` as the root element
- carry exactly `viewBox="0 0 100 100"`
- be **entirely self-contained** — no URLs, no external anything

No `<script>`, `<image>`, `<foreignObject>`, `<iframe>`, `<a>`, and no `on*=`
event attributes. `<animate>`, `<animateTransform>` and `<use href="#local">`
are all fair game, and animation is encouraged — the quilt moves.

## Saving bytes

The 256 includes every character in the file, so:

- **You don't need `xmlns`.** It costs 42 bytes and the quilt supplies it. Your
  file won't preview standalone in a browser, but it will render in the quilt.
  Most of the seed patches drop it.
- Drop the `<?xml ?>` declaration entirely.
- `.85` beats `0.85`. `#fff` beats `#ffffff`.
- Path commands don't need separators before a minus: `a15 15 0 0 1-30 0`.
- Lowercase relative path commands (`l`, `c`, `q`, `t`) usually beat absolute.
- `t` continues a `q` curve, `s` continues a `c`. A whole wave is four `t`s.
- Reuse a shape with `<use href="#x">` and a `transform` instead of repeating it.

The current record is `orbit.svg` at 254 bytes, with an animation in it. Beat it.

## Why

Because a constraint that tight makes people clever, and because a quilt that
strangers build together is a nicer thing than any of us would make alone.

## Licence

MIT for the tooling. Every patch stays its author's own work, contributed under
the same MIT terms so the quilt can be shown as a whole.
