"""Getting words into an agent's prompt, and never claiming more than the other side said."""
import json, os, subprocess, sys, tempfile, time, unittest
from pathlib import Path
from unittest import mock
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))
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
        tm("-f", "/dev/null", "new-session", "-d", "-x", "80", "-y", "20", f"stty raw; exec dd bs=1 of={out} 2>/dev/null"); time.sleep(.6)
        at = {"pane": tm("list-panes", "-F", "#{pane_id}").stdout.strip(), "socket": str(sock)}
        pid = int(tm("list-panes", "-F", "#{pane_pid}").stdout); page = {**PAGE, "seat": json.dumps({"tmux": at}), "pid": pid, "pid_started": started(pid)}
        self.assertEqual(doors.deliver({**page, "pid": os.getpid(), "pid_started": started(os.getpid())}, "k", "x")["state"], "refused", "another program has that pane")
        got = doors.deliver(page, "k", "one; two"); time.sleep(.5)
        self.assertEqual(got["state"], "delivered"); self.assertIn("Enter there", got["why"])
        self.assertEqual(out.read_bytes(), b"one; two")
        tm("respawn-pane", "-k", "-t", at["pane"], "bash --norc"); time.sleep(.6)
        self.assertEqual(doors.deliver(page, "k", "rm -rf x")["state"], "refused", "a shell would run it")

    def test_terminal_delight_hanging_up_is_not_a_refusal(self):
        for said, state in (("", "unknown"), ('{"state": "deliv', "unknown"), ("err unknown command", "refused"), ('{"state":"waiting"}', "waiting")):
            with mock.patch.object(doors, "delight", return_value=("/s", 1)), mock.patch.object(doors, "line", return_value=said):
                self.assertEqual(doors.deliver({**PAGE, "window": "1", "session": "c"}, "k", "hi")["state"], state, said)

    def desk(self):
        with mock.patch.dict(os.environ, XDG_STATE_HOME=str(self.dir)): d = Desk()
        self.addCleanup(d.http.server_close); self.addCleanup(d.store.db.close); d.copy = lambda text: None
        f = self.dir / "p.html"; f.write_text("<title>P</title>")
        return d, f, d.store.add(f, who={"agent": "Claude", "session": "a", "window": "1", "pane": "2"})["id"]

    def test_an_answer_goes_where_it_was_sent_whoever_has_the_page_now(self):
        d, f, id = self.desk(); n = d.store.send(id, "words", []); d.store.move(n, "waiting", "queued", via="key")
        d.store.add(f, who={"agent": "Codex", "session": "b", "window": "9", "pane": "3"})
        with mock.patch.object(doors, "ask_delight", return_value=doors.answer("waiting")) as ask: d.chase()
        self.assertEqual((ask.call_args[0][0]["session"], ask.call_args[0][0]["window"], ask.call_args[1]), ("a", "1", {"key": "key", "text": "words"}))
        with mock.patch.object(doors, "ask_delight", return_value=doors.answer("unknown")): d.chase()
        self.assertEqual(len(d.store.queued()), 1, "no word is not a refusal")
        with mock.patch.object(doors, "ask_delight", return_value=doors.answer("refused", "gone")): d.chase()
        self.assertEqual(d.store.kept(id), "words"); self.assertIn("didn't reach", d.late["said"])
        copied = []; d.copy = copied.append; self.assertEqual(d.act({"do": "copy", "id": id})["said"], "Notes copied"); self.assertEqual(copied, ["words"])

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


if __name__ == "__main__":
    unittest.main()
