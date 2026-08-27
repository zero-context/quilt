#!/usr/bin/env python3
"""Validate every patch and stitch them into quilt.svg.

    python3 tools/build.py              validate, then write quilt.svg
    python3 tools/build.py --validate   validate patches only, write nothing
    python3 tools/build.py --check      also assert quilt.svg is up to date

--validate is what runs on a pull request. It deliberately does NOT check
whether quilt.svg is current, because contributors must never need to commit
quilt.svg: if they did, every concurrent PR would conflict on that one file.
CI rebuilds it on main instead.

No dependencies. A patch is a standalone SVG; the quilt nests each one as a
child <svg> with its own x/y, so every patch keeps its own 0..100 coordinate
space and nothing needs rasterising.
"""
import math
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PATCHES = ROOT / "patches"
OUT = ROOT / "quilt.svg"

MAX_BYTES = 256
CELL = 100
SVG_NS = "http://www.w3.org/2000/svg"

# Anything that could load or execute something from outside the file.
# <animate> and <use> stay allowed: SMIL is half the fun, and a local
# href="#id" is a legitimate way to save bytes. External refs are caught
# separately by EXTERNAL_RE, so neither can reach off the page.
BANNED_TAGS = {"script", "image", "foreignObject", "iframe", "a"}
# Applied to parsed attribute values and text, never to the raw file: the raw
# text contains xmlns="http://www.w3.org/2000/svg", which is a namespace
# declaration rather than a resource load. ElementTree drops those from
# .attrib, so checking after the parse lets a declared xmlns through while
# still catching a real href/url() pointing off the page.
EXTERNAL_RE = re.compile(r"(?:https?:)?//", re.I)
NAME_RE = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?$")


class Invalid(Exception):
    pass


def strip_ns(tag):
    return tag.split("}", 1)[1] if "}" in tag else tag


def validate(path):
    """Return the parsed root element, or raise Invalid with a readable reason."""
    raw = path.read_bytes()

    if len(raw) > MAX_BYTES:
        raise Invalid(f"{len(raw)} bytes — the limit is {MAX_BYTES}. "
                      f"Trim {len(raw) - MAX_BYTES} bytes.")
    if not raw.strip():
        raise Invalid("file is empty")
    if path.suffix != ".svg":
        raise Invalid("must be a .svg file")
    if not NAME_RE.match(path.stem):
        raise Invalid(f"filename '{path.stem}' should be your GitHub username "
                      "(letters, digits and hyphens)")

    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise Invalid(f"not valid UTF-8: {exc}")

    try:
        root = ET.fromstring(text)
    except ET.ParseError as exc:
        raise Invalid(f"not well-formed XML: {exc}")

    if strip_ns(root.tag) != "svg":
        raise Invalid(f"root element is <{strip_ns(root.tag)}>, must be <svg>")

    box = (root.get("viewBox") or "").split()
    if [v.strip() for v in box] != ["0", "0", "100", "100"]:
        raise Invalid('must carry viewBox="0 0 100 100" so it tiles with the rest')

    # xmlns is optional — declaring it costs 42 of your 256 bytes, and the
    # quilt supplies it. If you do declare one, it has to be the SVG one.
    for el in root.iter():
        tag = strip_ns(el.tag)
        if tag in BANNED_TAGS:
            raise Invalid(f"<{tag}> is not allowed — patches must be self-contained")
        if "}" in el.tag and not el.tag.startswith(f"{{{SVG_NS}}}"):
            other = el.tag.split("}", 1)[0].lstrip("{")
            raise Invalid(f"element <{tag}> is in namespace '{other}', not SVG")
        el.tag = f"{{{SVG_NS}}}{tag}"   # normalise so the quilt serialises cleanly

        for key, value in el.attrib.items():
            if strip_ns(key).lower().startswith("on"):
                raise Invalid(f"event handler attribute '{strip_ns(key)}' is not allowed")
            if EXTERNAL_RE.search(value):
                raise Invalid(f"'{strip_ns(key)}' points off the page — "
                              "a patch must be entirely self-contained")
        # Catches url(//host/…) hidden in a <style> body.
        if el.text and EXTERNAL_RE.search(el.text):
            raise Invalid(f"<{tag}> content points off the page — "
                          "a patch must be entirely self-contained")

    return root


