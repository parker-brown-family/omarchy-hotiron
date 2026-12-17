import os, sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))
from artifactory import pages
from artifactory.store import Store

NOTE = {"op": "add", "nid": "h-price", "text": "Too high", "title": "Price", "ts": "2026-12-17 10:00"}


class Stack(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup)
        os.environ["XDG_STATE_HOME"] = d.name + "/state"
        self.dir, self.s = Path(d.name), Store()
        self.page = self.write("price.html", "<title>Price list</title><h2>Price</h2><p>forty dollars</p></body>")

    def write(self, name, text):
        p = self.dir / name; p.write_text(text); return p

    def note(self, **kw):
        pages.save_loose(self.page, [{**NOTE, **kw}], [{"nid": "h-price", "title": "Price"}], "price.html", False, True)
        self.s.look(self.s.find(self.page)["id"])

    def test_found_by_a_word_inside_the_page(self):
        a = self.s.add(self.page, ask="Pick a price")
        for q in ("forty", "dollar", "pick pri", "price.html"):
            self.assertEqual([r["id"] for r in self.s.listing(query=q)], [a["id"]], q)
        self.assertEqual(self.s.listing(query='forty" OR NEAR('), [])

    def test_only_new_notes_are_sent(self):
        id = self.s.add(self.page)["id"]
        self.assertIsNone(self.s.compose(id))
        self.note()
        self.assertEqual(self.s.get(id)["unsent"], 1)
        m = self.s.compose(id); self.s.send(id, m["text"], m["keys"])
        self.assertEqual((self.s.get(id)["status"], self.s.get(id)["unsent"]), ("sent", 0))
        self.assertIsNone(self.s.compose(id))
        self.note(text="And add tax", ts="2026-12-17 10:05")
        m = self.s.compose(id)
        self.assertIn("And add tax", m["text"]); self.assertNotIn("Too high", m["text"]); self.assertIn("after 1 you already have", m["text"])

    def test_an_answer_is_handed_over_once(self):
        id = self.s.add(self.page)["id"]
        sent = self.s.send(id, "hello", [])
        self.assertEqual(Store().take(id, "listener"), ["hello"])
        self.assertEqual(self.s.take(id, "news"), [])
        self.assertFalse(self.s.hold(sent), "it was already taken, so it must not be said to be held")

    def test_an_unclaimed_answer_waits(self):
        id = self.s.add(self.page)["id"]
        self.assertTrue(self.s.hold(self.s.send(id, "hello", [])))
        self.assertEqual(self.s.take(id, "news"), ["hello"])

    def test_listening_means_a_live_process_that_looked_lately(self):
        id = self.s.add(self.page)["id"]
        self.assertFalse(self.s.listening(id))
        self.s.listen(id); self.assertTrue(self.s.listening(id))
        self.s.db.execute("update listeners set started='0'"); self.assertFalse(self.s.listening(id))

    def test_handing_over_again_brings_it_back(self):
        id = self.s.add(self.page, ask="one")["id"]
        self.s.set_status(id, "done")
        self.assertEqual(self.s.add(self.page)["status"], "new")
        self.assertEqual(self.s.get(id)["ask"], "one")

    def test_a_follow_up_closes_the_page_it_follows(self):
        id = self.s.add(self.page)["id"]
        self.s.add(self.write("two.html", "<title>Two</title>"), follows=self.page)
        self.assertEqual(self.s.get(id)["status"], "done")

    def test_a_note_is_not_a_rewrite_but_a_rebuild_is(self):
        id = self.s.add(self.page)["id"]
        self.note(); self.page.write_text(self.page.read_text().replace("forty", "fifty"))
        self.assertTrue(self.s.look(id)); self.assertFalse(self.s.look(id))

    def test_only_pages(self):
        with self.assertRaises(ValueError): self.s.add(self.write("run.sh", "rm"))


if __name__ == "__main__":
    unittest.main()
