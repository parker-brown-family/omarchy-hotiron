"""Getting words into an agent's prompt, and never claiming more than the other side said."""
import json, os, socket, subprocess, sys, tempfile, threading, time, unittest
from pathlib import Path
from unittest import mock
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import still  # nothing here reaches the desktop
from hotiron import doors
from hotiron.desk import Desk
from hotiron.store import Store, started

PAGE = {"window": "", "session": "", "pane": "", "seat": "", "pid": 0, "pid_started": ""}


class Doors(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup); self.dir = Path(d.name)

    def test_an_agent_says_where_it_lives(self):
        self.assertEqual(doors.seat({"HERDR_PANE_ID": "w1:p2", "HERDR_SOCKET_PATH": "/s"}), {"herdr": {"pane": "w1:p2", "socket": "/s"}})
        self.assertEqual(doors.seat({"T3CODE_THREAD_ID": "t"}), {"t3": {"thread": "t"}})
        self.assertEqual(doors.seat({"TMUX": "/tmp/s,12,0", "TMUX_PANE": "%3"}), {"tmux": {"pane": "%3", "socket": "/tmp/s"}})
        self.assertEqual(doors.seat({}), {})

    def test_nowhere_known_is_refused(self):
        self.assertEqual(doors.deliver(PAGE, "k", "hi")["state"], "refused")

    def test_a_terminal_delight_that_is_closed_is_refused(self):
        with mock.patch.dict(os.environ, XDG_RUNTIME_DIR=str(self.dir)):
            got = doors.deliver({**PAGE, "window": "1", "session": "c"}, "k", "hi")
        self.assertEqual((got["state"], got["code"]), ("refused", "gone"))

    def test_herdr_and_t3(self):
        for seat, argv in (({"herdr": {"pane": "p", "socket": ""}}, ["herdr", "agent", "prompt", "p", "hi"]), ({"t3": {"thread": "t"}}, ["t3", "thread", "send", "t", "-"])):
            for code, state in ((0, "delivered"), (1, "refused"), (None, "unknown")):
                with mock.patch.object(doors, "run", return_value=(code, "", "agent_blocked")) as run:
                    self.assertEqual(doors.deliver({**PAGE, "seat": json.dumps(seat)}, "k", "hi")["state"], state)
                self.assertEqual(run.call_args[0][0], argv)

    def test_tmux_puts_the_words_in_but_never_presses_enter(self):
        sock, out = self.dir / "t", self.dir / "got"
        tm = lambda *a: subprocess.run(["tmux", "-S", str(sock), *a], capture_output=True, text=True, env={k: v for k, v in os.environ.items() if k not in ("TMUX", "TMUX_PANE")})
        self.addCleanup(tm, "kill-server")
        tm("-f", "/dev/null", "new-session", "-d", "-x", "80", "-y", "20", f"stty raw; printf '\\033[?2004h'; exec dd bs=1 of={out} 2>/dev/null"); time.sleep(.6)
        at = {"pane": tm("list-panes", "-F", "#{pane_id}").stdout.strip(), "socket": str(sock)}
        pid = int(tm("list-panes", "-F", "#{pane_pid}").stdout); page = {**PAGE, "seat": json.dumps({"tmux": at}), "pid": pid, "pid_started": started(pid)}
        self.assertEqual(doors.deliver({**page, "pid": os.getpid(), "pid_started": started(os.getpid())}, "k", "x")["state"], "refused", "another program has that pane")
        got = doors.deliver(page, "k", "one; two"); time.sleep(.5)
        self.assertEqual(got["state"], "delivered"); self.assertIn("Enter there", got["why"])
        self.assertEqual(out.read_bytes(), b"\x1b[200~one; two\x1b[201~")
        tm("respawn-pane", "-k", "-t", at["pane"], f"stty raw; exec dd bs=1 of={out} 2>/dev/null"); time.sleep(.6)
        pid = int(tm("list-panes", "-F", "#{pane_pid}").stdout); page.update(pid=pid, pid_started=started(pid))
        got = doors.deliver(page, "k", "one\ntwo"); time.sleep(.5)
        self.assertEqual((got["state"], out.read_bytes()), ("refused", b""), "a program that didn't ask for pastes would get an Enter at every line's end")
        tm("respawn-pane", "-k", "-t", at["pane"], "bash --norc"); time.sleep(.6)
        self.assertEqual(doors.deliver(page, "k", "rm -rf x")["state"], "refused", "a shell would run it")

    def test_terminal_delight_hanging_up_is_not_a_refusal(self):
        for said, state in (("", "unknown"), ('{"state": "deliv', "unknown"), ("err unknown command", "refused"), ('{"state":"waiting"}', "waiting")):
            with mock.patch.object(doors, "delight", return_value=("/s", 1)), mock.patch.object(doors, "line", return_value=said):
                self.assertEqual(doors.deliver({**PAGE, "window": "1", "session": "c"}, "k", "hi")["state"], state, said)

    def test_a_state_this_hotiron_doesnt_know_is_kept_never_queued_for_ever(self):
        with mock.patch.object(doors, "delight", return_value=("/s", 1)), mock.patch.object(doors, "line", return_value='{"state":"accepted"}'):
            got = doors.deliver({**PAGE, "window": "1", "session": "c"}, "k", "hi")
        self.assertEqual((got["state"], got["code"]), ("refused", "unknown_state"))

    def test_going_to_an_agent_terminal_delight_cant_name_brings_its_window(self):
        with mock.patch.object(doors, "delight", return_value=("/s", 7)), mock.patch.object(doors, "focus", return_value=True) as focus:
            self.assertEqual(doors.go({**PAGE, "window": "1"}), (True, ""))
        focus.assert_called_once_with(7)

    def test_a_second_press_while_an_agent_opens_opens_no_second_agent(self):
        d, _, id = self.desk()
        from hotiron import agent
        gate, opened = threading.Event(), []
        def slow(*a):
            opened.append(a); gate.wait(5); return {"said": "Opening", "good": True}
        with mock.patch.object(agent, "open_agent", side_effect=slow):
            first = threading.Thread(target=d.act, args=({"do": "agent", "id": id, "pickup": True},)); first.start()
            time.sleep(0.3)
            self.assertEqual(d.act({"do": "agent", "id": id, "pickup": True})["good"], False)
            gate.set(); first.join(5)
            self.assertEqual(d.act({"do": "agent", "id": id})["good"], True, "once it has opened, the button works again")
        self.assertEqual(len(opened), 2)

    def desk(self):
        home = mock.patch.dict(os.environ, XDG_STATE_HOME=str(self.dir)); home.start(); self.addCleanup(home.stop); d = Desk()
        self.addCleanup(d.http.server_close); self.addCleanup(d.store.db.close); d.copy = lambda text: None
        f = self.dir / "p.html"; f.write_text("<title>P</title>")
        return d, f, d.store.add(f, who={"agent": "Claude", "session": "a", "window": "1", "pane": "2"})["id"]

    def test_notes_that_never_arrived_go_with_the_next_send_into_the_agent_only(self):
        d, f, id = self.desk(); f.write_text("<title>P</title><p id=a>one</p></body>")
        n = d.store.send(id, "NOTES first", []); d.store.move(n, "waiting", "held")
        d.store.notes_of = lambda page: ({"a": [{"text": "second", "ts": 1}]}, {}, [])
        went, copied = [], []; d.copy = copied.append
        for answer in ("refused", "delivered"):
            with mock.patch.object(doors, "deliver", side_effect=lambda page, key, text: went.append(text) or doors.answer(answer)):
                d.send(id, None)
            if answer == "refused":
                self.assertNotIn("NOTES first", copied[-1], "the clipboard only ever gets what is new")
                self.assertIn("NOTES first", d.store.kept(id), "refused: everything is still kept")
                d.store.update(id, sent_notes="[]")  # the person sends again
        self.assertTrue(went[-1].startswith("NOTES first"), "the agent gets what it never had, first")
        self.assertEqual(d.store.kept(id), "", "and once it is taken, nothing is kept twice")

    def test_an_answer_goes_where_it_was_sent_whoever_has_the_page_now(self):
        d, f, id = self.desk(); n = d.store.send(id, "words", []); d.store.move(n, "waiting", "queued", via="key")
        d.store.add(f, who={"agent": "Codex", "session": "b", "window": "9", "pane": "3"})
        with mock.patch.object(doors, "ask_delight", return_value=doors.answer("waiting")) as ask: d.chase()
        self.assertEqual((ask.call_args[0][0]["session"], ask.call_args[0][0]["window"], ask.call_args[1]), ("a", "1", {"key": "key", "text": "words"}))
        with mock.patch.object(doors, "ask_delight", return_value=doors.answer("unknown")): d.chase()
        self.assertEqual(len(d.store.queued()), 1, "no word is not a refusal")
        with mock.patch.object(doors, "ask_delight", return_value=doors.answer("refused", "gone")): d.chase()
        self.assertEqual(d.store.kept(id), "words"); self.assertIn("didn't reach", d.late["said"])
        copied = []; d.copy = lambda t: not copied.append(t); self.assertEqual(d.act({"do": "copy", "id": id})["said"], "Notes copied"); self.assertEqual(copied, ["words"])
        d.copy = lambda t: False; got = d.act({"do": "copy", "id": id}); self.assertIn("not copied", got["said"]); self.assertFalse(got["good"])

    def test_an_answer_being_handed_over_is_left_alone_and_a_lost_one_says_it_may_be_a_repeat(self):
        d, f, id = self.desk(); d.store.update(id, window="", session=""); n = d.store.send(id, "words", []); d.store.move(n, "waiting", "queued", via="key")
        d.handing.add(n); d.chase(); self.assertEqual(len(d.store.queued()), 1)
        d.handing.clear(); d.chase(); self.assertEqual(d.store.queued(), [])
        got = []; d.store.take(id, "news", got.extend); self.assertEqual(got, ["(These may have reached you once already.)\nwords"]); self.assertEqual(d.store.take(id, "news", got.extend), 0)

    def test_a_list_from_the_first_version_is_brought_up_to_date(self):
        import sqlite3
        db = sqlite3.connect(self.dir / "stack.db")
        db.executescript("""create table pages (id integer primary key, path text unique not null, title text not null default '', kind text not null default '', ask text not null default '', agent text not null default '',
          session text not null default '', pane text not null default '', window text not null default '', project text not null default '', folder text not null default '', status text not null default 'new',
          added real not null, changed real not null, opened real, sent real, done real, authored text not null default '', stamp text not null default '', sent_notes text not null default '[]', notes integer not null default 0, unsent integer not null default 0);
          create table sends (id integer primary key, page integer not null, text text not null, made real not null, state text not null default 'waiting' check (state in ('waiting','delivered','held')), via text not null default '', at real);
          insert into pages(id,path,added,changed) values(7,'/x.html',1,1); insert into sends(page,text,made,state) values(7,'kept',1,'held');"""); db.close()
        s = Store(self.dir); self.addCleanup(s.db.close); Store(self.dir).db.close()
        self.assertEqual(s.get(7)["seat"], ""); self.assertEqual(s.one("select dest from sends"), {"dest": ""}); self.assertEqual(s.one("select text,state from sends"), {"text": "kept", "state": "held"})
        self.assertTrue(s.move(1, "held", "queued")); self.assertFalse(s.move(1, "held", "delivered")); self.assertEqual(s.untaken(), [], "while a door holds it, nobody else is handed it")

    def window(self, says):
        """A stand-in for a Terminal Delight window's socket, saying whatever says[0] is. Returns what it was asked."""
        run = self.dir / "run"; (run / "terminal-delight").mkdir(parents=True, exist_ok=True)
        srv = socket.socket(socket.AF_UNIX); srv.bind(str(run / "terminal-delight/ctl-7.sock")); srv.listen(8); self.addCleanup(srv.close)
        asked = []
        def serve():
            while True:
                try: c, _ = srv.accept()
                except OSError: return
                with c:
                    said = c.makefile().readline().strip()
                    if said == "whoami": c.sendall(b"ok 9 7\n"); continue
                    asked.append(said); c.sendall((says[0] + "\n").encode())
        threading.Thread(target=serve, daemon=True).start()
        env = mock.patch.dict(os.environ, XDG_RUNTIME_DIR=str(run)); env.start(); self.addCleanup(env.stop)
        doors.FOUND.clear(); self.addCleanup(doors.FOUND.clear)
        return asked

    def test_a_card_hears_what_its_agent_is_doing_and_nothing_made_up(self):
        says = [json.dumps({"state": "read", "agent": {"state": "working", "since_ms": 1000, "started_ms": None, "tokens": 140000, "tool": "Bash",
                                                       "model": "OPUS 5.5", "effort": None, "program": "CLAUDE", "extra": "x", "last_call_ms": True}})]
        asked = self.window(says)
        page = {**PAGE, "window": "9", "session": "conv-1", "pane": "4"}
        got = doors.agent_state(page)
        self.assertEqual(got, {"state": "working", "since_ms": 1000, "tokens": 140000, "tool": "Bash", "model": "OPUS 5.5", "program": "CLAUDE"}, "a null, an unknown key and a true are left out")
        self.assertEqual(asked, ['agent-state {"window": "9", "agent": "conv-1", "pane": 4}'])
        # Everything that is not an answer is no answer: the card shows nothing new.
        for said in ("err unknown command", '{"state":"refused","code":"not_the_reader"}', '{"state":"read"}', '{"state":"unknown"}', '{"state":"unknown","agent":{"state":"working"}}', "", '{"state": "re'):
            says[0] = said
            self.assertIsNone(doors.agent_state(page), said)
        says[0] = '{"state":"refused","code":"reader_off"}'
        self.assertEqual(doors.agent_state(page), {"state": "off"}, "a switch the person turned off is said, not hidden")
        self.assertIsNone(doors.agent_state({**page, "window": "8"}), "another window")
        n = len(asked); self.assertIsNone(doors.agent_state({**page, "session": ""})); self.assertEqual(len(asked), n, "a page with no conversation asks nothing")

    def test_a_closed_window_is_no_answer_and_is_looked_for_again(self):
        self.window(['{"state":"read","agent":{"state":"asleep","since_ms":5}}'])
        page = {**PAGE, "window": "9", "session": "conv-1"}
        self.assertEqual(doors.agent_state(page), {"state": "asleep", "since_ms": 5})
        with mock.patch.object(doors, "line", side_effect=ConnectionRefusedError("gone")):
            self.assertIsNone(doors.agent_state(page))
        self.assertNotIn("9", doors.FOUND, "the next ask looks for the window again")

    def test_many_cards_for_one_agent_ask_once_every_few_seconds(self):
        d, f, id = self.desk()
        other = self.dir / "q.html"; other.write_text("<title>Q</title>")
        twin = d.store.add(other, who={"agent": "Claude", "session": "a", "window": "1", "pane": "2"})["id"]
        lone = self.dir / "r.html"; lone.write_text("<title>R</title>"); lone = d.store.add(lone)["id"]
        with mock.patch.object(doors, "agent_state", return_value={"state": "idle"}) as ask:
            self.assertEqual([d.act({"do": "doing", "id": i})["agent"] for i in (id, twin, id)], [{"state": "idle"}] * 3)
            self.assertEqual(ask.call_count, 1)
            self.assertIsNone(d.act({"do": "doing", "id": lone})["agent"]); self.assertEqual(ask.call_count, 1, "a page with no window asks nothing")
            d.states = {k: (v[0] - 5, v[1]) for k, v in d.states.items()}
            d.act({"do": "doing", "id": id}); self.assertEqual(ask.call_count, 2)
        with mock.patch.object(doors, "agent_state", side_effect=RuntimeError("anything")):
            d.states.clear(); self.assertEqual(d.act({"do": "doing", "id": id}), {"agent": None}, "Hotiron never breaks for it")
        d.states = {("1", "a"): (time.time(), {"state": "asleep"})}
        rows = {r["id"]: (r["delight"], r["agent_state"]) for r in d.model()["piles"]["new"]}
        self.assertEqual(rows, {id: (True, {"state": "asleep"}), twin: (True, {"state": "asleep"}), lone: (False, None)}, "a card drawn again starts with the last answer")

    def test_a_card_carries_the_first_words_of_its_title_and_the_pill_copies_the_path(self):
        d, f, id = self.desk()
        d.store.db.execute("update pages set title='Sea walls, the second survey: north end' where id=?", (id,))
        row = next(r for r in d.model()["piles"]["new"] if r["id"] == id)
        self.assertEqual((row["short"], row["title"]), ("Sea walls", "Sea walls, the second survey: north end"))
        with mock.patch.object(d, "copy") as copy:
            self.assertTrue(d.act({"do": "path", "id": id})["good"]); copy.assert_called_once_with(str(f))
            self.assertFalse(d.act({"do": "path", "id": 99999})["good"]); copy.assert_called_once()


if __name__ == "__main__":
    unittest.main()
