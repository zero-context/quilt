# Contributing

One patch per person. Name it after your GitHub username:
`patches/<your-username>.svg`.

## Checklist

- [ ] The file is **256 bytes or fewer** (`wc -c patches/yours.svg`)
- [ ] Root element is `<svg>` with `viewBox="0 0 100 100"`
- [ ] Nothing loads from outside the file
- [ ] `python3 tools/build.py` says `ok`
- [ ] The PR contains **only** your patch file

## Running the checks

```bash
python3 tools/build.py --validate   # check every patch, write nothing
python3 tools/build.py              # check, then rebuild quilt.svg locally
```

No dependencies. Python 3.8+.

## Previewing

If you kept the `xmlns` declaration, open the file directly in a browser.

If you dropped it to save bytes — worth doing, it's 42 of your 256 — the file
won't render standalone. Run `python3 tools/build.py` and open `quilt.svg`
instead, which is the real thing anyway.

## What gets a PR rejected

Only the rules above, all enforced by CI, all with a message telling you what
to fix. There is no taste test: if it fits in 256 bytes and it's self-contained,
it goes in the quilt.

The one human judgement is content — anything hateful, or a deliberate attempt
to impersonate someone else's patch, gets closed.

## Second patch?

Sure, but land your first one and let a few others in ahead of you.
`patches/<username>-2.svg` is fine.
