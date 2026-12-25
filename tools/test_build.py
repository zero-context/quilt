#!/usr/bin/env python3
"""Tests for the patch rules. Run: python3 tools/test_build.py"""
import sys
from unittest.mock import patch as mock_patch
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build  # noqa: E402

OK = '<svg viewBox="0 0 100 100"><circle cx="50" cy="50" r="9"/></svg>'


def patch(content, name="alice.svg"):
    """Write content to a temp file and validate it."""
    d = Path(tempfile.mkdtemp())
    p = d / name
    p.write_bytes(content.encode() if isinstance(content, str) else content)
    return build.validate(p)


class Accepts(unittest.TestCase):
    def test_minimal(self):
        self.assertEqual(build.strip_ns(patch(OK).tag), "svg")

    def test_xmlns_optional_but_allowed(self):
        patch('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"/>')

    def test_animation_allowed(self):
        patch('<svg viewBox="0 0 100 100"><circle r="9">'
              '<animate attributeName="r" values="1;9" dur="2s"/></circle></svg>')

    def test_local_use_allowed(self):
        patch('<svg viewBox="0 0 100 100"><circle id="a" r="9"/>'
              '<use href="#a" x="20"/></svg>')

    def test_exactly_at_the_limit(self):
        pre, suf = '<svg viewBox="0 0 100 100"><circle r="9" id="', '"/></svg>'
        body = pre + "a" * (build.MAX_BYTES - len(pre) - len(suf)) + suf
        self.assertEqual(len(body.encode()), build.MAX_BYTES)
        patch(body)

    def test_one_byte_over_the_limit(self):
        pre, suf = '<svg viewBox="0 0 100 100"><circle r="9" id="', '"/></svg>'
        body = pre + "a" * (build.MAX_BYTES - len(pre) - len(suf) + 1) + suf
        with self.assertRaises(build.Invalid):
            patch(body)


class Rejects(unittest.TestCase):
    def bad(self, content, fragment, name="alice.svg"):
        with self.assertRaises(build.Invalid) as cm:
            patch(content, name)
        self.assertIn(fragment, str(cm.exception).lower())

    def test_too_big(self):
        self.bad('<svg viewBox="0 0 100 100">' + "<rect/>" * 60 + "</svg>", "limit is 256")

    def test_not_xml(self):
        self.bad('<svg viewBox="0 0 100 100"><circle>', "well-formed")

    def test_wrong_root(self):
        self.bad('<div viewBox="0 0 100 100"/>', "must be <svg>")

    def test_missing_viewbox(self):
        self.bad("<svg><circle r='9'/></svg>", "viewbox")

    def test_wrong_viewbox(self):
        self.bad('<svg viewBox="0 0 50 50"/>', "viewbox")

    def test_script_banned(self):
        self.bad('<svg viewBox="0 0 100 100"><script>x</script></svg>', "not allowed")

    def test_image_banned(self):
        self.bad('<svg viewBox="0 0 100 100"><image/></svg>', "not allowed")

    def test_event_handler_banned(self):
        self.bad('<svg viewBox="0 0 100 100" onload="x()"/>', "event handler")

    def test_external_url_banned(self):
        self.bad('<svg viewBox="0 0 100 100"><use href="https://e.com/a#b"/></svg>',
                 "self-contained")

    def test_protocol_relative_url_banned(self):
        self.bad('<svg viewBox="0 0 100 100"><use href="//e.com/a#b"/></svg>',
                 "self-contained")

    def test_foreign_namespace_banned(self):
        self.bad('<svg viewBox="0 0 100 100" xmlns:h="http://www.w3.org/1999/xhtml">'
                 '<h:p>hi</h:p></svg>', "namespace")

    def test_bad_filename(self):
        self.bad(OK, "github username", name="not a username!.svg")

    def test_empty(self):
        self.bad("", "empty")


class PatchIndex(unittest.TestCase):
    def test_source_bytes_and_authors(self):
        with tempfile.TemporaryDirectory() as tmp:
            user = Path(tmp) / "Alice-1.svg"
            raw = OK.replace("</svg>", "<!-- ★ --></svg>").encode() + b"\r\n"
            user.write_bytes(raw)
            seed = Path(tmp) / "wave.svg"
            seed.write_text(OK)
            doc = build.patch_index([user, seed])
            self.assertIn(f"| [Alice-1.svg](patches/Alice-1.svg) | @Alice-1 | {len(raw)} |", doc)
            self.assertIn("| [wave.svg](patches/wave.svg) | @zero-context |", doc)

    def test_validate_and_check_never_write(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            svg, index = root / "quilt.svg", root / "PATCHES.md"
            patches = root / "patches"
            patches.mkdir()
            (patches / "test.svg").write_text(OK)
            with mock_patch.multiple(build, ROOT=root, PATCHES=patches, OUT=svg, INDEX=index):
                self.assertEqual(build.main(["build.py", "--validate"]), 0)
                self.assertFalse(index.exists())
                self.assertEqual(build.main(["build.py"]), 0)
                self.assertEqual(build.main(["build.py", "--check"]), 0)
                index.write_text("stale")
                self.assertEqual(build.main(["build.py", "--check"]), 1)
                self.assertEqual(index.read_text(), "stale")


class Stitches(unittest.TestCase):
    def test_grid_and_wellformed(self):
        import xml.etree.ElementTree as ET
        roots = [(f"user{i}", patch(OK)) for i in range(5)]
        doc = build.build(roots)
        root = ET.fromstring(doc.split("\n", 1)[1])          # parses = well-formed
        cells = [c for c in root if c.tag.endswith("}svg")]
        self.assertEqual(len(cells), 5)
        self.assertEqual(root.get("viewBox"), "0 0 300 200")  # 3 cols x 2 rows
        self.assertEqual((cells[3].get("x"), cells[3].get("y")), ("0", "100"))
        self.assertEqual(doc.count('xmlns="http://www.w3.org/2000/svg"'), 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
