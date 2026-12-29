import json, os, re, sys, tempfile, time, unittest
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "lib"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import still  # nothing here reaches the desktop
from hotiron import pages, serve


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

    def test_the_page_as_its_agent_left_it_is_kept_for_good(self):
        first = self.page.read_bytes()
        for n in range(12):
            self.save([{"op": "add", "nid": "h-hi", "text": f"note {n}", "title": "Hi", "ts": f"2026-12-17 10:{n:02}"}])
        kept = [f.read_bytes() for f in sorted(next((pages.state_home() / "backups").iterdir()).iterdir())]
        self.assertEqual((len(kept), kept[0]), (9, first)); self.assertIn(b"note 10", kept[-1])

    def test_no_page_can_hold_the_list_up(self):
        for bit in ("<title", "<title ", "<title>", "<script", "<script ", "<script>", "<!--", "<", "<link ", '<title "', "<title '\"></title>", "<script>function tag()", " ", '<h1 a="'):
            with self.subTest(bit):
                raw = (bit * (200_000 // len(bit))).encode(); begun = time.time()
                pages.scan(raw.decode()); pages.find_notes_js(raw.decode()); pages.title_and_words(self.page, raw); pages.kind_of(self.page, raw); serve.FILE_URL.sub(b"", raw)
                pages.set_attr(f"<script {raw.decode()}>", "data-rev", "1")
                self.assertLess(time.time() - begun, 3)

    def test_a_tag_ends_where_a_browser_ends_it(self):
        find = lambda s: [(i["tag"], s[i["start"]:i["end"]]) for i in pages.scan(s)[0]]
        self.assertEqual(find('<script data-a="x > y" id=n>{}</script>'), [('<script data-a="x > y" id=n>', "{}")])
        self.assertEqual(find("""<script id=it's>{}</script><script id="b">1</script>"""), [("<script id=it's>", "{}"), ('<script id="b">', "1")], "an apostrophe inside a bare value quotes nothing")
        self.assertEqual(find("<title-bar>x</title-bar><script id=n>{}</script>"), [("<script id=n>", "{}")], "a page's own element isn't a title")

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
        kept = list((Path(self.dir.name) / "state/hotiron/backups").rglob("*.html"))
        self.assertEqual([k.read_bytes() for k in kept], [before])

    def test_a_link_is_never_written_through(self):
        link = Path(self.dir.name) / "link.html"; link.symlink_to(self.page)
        with self.assertRaises(ValueError):
            pages.save_loose(link, [{"op": "add", "nid": "h-hi", "text": "x"}], self.anchors, "l", False, True)

    def test_what_looks_like_a_notes_block_but_is_not_is_left_alone(self):
        for start in ('<script type="application/json" id="report-notes-cache">{"a":1}</script>', '<script type="application/json" data-id="report-notes">{"a":1}</script>',
                      '<!-- <script id="report-notes">{"a":1}</script> -->', """<script>var s='<script id="report-notes">{}';</script>"""):
            self.page.write_text("<meta charset=utf-8><h1>Hi</h1>" + start + "</body>")
            self.save([{"op": "add", "nid": "h-hi", "text": "x", "title": "Hi", "ts": "t"}])
            self.assertIn(start, self.page.read_text()); self.assertEqual(pages.read_notes(self.page.read_bytes())[0]["h-hi"][0]["text"], "x")

    def test_the_end_of_the_body_inside_a_script_is_not_the_end(self):
        code = '<script>const end = "</body>"; /* <!-- */</script>'
        self.page.write_text("<h1>Hi</h1>" + code + "<p>after")
        self.save([{"op": "add", "nid": "h-hi", "text": "x", "title": "Hi", "ts": "t"}])
        self.assertTrue(self.page.read_text().startswith("<h1>Hi</h1>" + code + "<p>after<script"))

    def test_a_note_reads_the_same_whatever_letters_the_page_uses(self):
        self.page.write_bytes("<meta charset=windows-1252><h1>Hi</h1>caf\u00e9</body>".encode("cp1252"))
        self.save([{"op": "add", "nid": "h-hi", "text": "caf\u00e9 \u201cyes\u201d", "title": "Hi", "ts": "t"}])
        block = re.search(rb'id="report-notes"[^>]*>(.*?)</script', self.page.read_bytes(), re.S)[1]
        self.assertEqual(json.loads(block.decode("cp1252"))["h-hi"][0]["text"], "caf\u00e9 \u201cyes\u201d")
        self.page.write_bytes("<h1>Hi</h1>".encode("utf-16"))
        with self.assertRaises(pages.Refused):
            self.save([{"op": "add", "nid": "h-hi", "text": "x", "title": "Hi", "ts": "t"}])

    def test_a_rewrite_in_the_last_instant_wins(self):
        real, theirs = pages.exchange, b"<h1>Hi</h1>rewritten</body>"
        def late(a, b):
            if not late.done:
                late.done = True; self.page.write_bytes(theirs)
            return real(a, b)
        late.done = False; pages.exchange = late; self.addCleanup(setattr, pages, "exchange", real)
        with self.assertRaises(pages.Refused) as e:
            self.save([{"op": "add", "nid": "h-hi", "text": "x", "title": "Hi", "ts": "t"}])
        self.assertEqual((e.exception.kind, self.page.read_bytes()), ("Changed", theirs))
        self.assertEqual(sorted(os.listdir(self.page.parent)), ["page.html", "state"])

    def test_title(self):
        self.assertEqual(pages.title_and_words(self.page, self.page.read_bytes())[0], "A & B")



class Label(unittest.TestCase):
    """What the reader last did with a page lives on its notes block's own tag, and nowhere else."""
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory(); self.addCleanup(self.dir.cleanup)
        os.environ["XDG_STATE_HOME"] = self.dir.name + "/state"

    def copy(self, name, source):
        p = Path(self.dir.name) / name; p.write_bytes(source.read_bytes()); return p

    def test_a_label_changes_only_the_notes_tag_and_comes_off_to_the_byte(self):
        for d in ("current-pristine", "concur-era-pristine", "b689671-saved", "hostile-text", "two-islands"):
            page = self.copy(d + ".html", HERE / "notes-format" / d / "brief.html"); before = page.read_bytes()
            pages.label(page, "sent to Claude, 3 notes, 2026-12-17 14:02 UTC", False)
            after = page.read_bytes()
            isl = pages.find_island(before.decode("latin-1"), "report-notes")
            self.assertEqual(after[:isl["at"]], before[:isl["at"]], d)
            self.assertEqual(after[-(len(before) - isl["start"]):], before[isl["start"]:], d)
            self.assertEqual(pages.read_notes(after), pages.read_notes(before), d)
            self.assertEqual(pages.authored(after), pages.authored(before), d)
            self.assertEqual(pages.read_label(after), "sent to Claude, 3 notes, 2026-12-17 14:02 UTC")
            pages.label(page, "done, 2026-12-17 14:03 UTC", False)
            self.assertEqual(pages.read_label(page.read_bytes()), "done, 2026-12-17 14:03 UTC")
            self.assertEqual(page.read_bytes().count(b"data-label"), 1)
            pages.label(page, None, False)
            self.assertEqual(page.read_bytes(), before, d)

    def test_a_note_saved_afterwards_keeps_the_label(self):
        d = HERE / "notes-format/current-pristine"
        page = self.copy("brief.html", d / "brief.html")
        pages.label(page, "done, 2026-12-17 14:02 UTC", False)
        edits, anchors = json.loads((d / "edits.json").read_text()), json.loads((d / "anchors.json").read_text())
        new = pages.plan(page.read_bytes(), edits["edits"], anchors, "brief.html", True, edits["rev"])
        self.assertEqual(pages.read_label(new), "done, 2026-12-17 14:02 UTC")
        self.assertEqual(pages.read_notes(new), pages.read_notes((d / "expected.html").read_bytes()))

    def test_a_built_brief_keeps_its_label_through_its_own_save(self):
        from hotiron import brief_format as fmt, reading
        page = self.copy("brief.html", HERE / "pages/brief.html")
        pages.label(page, "sent to Codex, 1 note, 2026-12-17 14:02 UTC", False)
        text = page.read_text()
        self.assertEqual(pages.kind_of(page, page.read_bytes()), "brief", "the label must not change what the page is")
        anchor = next(iter(fmt.Page(text).targets))
        changed = reading.plan_note_edits(text, [{"op": "add", "anchor": anchor, "note": {"text": "More", "ts": "2026-12-17 14:05"}}], fmt)
        self.assertEqual(pages.read_label(changed.encode()), "sent to Codex, 1 note, 2026-12-17 14:02 UTC")
        self.assertEqual(fmt.notes(changed)[1][anchor], [{"text": "More", "ts": "2026-12-17 14:05"}])

    def test_a_plain_page_that_never_took_a_note_is_given_its_blocks(self):
        page = Path(self.dir.name) / "plain.html"; page.write_bytes(b"<!doctype html><title>T</title><p>one</p></body></html>")
        pages.label(page, "done, 2026-12-17 14:02 UTC", True)
        raw = page.read_bytes()
        self.assertEqual(pages.read_label(raw), "done, 2026-12-17 14:02 UTC"); self.assertEqual(pages.read_notes(raw), ({}, {}))
        self.assertTrue(raw.startswith(b"<!doctype html><title>T</title><p>one</p>") and raw.endswith(b"</body></html>"))

    def test_odd_names_are_written_safely_and_read_back(self):
        page = self.copy("brief.html", HERE / "notes-format/current-pristine/brief.html")
        odd = 'sent to "Zoë" <b> & co, 1 note, 2026-12-17 14:02 UTC'
        pages.label(page, odd, False)
        tag = pages.find_island(page.read_bytes().decode("latin-1"), "report-notes")["tag"]
        self.assertTrue(tag.isascii()); self.assertNotIn("<b>", tag)
        self.assertEqual(pages.read_label(page.read_bytes()), odd)

    def test_a_page_with_no_notes_block_refuses_and_is_left_alone(self):
        page = self.copy("none.html", HERE / "notes-format/no-island/brief.html"); before = page.read_bytes()
        with self.assertRaises(pages.Refused):
            pages.label(page, "done, 2026-12-17 14:02 UTC", False)
        self.assertEqual(page.read_bytes(), before)

class Rebuilt(unittest.TestCase):
    """A built brief the agent rebuilds while the person is writing on it: their notes still reach the file."""
    def setUp(self):
        from hotiron import brief_format as fmt
        self.dir = tempfile.TemporaryDirectory(); self.addCleanup(self.dir.cleanup)
        self.page = Path(self.dir.name) / "brief.html"; self.page.write_bytes((HERE / "pages/brief.html").read_bytes())
        text = self.page.read_text()
        self.meta, self.anchor = fmt.island(text, "brief-meta")[1], next(iter(fmt.Page(text).targets))

    def save(self, revision, edits):
        session = {"session": "s1", "document": self.meta["id"], "revision": revision, "host": "browser", "method": 1, "targets": [], "gaps": []}
        return pages.save_brief(self.page, {"format": 1, "reading": session, "note_edits": edits})

    def add(self, anchor, text):
        return {"op": "add", "anchor": anchor, "note": {"text": text, "ts": "2026-12-21 14:50"}}

    def test_notes_written_on_the_version_before_a_rebuild_are_saved(self):
        from hotiron import brief_format as fmt
        before = self.page.read_bytes()
        got = self.save("sha256:" + "0" * 64, [self.add(self.anchor, "Push the bell jar line")])
        self.assertEqual(got["state"], "saved"); self.assertNotIn("lost", got)
        self.assertEqual(fmt.notes(self.page.read_text())[1][self.anchor], [{"text": "Push the bell jar line", "ts": "2026-12-21 14:50"}])
        self.assertEqual(pages.authored(self.page.read_bytes()), pages.authored(before), "only the notes block moved")
        self.assertEqual(fmt.island(self.page.read_text(), "report-reading")[1], fmt.island(before.decode(), "report-reading")[1], "the old version's reading time is set aside")

    def test_a_note_on_a_passage_the_rebuild_removed_is_handed_back_not_dropped(self):
        from hotiron import brief_format as fmt
        gone = self.add("sec-not-there-any-more", "Keep the helmet visor")
        got = self.save("sha256:" + "0" * 64, [gone, self.add(self.anchor, "Yes")])
        self.assertEqual(got["lost"], [gone])
        self.assertEqual(fmt.notes(self.page.read_text())[1], {self.anchor: [{"text": "Yes", "ts": "2026-12-21 14:50"}]})

    def test_a_reading_for_the_current_version_still_goes_through_the_strict_path(self):
        from hotiron import reading
        with self.assertRaises(reading.ReadingError):  # the same version, so a note on a missing passage is refused as before
            self.save(self.meta["revision"], [self.add("sec-not-there-any-more", "x")])


if __name__ == "__main__":
    unittest.main()
