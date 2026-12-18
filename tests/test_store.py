import os, sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))
from hotiron import pages
from hotiron.store import Store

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

    def test_two_threads_counting_at_once_both_get_every_pile(self):
        import threading
        for i, status in enumerate(("new", "sent", "done", "done")):
            self.s.add(self.write(f"p{i}.html", f"<title>Page {i}</title>"), status=status)
        right, wrong, stop = self.s.counts(), [], threading.Event()
        def count():
            while not stop.is_set():
                got = self.s.counts()
                if got != right:
                    wrong.append(got)
        t = threading.Thread(target=count); t.start()
        try:
            for _ in range(2000):
                if self.s.counts() != right:
                    wrong.append("main")
        finally:
            stop.set(); t.join()
        self.assertEqual(wrong, [])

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
        self.assertIn("And add tax", m["text"]); self.assertNotIn("Too high", m["text"]); self.assertIn("Only what was added since the last send", m["text"])

    def test_an_answer_is_handed_over_once(self):
        id = self.s.add(self.page)["id"]
        sent = self.s.send(id, "hello", [])
        got = []
        self.assertEqual(Store().take(id, "listener", got.extend), 1); self.assertEqual(got, ["hello"])
        self.assertEqual(self.s.take(id, "news", got.extend), 0); self.assertEqual(got, ["hello"])
        self.assertFalse(self.s.hold(sent), "it was already taken, so it must not be said to be held")

    def test_an_unclaimed_answer_waits(self):
        id = self.s.add(self.page)["id"]
        self.assertTrue(self.s.hold(self.s.send(id, "hello", [])))
        self.assertEqual([p["id"] for p in self.s.untaken()], [id])
        got = []; self.s.take(id, "news", got.extend); self.assertEqual(got, ["hello"])
        self.assertEqual(self.s.untaken(), [])

    def test_an_answer_that_could_not_be_written_out_is_not_delivered(self):
        id = self.s.add(self.page)["id"]
        sent = self.s.send(id, "hello", [])
        def broken(_): raise BrokenPipeError
        with self.assertRaises(BrokenPipeError):
            self.s.take(id, "listener", broken)
        self.assertEqual(self.s.one("select state from sends where id=?", sent)["state"], "waiting")

    def test_an_answer_left_by_a_window_closed_while_sending_is_found(self):
        id = self.s.add(self.page)["id"]
        self.s.send(id, "hello", []); self.assertEqual(self.s.untaken(), [])
        self.s.db.execute("update sends set made=made-60"); self.assertEqual([p["id"] for p in self.s.untaken()], [id])

    def test_every_note_can_be_read_without_touching_what_was_sent(self):
        id = self.s.add(self.page)["id"]; self.note()
        m = self.s.compose(id); self.s.send(id, m["text"], m["keys"])
        self.assertIn("Too high", self.s.compose(id, every=True)["text"]); self.assertIsNone(self.s.compose(id))

    def test_listening_means_a_live_process_that_looked_lately(self):
        id = self.s.add(self.page)["id"]
        self.assertFalse(self.s.listening(id))
        self.s.listen(id); self.assertTrue(self.s.listening(id))
        self.s.db.execute("update listeners set started='0'"); self.assertFalse(self.s.listening(id))

    def test_waiting_goes_on_while_the_list_is_busy(self):
        id = self.s.add(self.page)["id"]
        other = Store(); other.db.execute("begin immediate"); self.addCleanup(other.db.close)
        self.s.db.execute("pragma busy_timeout=50")
        self.assertEqual(self.s.take(id, "listener", None), 0, "a look with nothing there must not need the lock")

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

    def test_a_page_whose_notes_cannot_be_read_still_comes_in(self):
        p = self.write("odd.html", '<title>Odd</title><script type="application/json" id="report-notes">@@NOTES@@</script></body>')
        self.assertEqual(self.s.add(p, known=True)["title"], "Odd")

    def test_only_pages(self):
        with self.assertRaises(ValueError): self.s.add(self.write("run.sh", "rm"))


if __name__ == "__main__":
    unittest.main()
