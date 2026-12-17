"""Getting words into an agent's prompt, and never claiming more than the other side said."""
import json, os, subprocess, sys, tempfile, time, unittest
from pathlib import Path
from unittest import mock
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))
from hotiron import doors
from hotiron.store import Store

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
            for code, state in ((0, "delivered"), (1, "refused"), (None, "refused")):
                with mock.patch.object(doors, "run", return_value=(code, "", "agent_blocked")) as run:
                    self.assertEqual(doors.deliver({**PAGE, "seat": json.dumps(seat)}, "k", "hi")["state"], state)
                self.assertEqual(run.call_args[0][0], argv)

    def test_tmux_puts_the_words_in_but_never_presses_enter(self):
        sock, out = self.dir / "t", self.dir / "got"
        tm = lambda *a: subprocess.run(["tmux", "-S", str(sock), *a], capture_output=True, text=True, env={k: v for k, v in os.environ.items() if k not in ("TMUX", "TMUX_PANE")})
        self.addCleanup(tm, "kill-server")
        tm("-f", "/dev/null", "new-session", "-d", "-x", "80", "-y", "20", f"stty raw; exec dd bs=1 of={out} 2>/dev/null"); time.sleep(.6)
        at = {"pane": tm("list-panes", "-F", "#{pane_id}").stdout.strip(), "socket": str(sock)}
        got = doors.deliver({**PAGE, "seat": json.dumps({"tmux": at})}, "k", "one; two"); time.sleep(.5)
        self.assertEqual(got["state"], "delivered"); self.assertIn("Enter there", got["why"])
        self.assertEqual(out.read_bytes(), b"one; two")
        tm("respawn-pane", "-k", "-t", at["pane"], "bash --norc"); time.sleep(.6)
        self.assertEqual(doors.deliver({**PAGE, "seat": json.dumps({"tmux": at})}, "k", "rm -rf x")["state"], "refused", "a shell would run it")

    def test_a_list_from_the_first_version_is_brought_up_to_date(self):
        import sqlite3
        db = sqlite3.connect(self.dir / "stack.db")
        db.executescript("""create table pages (id integer primary key, path text unique not null, title text not null default '', kind text not null default '', ask text not null default '', agent text not null default '',
          session text not null default '', pane text not null default '', window text not null default '', project text not null default '', folder text not null default '', status text not null default 'new',
          added real not null, changed real not null, opened real, sent real, done real, authored text not null default '', stamp text not null default '', sent_notes text not null default '[]', notes integer not null default 0, unsent integer not null default 0);
          create table sends (id integer primary key, page integer not null, text text not null, made real not null, state text not null default 'waiting' check (state in ('waiting','delivered','held')), via text not null default '', at real);
          insert into pages(id,path,added,changed) values(7,'/x.html',1,1); insert into sends(page,text,made,state) values(7,'kept',1,'held');"""); db.close()
        s = Store(self.dir); self.addCleanup(s.db.close); Store(self.dir).db.close()
        self.assertEqual(s.get(7)["seat"], ""); self.assertEqual(s.one("select text,state from sends"), {"text": "kept", "state": "held"})
        self.assertTrue(s.move(1, "held", "queued")); self.assertFalse(s.move(1, "held", "delivered")); self.assertEqual(s.untaken(), [], "while a door holds it, nobody else is handed it")


if __name__ == "__main__":
    unittest.main()
