"""A send whose agent has no pane: its own conversation is woken with the notes, else a new agent is told them.
The conversations are invented transcripts in a folder of the test's own, and Terminal Delight is a stand-in that
writes down what it was asked, so no agent and no window opens anywhere while this runs."""
import json, os, shlex, shutil, subprocess, sys, tempfile, time, unittest
from pathlib import Path
from unittest import mock
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))
from hotiron import agent, doors, wake
from hotiron.desk import Desk
from hotiron.store import started

CLAUDE = "0d4f5c1e-7b2a-4c3d-9e8f-1a2b3c4d5e6f"
CODEX = "01a28cc2-e4a4-7831-87a7-c1e6c898dda2"
STANDIN = """#!/bin/sh
echo "$@" >>{log}
[ "$2" = ping ] && exit 0
echo "4242 {answer}"
"""


class Home(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup); self.dir = Path(d.name)
        self.work = self.dir / "work"; self.work.mkdir()
        env = {"CLAUDE_CONFIG_DIR": str(self.dir / "claude"), "CODEX_HOME": str(self.dir / "codex"), "XDG_RUNTIME_DIR": str(self.dir / "run")}
        p = mock.patch.dict(os.environ, env); p.start(); self.addCleanup(p.stop)

    def claude(self, session=CLAUDE, cwd=None):
        f = self.dir / "claude/projects/-work" / f"{session}.jsonl"; f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps({"type": "summary"}) + "\n" + json.dumps({"type": "user", "cwd": str(cwd or self.work)}) + "\n"
                     + json.dumps({"type": "tool", "input": f"hotiron add {self.work / 'p.html'}"}) + "\n")
        return f

    def codex(self, cwd=None):
        f = self.dir / "codex/sessions/2026/12/18" / f"rollout-2026-12-18T22-25-13-{CODEX}.jsonl"; f.parent.mkdir(parents=True)
        f.write_text(json.dumps({"type": "session_meta", "payload": {"id": CODEX, "cwd": str(cwd or self.work)}}) + "\n"
                     + json.dumps({"type": "tool", "input": f"hotiron add {self.work / 'p.html'}"}) + "\n")

    def page(self, **kv):
        return {"id": 7, "title": "Wallpapers", "path": str(self.work / "p.html"), "agent": "Claude", "session": CLAUDE,
                "window": "1", "pane": "2", "seat": "", "pid": 0, "pid_started": "", **kv}


class Finding(Home):
    def test_a_claude_conversation_is_found_with_the_folder_it_worked_in(self):
        self.claude()
        f = self.claude()
        self.assertEqual(wake.conversation(self.page()), {"agent": "claude", "session": CLAUDE, "cwd": str(self.work), "transcript": str(f)})

    def test_a_codex_conversation_is_found_too(self):
        self.codex()
        self.assertEqual(wake.conversation(self.page(agent="Codex", session=CODEX))["cwd"], str(self.work))

    def test_nothing_is_found_without_a_real_conversation_and_folder(self):
        self.claude(); self.claude(session="1" * 8 + "-1111-1111-1111-" + "1" * 12, cwd=self.dir / "gone")
        for kv in ({"session": "a"}, {"session": "../../etc/passwd"}, {"session": CLAUDE + "x"}, {"agent": "Gemini"}, {"agent": ""},
                   {"session": "2" * 8 + "-2222-2222-2222-" + "2" * 12}, {"session": "1" * 8 + "-1111-1111-1111-" + "1" * 12}):
            self.assertIsNone(wake.conversation(self.page(**kv)), kv)

    def test_only_the_conversation_that_made_the_page_is_woken(self):
        self.claude()
        self.assertIsNone(wake.conversation(self.page(path=str(self.work / "other.html"))), "its transcript never names this page")

    def test_a_conversation_resumed_somewhere_else_is_not_woken_again(self):
        self.claude()
        self.assertIsNotNone(wake.conversation(self.page()))
        other = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)", "--resume", CLAUDE]); self.addCleanup(other.wait); self.addCleanup(other.kill)
        time.sleep(0.2)
        self.assertIsNone(wake.conversation(self.page()), "a program started with its id holds it")

    def test_a_conversation_still_running_somewhere_is_not_woken_twice(self):
        self.claude()
        self.assertIsNone(wake.conversation(self.page(pid=os.getpid(), pid_started=started(os.getpid()))))
        self.assertIsNotNone(wake.conversation(self.page(pid=os.getpid(), pid_started="1")), "a number reused by another program is not the agent")

    def test_each_state_says_what_a_press_will_do(self):
        self.claude()
        p = self.page()
        self.assertEqual(wake.route(p, {"state": "resting"})["how"], "send")
        self.assertEqual(wake.route(p, None)["how"], "send", "Terminal Delight can't say: as ever")
        self.assertEqual(wake.route(p, {"state": "unknown"})["how"], "send")
        self.assertEqual(wake.route(p, {"state": "asleep"})["how"], "wake")
        self.assertEqual(wake.route(p, {"state": "gone"}), {"how": "reopen", "agent": "Claude", "cwd": str(self.work)})
        self.assertEqual(wake.route(p, None, window_open=False)["how"], "reopen", "its Terminal Delight is closed")
        self.assertEqual(wake.route(self.page(window="", pane=""), None)["how"], "reopen", "a conversation that was never in Terminal Delight")
        self.assertEqual(wake.route(self.page(session=""), {"state": "gone"})["how"], "new")
        self.assertEqual(wake.route(self.page(agent="", session="", window="", pane=""), None)["how"], "new", "a page no agent added")
        self.assertEqual(wake.route(self.page(window="", pane="", seat='{"tmux": {}}'), None)["how"], "send", "tmux still has a door")


