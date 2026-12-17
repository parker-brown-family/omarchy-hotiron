import json, os, sys, tempfile, unittest
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "lib"))
from artifactory import pages


class NotesFormat(unittest.TestCase):
    """Every case the notes format pins, to the byte."""


def case(d):
    def run(self):
        raw = (d / "brief.html").read_bytes()
        edits, anchors, want = (json.loads((d / f).read_text()) for f in ("edits.json", "anchors.json", "expect.json"))
        args = (edits["edits"], anchors, want["notes_file"], want["concur_support"] == "supported", edits["rev"])
        if want["refuse"]:
            with self.assertRaises(pages.Refused) as e:
                pages.plan(raw, *args)
            self.assertEqual(e.exception.kind, want["refuse"])
            return
        new = pages.plan(raw, *args)
        self.assertEqual(new, (d / "expected.html").read_bytes())
        self.assertEqual(pages.authored(new), pages.authored(raw), "a note changed the page's own fingerprint")
    return run


for d in sorted((HERE / "notes-format").iterdir()):
    setattr(NotesFormat, "test_" + d.name.replace("-", "_"), case(d))


class Plain(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory(); self.addCleanup(self.dir.cleanup)
        os.environ["XDG_STATE_HOME"] = self.dir.name + "/state"
        self.page = Path(self.dir.name) / "page.html"
        self.page.write_bytes(b"<!doctype html>\r\n<title>A &amp; B</title><h1>Hi</h1>\xff<p>one</p></body></html>")
        self.anchors = [{"nid": "h-hi", "title": "Hi"}]

    def save(self, edits):
        pages.save_loose(self.page, edits, self.anchors, "page.html", False, True)

    def test_a_note_lands_in_the_file_and_every_other_byte_stays(self):
        before = self.page.read_bytes()
        self.save([{"op": "add", "nid": "h-hi", "text": "</script> ok", "title": "Hi", "ts": "2026-12-17 10:00"}])
        after = self.page.read_bytes()
        self.assertEqual(pages.read_notes(after)[0]["h-hi"][0]["text"], "</script> ok")
        head = before.index(b"</body>")
        self.assertTrue(after.startswith(before[:head]) and after.endswith(before[head:]))
        self.assertEqual(pages.authored(before), pages.authored(after))
        self.assertEqual(pages.kind_of(self.page, after), "plain")

    def test_a_note_someone_else_wrote_meanwhile_is_kept(self):
        one = {"text": "mine", "title": "Hi", "ts": "2026-12-17 10:00"}
        two = {"text": "theirs", "title": "Hi", "ts": "2026-12-17 10:01"}
        self.save([{"op": "add", "nid": "h-hi", **one}]); self.save([{"op": "add", "nid": "h-hi", **two}])
        gone = pages.diff({"notes": {"h-hi": [one]}, "concurs": {}}, {"notes": {}, "concurs": {}})
        self.save(gone)
        self.assertEqual([n["text"] for n in pages.read_notes(self.page.read_bytes())[0]["h-hi"]], ["theirs"])

    def test_the_file_before_each_write_is_kept(self):
        before = self.page.read_bytes()
        self.save([{"op": "add", "nid": "h-hi", "text": "x", "title": "Hi", "ts": "t"}])
        kept = list((Path(self.dir.name) / "state/artifactory/backups").rglob("*.html"))
        self.assertEqual([k.read_bytes() for k in kept], [before])

    def test_a_link_is_never_written_through(self):
        link = Path(self.dir.name) / "link.html"; link.symlink_to(self.page)
        with self.assertRaises(ValueError):
            pages.save_loose(link, [{"op": "add", "nid": "h-hi", "text": "x"}], self.anchors, "l", False, True)

    def test_title(self):
        self.assertEqual(pages.title_and_words(self.page, self.page.read_bytes())[0], "A & B")


if __name__ == "__main__":
    unittest.main()