def collect():
    if not PATCHES.is_dir():
        raise SystemExit(f"no patches directory at {PATCHES}")
    return sorted(PATCHES.glob("*.svg"), key=lambda p: p.stem.lower())


def build(roots):
    """Nest each patch into one grid SVG. Returns the serialised document."""
    n = len(roots)
    cols = max(1, math.ceil(math.sqrt(n)))
    rows = max(1, math.ceil(n / cols))
    w, h = cols * CELL, rows * CELL

    ET.register_namespace("", SVG_NS)
    # No explicit xmlns here: register_namespace above makes ET emit the
    # default declaration itself, and setting both produces a duplicate
    # attribute that is not well-formed XML.
    quilt = ET.Element(f"{{{SVG_NS}}}svg", {
        "viewBox": f"0 0 {w} {h}",
        "width": str(w),
        "height": str(h),
        "role": "img",
    })
    ET.SubElement(quilt, f"{{{SVG_NS}}}title").text = (
        f"quilt — {n} patch{'es' if n != 1 else ''}")
    ET.SubElement(quilt, f"{{{SVG_NS}}}rect", {
        "width": str(w), "height": str(h), "fill": "#0d1117"})

    for i, (name, root) in enumerate(roots):
        x, y = (i % cols) * CELL, (i // cols) * CELL
        cell = ET.SubElement(quilt, f"{{{SVG_NS}}}svg", {
            "x": str(x), "y": str(y),
            "width": str(CELL), "height": str(CELL),
            "viewBox": "0 0 100 100",
        })
        # Hovering a patch shows whose it is.
        ET.SubElement(cell, f"{{{SVG_NS}}}title").text = f"@{name}"
        for child in list(root):
            cell.append(child)

    # Seams last, so they sit above the patches and read as a quilt rather
    # than one bled-together image.
    seams = ET.SubElement(quilt, f"{{{SVG_NS}}}g", {
        "stroke": "#30363d", "stroke-width": "1", "fill": "none"})
    for i in range(len(roots)):
        ET.SubElement(seams, f"{{{SVG_NS}}}rect", {
            "x": str((i % cols) * CELL), "y": str((i // cols) * CELL),
            "width": str(CELL), "height": str(CELL)})

    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            + ET.tostring(quilt, encoding="unicode") + "\n")


def main(argv):
    validate_only = "--validate" in argv[1:]
    check_only = "--check" in argv[1:]
    paths = collect()
    if not paths:
        print("no patches yet — add one at patches/<your-username>.svg")
        return 0

    roots, failures = [], []
    for p in paths:
        try:
            roots.append((p.stem, validate(p)))
            print(f"  ok    patches/{p.name}  ({p.stat().st_size} bytes)")
        except Invalid as exc:
            failures.append((p.name, str(exc)))
            print(f"  FAIL  patches/{p.name}  {exc}")

    print(f"\n{len(paths)} patch(es); {len(failures)} rejected")
    if failures:
        print("\nnothing was written. Fix the above and run again:")
        for name, why in failures:
            print(f"  patches/{name}: {why}")
        return 1

    if validate_only:
        print("every patch is valid")
        return 0

    doc = build(roots)
    if check_only:
        current = OUT.read_text() if OUT.exists() else None
        if current != doc:
            print("quilt.svg is out of date — run: python3 tools/build.py")
            return 1
        print("quilt.svg is up to date")
        return 0

    OUT.write_text(doc)
    print(f"wrote {OUT.relative_to(ROOT)} ({len(doc)} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