class Sending(Home):
    def desk(self, answer="opening"):
        self.log = self.dir / "td.log"
        td = self.dir / "terminal-delight"; td.write_text(STANDIN.format(log=self.log, answer=answer)); td.chmod(0o755)
        for k, v in {"HOTIRON_DELIGHT": str(td), "HOTIRON_AGENT_OPENS": "claude", "XDG_STATE_HOME": str(self.dir / "state")}.items():
            p = mock.patch.dict(os.environ, {k: v}); p.start(); self.addCleanup(p.stop)
        v = mock.patch.object(agent, "vouch", lambda: "0" * 32); v.start(); self.addCleanup(v.stop)
        d = Desk(); self.addCleanup(d.http.server_close); self.addCleanup(d.store.db.close)
        self.copied = []; d.copy = self.copied.append
        f = self.work / "p.html"; f.write_text("<title>Wallpapers</title><p id=a>one</p></body>")
        id = d.store.add(f, who={"agent": "Claude", "session": CLAUDE, "window": "1", "pane": "2"})["id"]
        d.store.notes_of = lambda page: ({"a": [{"text": "warmer, please", "ts": 1}]}, {}, [])
        return d, id

    def run_of(self):
        asked = [l.split() for l in self.log.read_text().splitlines() if " request-tab " in f" {l} "]
        self.assertEqual(len(asked), 1, "one press opens one tab")
        line = self.log.read_text().splitlines()[-1]
        return line, shlex.split(line.split(" --run ", 1)[1].split(" --from ", 1)[0])

    def told(self, run):
        return run[run.index("--prompt") + 1].split("ead ")[1].split(":")[0].rstrip(".")

    def test_a_send_to_a_gone_agent_wakes_its_conversation_with_the_notes_and_asks_nothing(self):
        f = self.claude(); d, id = self.desk()
        with mock.patch.object(doors, "deliver", return_value=doors.answer("refused", "the agent is no longer open", "gone")):
            got = d.send(id, None)
        self.assertEqual((got["state"], got["how"], got["good"]), ("waiting", "reopen", True))
        line, run = self.run_of()
        self.assertIn(f"--cwd {self.work} ", line); self.assertIn("--pressed hotiron:" + "0" * 32, line)
        self.assertEqual(run[:6], ["omarchy-agent", "--inline", "--agent", "claude", "--session", CLAUDE])
        told = self.told(run)
        self.assertIn("warmer, please", Path(told).read_text(), "the notes are in the file its first prompt names")
        self.assertEqual(self.copied, []); self.assertIn("queued for Claude, woken", d.store.label_of(d.store.get(id)))
        d.chase(); self.assertEqual(len(d.store.queued()), 1, "not delivered until the conversation has them")
        with f.open("a") as w: w.write(json.dumps({"type": "user", "message": f"Hotiron: Read {told}: their notes"}) + "\n")
        d.chase(); self.assertEqual(d.store.queued(), []); self.assertEqual(d.store.kept(id), "")
        self.assertIn("sent to Claude, woken", d.store.label_of(d.store.get(id)))

    def test_a_page_with_no_conversation_goes_to_a_new_agent_told_the_page_and_the_notes(self):
        d, id = self.desk(); d.store.update(id, session="", window="", pane="")
        got = d.send(id, None)
        self.assertEqual((got["state"], got["how"]), ("waiting", "new"))
        _, run = self.run_of()
        self.assertNotIn("--session", run)
        told = self.told(run)
        said = Path(told).read_text()
        self.assertIn("warmer, please", said); self.assertIn(str(self.work / "p.html"), said)
        fresh = self.dir / "claude/projects/-work" / ("9" * 8 + "-new.jsonl"); fresh.parent.mkdir(parents=True, exist_ok=True)
        fresh.write_text(json.dumps({"message": f"Read {told}: it says"}) + "\n")
        d.chase(); self.assertEqual(d.store.queued(), [], "a new agent's fresh conversation that has the file has the notes")

    def test_notes_no_agent_reads_go_back_to_being_kept_with_the_ones_they_carried(self):
        self.claude(); d, id = self.desk()
        old = d.store.send(id, "EARLIER notes", []); d.store.move(old, "waiting", "held")
        with mock.patch.object(doors, "deliver", return_value=doors.answer("refused", "", "gone")):
            self.assertEqual(d.send(id, None)["state"], "waiting")
        self.assertEqual(d.store.kept(id), "", "the earlier ones went with it")
        with mock.patch("time.time", return_value=time.time() + 601):
            d.chase()
        self.assertEqual(d.store.queued(), [])
        self.assertIn("EARLIER notes", d.store.kept(id)); self.assertIn("warmer, please", d.store.kept(id))
        self.assertIn("hasn't read them", d.late["said"])

    def test_a_reopen_terminal_delight_asks_about_waits_for_the_agent_and_is_never_sent_twice(self):
        self.claude(); d, id = self.desk("queued")
        with mock.patch.object(doors, "deliver", return_value=doors.answer("refused", "", "gone")), \
             mock.patch.object(agent, "asked_why", lambda: "why"):
            got = d.send(id, None)
        self.assertEqual(got["state"], "waiting"); self.assertEqual(self.copied, [])
        d.store.update(id, sent_notes="[]")
        with mock.patch.object(doors, "deliver", return_value=doors.answer("refused", "", "gone")):
            again = d.send(id, None)
        self.assertEqual((again["state"], "still waking" in again["why"]), ("copied", True), "a second press doesn't wake it twice")
        self.assertEqual(len(self.run_of()), 2)

    def test_a_reopen_that_opens_nothing_keeps_the_notes_and_copies_them(self):
        self.claude(); d, id = self.desk(); (self.dir / "terminal-delight").write_text("#!/bin/sh\nexit 1\n")
        with mock.patch.object(doors, "deliver", return_value=doors.answer("refused", "", "gone")):
            got = d.send(id, None)
        self.assertEqual(got["state"], "copied"); self.assertIn("warmer, please", self.copied[-1]); self.assertIn("warmer, please", d.store.kept(id))
        self.assertEqual(d.waking, {}, "nothing woke, so the next press may try again")

    def test_an_agent_that_refuses_for_another_reason_is_never_reopened(self):
        self.claude(); d, id = self.desk()
        for code in ("read_only", "prompt_busy", "other_conversation", "conversation_unnamed", ""):
            d.store.update(id, sent_notes="[]")
            with mock.patch.object(doors, "deliver", return_value=doors.answer("refused", "no", code)):
                self.assertEqual(d.send(id, None)["state"], "copied", code)
        self.assertFalse(self.log.exists() and " request-tab " in self.log.read_text())

    def test_the_first_prompt_fits_with_a_long_title(self):
        self.claude(); d, id = self.desk(); d.store.update(id, title="W" * 300)
        with mock.patch.object(doors, "deliver", return_value=doors.answer("refused", "", "gone")):
            d.send(id, None)
        line, _ = self.run_of()
        self.assertLessEqual(len(line.split(" --run ", 1)[1].split(" --from ", 1)[0]), agent.MOST_RUN)

    def test_the_button_hears_what_a_press_will_do(self):
        self.claude(); d, id = self.desk()
        with mock.patch.object(d, "agent", return_value={"state": "gone"}), mock.patch.object(doors, "where", return_value="sock"):
            got = d.act({"do": "route", "id": id})
        self.assertEqual(got["how"], "reopen"); self.assertTrue(got["folder"].endswith("work"))
        with mock.patch.object(d, "agent", return_value={"state": "asleep"}), mock.patch.object(doors, "where", return_value="sock"):
            self.assertEqual(d.act({"do": "route", "id": id})["how"], "wake")
        self.assertEqual(d.act({"do": "route", "id": 999})["how"], "send")


if __name__ == "__main__":
    unittest.main()
