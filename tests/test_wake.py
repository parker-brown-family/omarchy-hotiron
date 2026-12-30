"""A send whose agent couldn't be typed into: its closed conversation is woken with the notes, one still open gets a
copy started beside it, and with no conversation a new agent is told them.
The conversations are invented transcripts in a folder of the test's own, and Terminal Delight is a stand-in that
writes down what it was asked, so no agent and no window opens anywhere while this runs."""
import json, os, shlex, shutil, subprocess, sys, tempfile, time, unittest
from pathlib import Path
from unittest import mock
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import still  # nothing here reaches the desktop
from hotiron import agent, doors, wake
from hotiron.desk import Desk
from hotiron.store import Store, started

CLAUDE = "0d4f5c1e-7b2a-4c3d-9e8f-1a2b3c4d5e6f"
CODEX = "01a28cc2-e4a4-7831-87a7-c1e6c898dda2"
STANDIN = """#!/bin/sh
echo "$@" >>{log}
[ "$2" = ping ] && exit 0
echo "4242 {answer}"
"""


def said(text):
    """A message typed to Claude, as its transcript writes it."""
    return json.dumps({"type": "user", "message": {"role": "user", "content": text}})


class Home(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup); self.dir = Path(d.name)
        self.work = self.dir / "work"; self.work.mkdir()
        env = {"CLAUDE_CONFIG_DIR": str(self.dir / "claude"), "CODEX_HOME": str(self.dir / "codex"), "XDG_RUNTIME_DIR": str(self.dir / "run"), "XDG_CONFIG_HOME": str(self.dir / "config")}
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
        self.assertEqual(wake.conversation(self.page()), {"agent": "claude", "session": CLAUDE, "cwd": str(self.work), "transcript": str(f), "running": False})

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
        self.assertTrue(wake.conversation(self.page())["running"], "a program started with its id holds it")
        self.assertEqual(wake.route(self.page(), {"state": "gone"}), {"how": "copy", "agent": "Claude", "cwd": str(self.work)}, "never two programs in one conversation")

    def test_claude_saying_it_has_the_conversation_open_is_enough(self):
        self.claude(); d = self.dir / "claude/sessions"; d.mkdir(parents=True)
        for born, open_ in (("1", False), (started(os.getpid()), True)):
            (d / "1.json").write_text(json.dumps({"pid": os.getpid(), "procStart": born, "sessionId": CLAUDE}))
            self.assertIs(wake.conversation(self.page())["running"], open_)

    def test_a_conversation_still_running_somewhere_is_not_woken_twice(self):
        self.claude()
        self.assertTrue(wake.conversation(self.page(pid=os.getpid(), pid_started=started(os.getpid())))["running"])
        self.assertFalse(wake.conversation(self.page(pid=os.getpid(), pid_started="1"))["running"], "a number reused by another program is not the agent")

    def test_each_state_says_what_a_press_will_do(self):
        self.claude()
        p = self.page()
        self.assertEqual(wake.route(p, {"state": "resting"})["how"], "send")
        self.assertEqual(wake.route(p, None)["how"], "send", "Terminal Delight can't say: as ever")
        self.assertEqual(wake.route(p, {"state": "unknown"})["how"], "send")
        self.assertEqual(wake.route(p, {"state": "asleep"})["how"], "wake")
        self.assertEqual(wake.route(p, {"state": "off"})["how"], "reopen", "Terminal Delight's switch is off: no pane of its can be typed into")
        self.assertEqual(wake.route(p, {"state": "off"}, listening=True)["how"], "send", "an agent that waits needs no pane")
        self.assertEqual(wake.route(p, {"state": "gone"}), {"how": "reopen", "agent": "Claude", "cwd": str(self.work)})
        self.assertEqual(wake.route(p, None, window_open=False)["how"], "reopen", "its Terminal Delight is closed")
        self.assertEqual(wake.route(self.page(window="", pane=""), None)["how"], "reopen", "a conversation that was never in Terminal Delight")
        self.assertEqual(wake.route(self.page(session=""), {"state": "gone"})["how"], "new")
        self.assertEqual(wake.route(self.page(agent="", session="", window="", pane=""), None)["how"], "new", "a page no agent added")
        self.assertEqual(wake.route(self.page(window="", pane="", seat='{"tmux": {}}'), None)["how"], "send", "tmux still has a door")


def call(name, at="2026-12-29T01:00:00Z", **given):
    """A tool Claude used, as its transcript writes it."""
    return json.dumps({"type": "assistant", "timestamp": at, "message": {"content": [{"type": "tool_use", "name": name, "input": given}]}}) + "\n"


class Making(Home):
    """A page that came in by a click has no agent: the one that made or showed it is found in its own conversation."""
    def setUp(self):
        super().setUp(); self.p = str(self.work / "p.html"); Path(self.p).write_text("<title>P</title>")

    def maker(self, since=None):
        return wake.maker(self.p, since or time.time() - 60)

    def test_the_agent_that_wrote_it_or_showed_it_is_found(self):
        f = self.claude()
        self.assertEqual(self.maker(), {}, "a command that only names it is not making it")
        for line in (call("Write", file_path=self.p), call("mcp__terminal-delight__open_document", path=self.p), call("mcp__terminal-delight__declare_deliverable", href="file://" + self.p)):
            f.write_text(line); self.assertEqual(self.maker(), {"agent": "Claude", "session": CLAUDE}, line)

    def test_reading_it_or_making_another_is_not_making_it(self):
        self.claude().write_text(call("Read", file_path=self.p) + call("Write", file_path=self.p + ".bak") + said(f"look at {self.p}") + "\n")
        self.assertEqual(self.maker(), {})

    def test_the_last_one_to_make_it_has_it(self):
        other = "3" * 8 + "-3333-3333-3333-" + "3" * 12
        self.claude().write_text(call("Write", "2026-12-29T02:00:00Z", file_path=self.p)); self.claude(other).write_text(call("Write", "2026-12-29T01:00:00Z", file_path=self.p))
        self.assertEqual(self.maker()["session"], CLAUDE)

    def test_a_codex_agent_that_showed_it_is_found(self):
        self.codex(); f = next((self.dir / "codex").rglob("*.jsonl"))
        with f.open("a") as w: w.write(json.dumps({"type": "response_item", "timestamp": "2026-12-29T01:00:00Z", "payload": {"type": "custom_tool_call", "name": "exec", "input": f'await tools.open_document({{"path": "{self.p}"}})'}}) + "\n")
        self.assertEqual(self.maker(), {"agent": "Codex", "session": CODEX})

    def test_weeks_of_conversations_are_never_read_for_one_click(self):
        self.claude().write_text(call("Write", file_path=self.p))
        self.assertEqual(self.maker(time.time() - 30 * 86400), {})


class Sending(Home):
    def desk(self, answer="opening", sends="straight"):
        conf = self.dir / "config/hotiron/config.toml"; conf.parent.mkdir(parents=True, exist_ok=True); conf.write_text(f'new_agent = "{sends}"\n')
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

    def place(self, d, id):
        """What the button would say, for a page whose agent can't be typed to."""
        return agent.place(d.store.get(id))[1]["to"]

    def test_a_brief_goes_where_the_button_said_as_any_page_does(self):
        self.claude(); d, id = self.desk(sends="ask"); notes = d.store.notes_of(None)
        d.docs[id] = {"kind": "brief"}
        with mock.patch.object(doors, "deliver", return_value=doors.answer("refused", "the agent is no longer open", "gone")):
            got = d.send(id, {"notes": notes[0], "concurs": {}}, shown=self.place(d, id))
        self.assertEqual((got["state"], got["how"]), ("waiting", "reopen"), "the button promised its conversation, so nothing is asked again")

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
        with f.open("a") as w: w.write(said(f"Hotiron: Read {told}: their notes") + "\n")
        d.chase(); self.assertEqual(d.store.queued(), []); self.assertEqual(d.store.kept(id), "")
        self.assertIn("sent to Claude, woken", d.store.label_of(d.store.get(id)))

    def test_a_send_an_open_agent_did_not_take_starts_a_new_one_from_a_copy_of_its_conversation(self):
        # 2026-12-22: "if a send doesn't go through we SMASH it through and FORCE startup a new agent in terminal delight".
        f = self.claude(); d, id = self.desk(); d.store.update(id, pid=os.getpid(), pid_started=started(os.getpid()))
        off = doors.answer("refused", doors.WHY["reader_off"], "reader_off")
        with mock.patch.object(doors, "deliver", return_value=off):
            got = d.send(id, None)
        self.assertEqual((got["state"], got["how"], got["good"], got["asks"], got["session"]), ("waiting", "copy", True, False, CLAUDE[:8]))
        self.assertIn("Notes from Hotiron", got["because"], "and why the one that made the page didn't get them")
        line, run = self.run_of()
        self.assertEqual(run[:7], ["claude", "--permission-mode", "auto", "--resume", CLAUDE, "--fork-session", "--"]); self.assertEqual(len(run), 8)
        self.assertIn(f"--cwd {self.work} ", line); self.assertEqual(self.copied, [])
        told = run[7].split("ead ")[1].split(":")[0]; words = Path(told).read_text()
        for w in ("warmer, please", "you are the copy", f"hotiron wait {self.work / 'p.html'}"):
            self.assertIn(w, words)
        with mock.patch.object(doors, "focus", return_value=True) as front, mock.patch.object(doors, "go") as other:
            self.assertEqual(d.act({"do": "go", "id": id, "opened": True}), {})
        front.assert_called_once_with(4242); other.assert_not_called()  # the new tab, not the pane that didn't take them
        d.chase(); self.assertEqual(len(d.store.queued()), 1, "not delivered until the copy has them")
        new = f.with_name("7" * 8 + "-7777-7777-7777-" + "7" * 12 + ".jsonl")
        new.write_text(f.read_text() + said(f"Hotiron: the person sent notes. Read {told}: their notes") + "\n")
        d.chase(); self.assertEqual(d.store.queued(), []); self.assertEqual(d.store.kept(id), "", "the original is never given them as well")
        self.assertIn("sent to a new agent", d.store.label_of(d.store.get(id)))
        page = d.store.get(id); self.assertEqual((page["session"], page["pane"], page["pid"]), (new.stem, "", 0), "the next notes go to the copy")

    def test_a_codex_conversation_still_open_is_copied_the_way_codex_does_it(self):
        self.assertEqual(shlex.split(agent.copy_of({"agent": "codex", "session": CODEX})), ["codex", "--approve-for-me", "fork", CODEX])

    def test_an_answer_nobody_can_read_starts_nothing(self):
        self.claude(); d, id = self.desk()
        with mock.patch.object(doors, "deliver", return_value=doors.answer("refused", "Terminal Delight answered \"taken\"", "unknown_state")):
            self.assertEqual(d.send(id, None)["state"], "copied")
        self.assertFalse(self.log.exists(), "it may have been a yes, so nobody is given them twice")

    def test_a_page_with_no_conversation_goes_to_a_new_agent_told_the_page_and_the_notes(self):
        d, id = self.desk(); d.store.update(id, session="", window="", pane="")
        got = d.send(id, None)
        self.assertEqual((got["state"], got["how"]), ("waiting", "new"))
        _, run = self.run_of()
        self.assertNotIn("--session", run)
        told = self.told(run)
        brief = Path(told).read_text()
        self.assertIn("warmer, please", brief); self.assertIn(str(self.work / "p.html"), brief)
        fresh = self.dir / "claude/projects/-work" / ("9" * 8 + "-new.jsonl"); fresh.parent.mkdir(parents=True, exist_ok=True)
        fresh.write_text(said(f"Read {told}: it says") + "\n")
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
        self.assertEqual(len([l for l in self.log.read_text().splitlines() if " request-tab " in f" {l} "]), 1, "one tab, however many presses")

    def test_a_reopen_that_opens_nothing_keeps_the_notes_and_copies_them(self):
        self.claude(); d, id = self.desk(); (self.dir / "terminal-delight").write_text("#!/bin/sh\nexit 1\n")
        with mock.patch.object(doors, "deliver", return_value=doors.answer("refused", "", "gone")):
            got = d.send(id, None)
        self.assertEqual(got["state"], "copied"); self.assertIn("warmer, please", self.copied[-1]); self.assertIn("warmer, please", d.store.kept(id))
        self.assertFalse(d.store.waking(str(self.dir / "claude/projects/-work" / f"{CLAUDE}.jsonl")), "nothing woke, so the next press may try again")

    def test_a_wake_waiting_in_the_database_stops_a_second_after_a_restart(self):
        self.claude(); d, id = self.desk("queued")
        with mock.patch.object(doors, "deliver", return_value=doors.answer("refused", "", "gone")), mock.patch.object(agent, "asked_why", lambda: "why"):
            d.send(id, None)
        d2 = Desk(); self.addCleanup(d2.http.server_close); self.addCleanup(d2.store.db.close); d2.copy = self.copied.append  # Hotiron again
        d2.store.notes_of = lambda page: ({"a": [{"text": "and cooler", "ts": 2}]}, {}, [])
        with mock.patch.object(doors, "deliver", return_value=doors.answer("refused", "", "gone")):
            again = d2.send(id, None)
        self.assertEqual(again["state"], "copied"); self.assertIn("still waking", again["why"])
        self.assertEqual(len([l for l in self.log.read_text().splitlines() if " request-tab " in f" {l} "]), 1)

    def test_the_send_knows_its_notes_file_before_terminal_delight_is_asked(self):
        self.claude(); d, id = self.desk()
        seen = []
        real = agent.open_agent
        def watching(*a, **kw):
            seen.append([dict(r) for r in d.store.db.execute("select state, via from sends")]); return real(*a, **kw)
        with mock.patch.object(doors, "deliver", return_value=doors.answer("refused", "", "gone")), mock.patch.object(agent, "open_agent", watching):
            d.send(id, None)
        via = json.loads(seen[0][-1]["via"])
        self.assertEqual(seen[0][-1]["state"], "queued"); self.assertTrue(Path(via["told"]).is_file(), "a Hotiron that stops now still knows where the notes went")

    def test_notes_read_after_the_wait_count_as_delivered_not_sent_again(self):
        f = self.claude(); d, id = self.desk()
        old = d.store.send(id, "EARLIER notes", []); d.store.move(old, "waiting", "held")
        with mock.patch.object(doors, "deliver", return_value=doors.answer("refused", "", "gone")):
            d.send(id, None)
        _, run = self.run_of(); told = self.told(run)
        with mock.patch("time.time", return_value=time.time() + 601):
            d.chase()
        self.assertIn("EARLIER notes", d.store.kept(id)); self.assertIn("kept for Claude", d.store.label_of(d.store.get(id)))
        from hotiron.desk import maybe
        self.assertTrue(all(maybe(r["via"]) for r in d.store.held(id)), "sent again, each says it may be a repeat")
        with f.open("a") as w: w.write(said(f"Read {told}: their notes") + "\n")
        d.chase()
        self.assertEqual(d.store.kept(id), "", "read late: neither it nor what it carried is sent again")
        self.assertIn("sent to Claude, woken", d.store.label_of(d.store.get(id)))

    def given_up(self):
        """A woken agent that never read its notes in time: they went back to being kept. Its transcript, the notes file."""
        f = self.claude(); d, id = self.desk()
        with self.gone():
            d.send(id, None)
        told = self.told(self.run_of()[1])
        with mock.patch("time.time", return_value=time.time() + 601):
            d.chase()
        self.assertIn("kept for Claude", d.store.label_of(d.store.get(id)))
        return d, id, f, told

    def test_news_never_repeats_notes_the_woken_agent_read_while_no_window_was_open(self):
        d, id, f, told = self.given_up()
        with f.open("a") as w: w.write(said(f"Read {told}: their notes") + "\n")
        self.assertEqual(self.news(id), [], "it has them already, and nobody was there to see it")
        self.assertEqual(d.store.kept(id), ""); self.assertIn("sent to Claude, woken, read late", d.store.label_of(d.store.get(id)))

    def test_news_gives_notes_the_woken_agent_never_read_and_the_page_says_so(self):
        d, id, f, told = self.given_up()
        self.assertEqual(len(self.news(id)), 1); label = d.store.label_of(d.store.get(id))
        self.assertIn("sent to Claude", label); self.assertNotIn("kept for", label, "somebody has them now")

    def test_notes_another_agent_collected_are_put_down_to_that_one(self):
        d, id, f, told = self.given_up()
        page = d.store.get(id); env = {**os.environ, "CODEX_THREAD_ID": CODEX}
        out = subprocess.run([sys.executable, "-I", str(Path(wake.__file__).resolve().parents[2] / "bin/hotiron"), "news"], cwd=page["folder"], env={k: v for k, v in env.items() if not k.startswith("CLAUDE") or k == "CLAUDE_CONFIG_DIR"}, capture_output=True, text=True, timeout=30)
        self.assertIn("warmer, please", out.stdout, out.stderr); self.assertIn("sent to Codex", d.store.label_of(d.store.get(id)))

    def test_notes_a_new_agent_read_late_are_not_put_down_to_the_one_that_made_the_page(self):
        d, id = self.desk(); d.store.update(id, session="", window="", pane=""); d.send(id, None)
        told = self.told(self.run_of()[1])
        with mock.patch("time.time", return_value=time.time() + 601):
            d.chase()
        f = self.dir / "claude/projects/-new/new.jsonl"; f.parent.mkdir(parents=True); f.write_text(said(f"Read {told}: their notes") + "\n")
        d.chase(); label = d.store.label_of(d.store.get(id))
        self.assertIn("sent to a new agent, read late", label); self.assertNotIn("Claude", label); self.assertEqual(d.store.kept(id), "")

    def test_the_notes_file_is_still_there_after_a_reboot(self):
        self.claude(); d, id = self.desk()
        with self.gone():
            d.send(id, None)
        told = Path(self.told(self.run_of()[1])); shutil.rmtree(self.dir / "run", ignore_errors=True)  # what a reboot empties
        self.assertTrue(told.is_file()); self.assertEqual((told.parent.stat().st_mode & 0o777, told.stat().st_mode & 0o777), (0o700, 0o600))

    def test_a_conversation_open_elsewhere_is_copied_and_never_opened_twice(self):
        self.claude(); d, id = self.desk()
        with mock.patch.object(doors, "deliver", return_value=doors.answer("refused", "", "gone")), mock.patch.object(wake, "running", lambda s: True):
            got = d.send(id, None)
        self.assertEqual((got["state"], got["how"]), ("waiting", "copy")); self.assertIn("--fork-session", self.run_of()[1])

    def test_a_page_opened_by_a_click_gets_the_agent_that_made_it_and_never_loses_one_it_had(self):
        d, id = self.desk(); d.store.update(id, agent="", session="", window="", pane=""); path = d.store.get(id)["path"]
        self.claude().write_text(call("Write", file_path=path))
        with mock.patch.object(doors, "holding", return_value="4"):
            d.whose(d.store.get(id)); page = d.store.get(id)
            self.assertEqual((page["agent"], page["session"], page["window"]), ("Claude", CLAUDE, "4"))
            before = {**page, "session": "", "seat": "", "pid": 0}; d.store.update(id, agent="Codex", session=CODEX, window="9")  # handed over while it was being looked for
            d.whose(before); self.assertEqual(d.store.get(id)["session"], CODEX)

    def test_an_older_done_page_that_is_open_still_has_its_card(self):
        d, id = self.desk(); d.store.set_status(id, "done"); d.store.update(id, done=1.0)
        for n in range(61):
            f = self.work / f"n{n}.html"; f.write_text(f"<title>{n}</title>"); d.store.set_status(d.store.add(f)["id"], "done")
        ids = lambda: [r["id"] for r in d.model()["piles"]["done"]]
        self.assertNotIn(id, ids()); d.want(id); self.assertEqual(ids().count(id), 1, "on its way up")
        d.wanted = None; d.docs[id] = {}; self.assertEqual(ids().count(id), 1, "and while it is open"); d.docs.clear(); self.assertNotIn(id, ids())

    def test_a_new_agent_counts_only_when_its_first_message_names_the_notes(self):
        d, id = self.desk(); d.store.update(id, session="", window="", pane="")
        d.send(id, None); _, run = self.run_of(); told = self.told(run)
        busy = self.dir / "claude/projects/-other" / "busy.jsonl"; busy.parent.mkdir(parents=True)
        busy.write_text(said("x" * (wake.FIRST + 10)) + "\n" + said(f"what is in {told}?") + "\n")
        d.chase(); self.assertEqual(len(d.store.queued()), 1, "an agent already long at work that is shown the path hasn't been handed the notes")

    def test_only_a_message_typed_to_the_agent_is_a_receipt(self):
        f = self.dir / "t.jsonl"; told = "/run/hotiron/agent-7-x.md"
        tool = {"type": "user", "message": {"role": "user", "content": [{"type": "tool_result", "text": f"cat {told}", "content": [{"type": "text", "text": told}]}]}}
        f.write_text(json.dumps(tool) + "\n" + json.dumps({"type": "assistant", "message": {"content": told}}) + "\n")
        self.assertFalse(wake.asked(f, told), "a tool's output or the agent's own words are not the person's notes arriving")
        with f.open("a") as w: w.write(json.dumps({"type": "response_item", "payload": {"type": "message", "role": "user", "content": [{"type": "input_text", "text": f"Read {told}."}]}}) + "\n")
        self.assertTrue(wake.asked(f, told), "Codex's way of writing a typed message")
        start = f.stat().st_size
        self.assertFalse(wake.asked(f, told, start), "only what came after the wake counts")

    def test_while_terminal_delight_asks_the_person_the_notes_are_not_given_up(self):
        self.claude(); d, id = self.desk("queued")
        with mock.patch.object(doors, "deliver", return_value=doors.answer("refused", "", "gone")), mock.patch.object(agent, "asked_why", lambda: "why"):
            d.send(id, None)
        with mock.patch("time.time", return_value=time.time() + 601):
            d.chase()
        self.assertEqual(len(d.store.queued()), 1, "the person may still say yes: nothing goes back to be sent again")

    def test_a_new_agent_hotiron_cant_watch_is_never_said_to_have_the_notes(self):
        d, id = self.desk(); d.store.update(id, session="", window="", pane="")
        old = d.store.send(id, "EARLIER notes", []); d.store.move(old, "waiting", "held")
        with mock.patch.dict(os.environ, {"HOTIRON_AGENT_OPENS": "opencode"}):
            got = d.send(id, None)
        self.assertEqual(got["state"], "waiting")
        with mock.patch("time.time", return_value=time.time() + 601):
            d.chase()
        self.assertEqual(d.store.queued(), [])
        self.assertIn("couldn't see", d.store.label_of(d.store.get(id))); self.assertIn("can't see", d.late["said"])
        self.assertEqual([t.split("\n")[0] for t in self.news(id)], ["(These may have reached you once already.)"] * 2, "it may have failed as it opened, so they are offered, as a possible repeat")

    def test_a_question_never_answered_ends_with_the_notes_kept_whatever_the_agent(self):
        d, id = self.desk("queued"); d.store.update(id, session="", window="", pane="")
        for harness in ("opencode", "claude"):
            d.store.update(id, sent_notes="[]")
            with mock.patch.dict(os.environ, {"HOTIRON_AGENT_OPENS": harness}), mock.patch.object(agent, "asked_why", lambda: "why"):
                d.send(id, None)
            with mock.patch("time.time", return_value=time.time() + 601):
                d.chase()
            self.assertEqual(len(d.store.queued()), 1, "the person may still say yes")
            with mock.patch("time.time", return_value=time.time() + 86401):
                d.chase()
            self.assertEqual(d.store.queued(), [], harness); self.assertEqual(len(self.news(id)), 1, harness)

    def gone(self):
        return mock.patch.object(doors, "deliver", return_value=doors.answer("refused", "", "gone"))

    def news(self, id):
        """What an agent running `hotiron news`, a program of its own, is handed now."""
        s, got = Store(), []; s.take(id, "news", got.extend); s.db.close()
        return got

    def again(self):
        """Hotiron, started again on the same list."""
        d = Desk(); self.addCleanup(d.http.server_close); self.addCleanup(d.store.db.close); d.copy = self.copied.append
        return d

    def told_of(self, d, number):
        return json.loads(d.store.one("select via from sends where id=?", number)["via"])["told"]

    def test_earlier_notes_are_nobody_elses_while_the_agent_is_woken(self):
        self.claude(); d, id = self.desk()
        old = d.store.send(id, "EARLIER notes", []); d.store.move(old, "waiting", "held")
        real, others = agent.open_agent, []
        def slow(*a, **kw):
            others.extend(self.news(id)); return real(*a, **kw)
        with self.gone(), mock.patch.object(agent, "open_agent", slow):
            d.send(id, None)
        self.assertIn("EARLIER notes", Path(self.told(self.run_of()[1])).read_text()); self.assertEqual(others, [], "one agent, not two")

    def test_earlier_notes_are_nobody_elses_while_a_door_is_asked(self):
        self.claude(); d, id = self.desk()
        old = d.store.send(id, "EARLIER notes", []); d.store.move(old, "waiting", "held")
        went, others = [], []
        def slow(page, key, text):
            went.append(text); others.extend(self.news(id)); return doors.answer("delivered")
        with mock.patch.object(doors, "deliver", slow):
            d.send(id, None)
        self.assertIn("EARLIER notes", went[0]); self.assertEqual(others, [])

    def test_notes_another_agent_took_just_before_do_not_go_along(self):
        self.claude(); d, id = self.desk()
        old = d.store.send(id, "EARLIER notes", []); d.store.move(old, "waiting", "held")
        went, real = [], d.hand
        def after(*a, **kw):
            d.store.db.execute("update sends set state='delivered',via='news' where id=?", (old,)); return real(*a, **kw)
        with mock.patch.object(d, "hand", after), mock.patch.object(doors, "deliver", side_effect=lambda page, key, text: went.append(text) or doors.answer("delivered")):
            d.send(id, None)
        self.assertNotIn("EARLIER notes", went[0])

    def test_a_wake_that_opens_nothing_gives_the_earlier_notes_back_as_they_were(self):
        self.claude(); d, id = self.desk(); (self.dir / "terminal-delight").write_text("#!/bin/sh\nexit 1\n")
        old = d.store.send(id, "EARLIER notes", []); d.store.move(old, "waiting", "held", via="hotiron-key")
        with self.gone():
            self.assertEqual(d.send(id, None)["state"], "copied")
        self.assertEqual(d.store.one("select state, via from sends where id=?", old), {"state": "held", "via": "hotiron-key"})
        got = self.news(id); self.assertEqual(got[0], "EARLIER notes"); self.assertTrue(got[1].startswith("NOTES"), "nothing opened, so neither is called a repeat")

    def test_a_hotiron_that_stops_while_waking_leaves_no_earlier_note_behind(self):
        self.claude(); d, id = self.desk()
        old = d.store.send(id, "EARLIER notes", []); d.store.move(old, "waiting", "held")
        with self.gone(), mock.patch.object(agent, "open_agent", side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
            d.send(id, None)
        self.assertEqual(self.news(id), [], "the agent may be opening with them this moment")
        d2 = self.again()
        with mock.patch("time.time", return_value=time.time() + 601):
            d2.chase()
        self.assertEqual([t.split("\n")[1][:7] for t in self.news(id)], ["EARLIER", "NOTES \u2014"])

    def test_a_hotiron_that_stops_at_a_door_asks_again_with_the_earlier_notes(self):
        self.claude(); d, id = self.desk()
        old = d.store.send(id, "EARLIER notes", []); d.store.move(old, "waiting", "held")
        with mock.patch.object(doors, "deliver", side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
            d.send(id, None)
        d2 = self.again()
        with mock.patch.object(doors, "ask_delight", return_value=doors.answer("delivered")) as ask:
            d2.chase()
        left = self.news(id)
        self.assertEqual("EARLIER notes" in ask.call_args[1]["text"], left == [], "handed over with the send, or still offered: never neither")

    def test_a_refusal_that_comes_later_gives_back_what_was_carried(self):
        self.claude(); d, id = self.desk()
        old = d.store.send(id, "EARLIER notes", []); d.store.move(old, "waiting", "held")
        with mock.patch.object(doors, "deliver", return_value=doors.answer("waiting")):
            self.assertEqual(d.send(id, None)["state"], "waiting")
        self.assertEqual(self.news(id), [])
        with mock.patch.object(doors, "ask_delight", return_value=doors.answer("refused", "the pane went", "gone")):
            d.chase()
        got = self.news(id)
        self.assertEqual([t[:7] for t in got], ["EARLIER", "NOTES \u2014"], "a refusal is a no, so neither is called a repeat")

    def test_a_hotiron_that_stops_while_giving_up_strands_nothing(self):
        self.claude(); d, id = self.desk()
        old = d.store.send(id, "EARLIER notes", []); d.store.move(old, "waiting", "held")
        with self.gone():
            d.send(id, None)
        d.store.db.execute("create trigger stopped before update on sends when old.state='carried' and new.state='held' begin select raise(abort, 'stopped here'); end")
        with mock.patch("time.time", return_value=time.time() + 601), mock.patch("sys.stderr"):
            d.chase()
        d.store.db.execute("drop trigger stopped")
        d2 = self.again()
        with mock.patch("time.time", return_value=time.time() + 603):
            d2.chase()
        self.assertIn("EARLIER notes", d2.store.kept(id)); self.assertIn("warmer, please", d2.store.kept(id))

    def test_a_question_answered_after_a_day_still_counts_as_read(self):
        f = self.claude(); d, id = self.desk("queued")
        with self.gone(), mock.patch.object(agent, "asked_why", lambda: "why"):
            d.send(id, None)
        told, now = self.told_of(d, 1), time.time()
        with mock.patch("time.time", return_value=now + 86401):
            d.chase()
        self.assertIn("warmer, please", d.store.kept(id))
        with f.open("a") as w: w.write(said(f"Read {told}: their notes") + "\n")
        with mock.patch("time.time", return_value=now + 2 * 86400 - 60):
            d.chase()
        self.assertEqual(self.news(id), [], "read, so never handed over again")

    def test_the_notes_file_is_there_for_as_long_as_a_late_read_is_looked_for(self):
        self.claude(); d, id = self.desk("queued")
        with self.gone(), mock.patch.object(agent, "asked_why", lambda: "why"):
            d.send(id, None)
        told, now = self.told_of(d, 1), time.time()
        with mock.patch("time.time", return_value=now + 86401):
            d.chase()
        with mock.patch("time.time", return_value=now + 2 * 86400 - 60):
            os.unlink(agent.note({"id": 99}, "another agent's notes"))  # which clears out files older than a day
        self.assertTrue(Path(told).is_file(), "a tab opened now names this file, and naming it counts as having read it")

    def test_a_receipt_for_one_send_leaves_the_label_of_another(self):
        for second in (2, 1):  # two notes, then one: the same words in the same minute, and still another send
            with self.subTest(second=second):
                d, id = self.desk(); d.store.update(id, session="", window="", pane="", sent_notes="[]")
                first = d.send(id, None) and d.store.one("select max(id) as n from sends")["n"]
                d.store.notes_of = lambda page: ({"a": [{"text": "warmer, please", "ts": 1}] + [{"text": f"more {i}", "ts": 2 + i} for i in range(second)]}, {}, [])
                d.send(id, None); later = first + 1
                label = lambda: d.store.label_of(d.store.get(id))
                self.assertIn("queued for a new agent, " + ("2 notes" if second == 2 else "1 note"), label())
                for number, word in ((first, "queued for"), (later, "sent to")):
                    fresh = self.dir / "claude/projects/-work" / f"new-{second}-{number}.jsonl"; fresh.parent.mkdir(parents=True, exist_ok=True)
                    fresh.write_text(said(f"Read {self.told_of(d, number)}: it says") + "\n")
                    d.chase()
                    self.assertEqual(d.store.one("select state from sends where id=?", number)["state"], "delivered")
                    self.assertTrue(label().startswith(word), label())

    def test_a_send_given_up_on_or_read_late_leaves_the_label_of_a_newer_one(self):
        f = self.claude(); d, id = self.desk()
        with self.gone():
            d.send(id, None)
        told, now = self.told_of(d, 1), time.time()
        d.store.notes_of = lambda page: ({"a": [{"text": "warmer, please", "ts": 1}, {"text": "and cooler", "ts": 2}]}, {}, [])
        with mock.patch.object(doors, "deliver", return_value=doors.answer("waiting")):
            d.send(id, None)
        label = d.store.label_of(d.store.get(id)); self.assertTrue(label.startswith("queued for Claude, 1 note"), label)
        with mock.patch.object(doors, "ask_delight", return_value=doors.answer("waiting")):
            with mock.patch("time.time", return_value=now + 601):
                d.chase()
            self.assertEqual(d.store.label_of(d.store.get(id)), label)
            with f.open("a") as w: w.write(said(f"Read {told}: their notes") + "\n")
            d.chase()
        self.assertEqual(d.store.kept(id), ""); self.assertEqual(d.store.label_of(d.store.get(id)), label)

    def test_a_woken_tab_is_named_by_its_project_and_page(self):
        self.claude(); d, id = self.desk()
        with mock.patch.object(doors, "deliver", return_value=doors.answer("refused", "", "gone")):
            d.send(id, None)
        line, _ = self.run_of()
        self.assertIn("--tab work --pane Wallpapers", line)

    def test_whatever_the_reason_a_refused_send_still_lands(self):
        for code in ("reader_off", "not_the_reader", "read_only", "prompt_busy", "other_conversation", "conversation_unnamed", ""):
            with self.subTest(code):
                shutil.rmtree(self.dir / "state", ignore_errors=True); (self.dir / "td.log").unlink(missing_ok=True)
                self.claude(); d, id = self.desk()
                with mock.patch.object(doors, "deliver", return_value=doors.answer("refused", "no", code)):
                    self.assertEqual(d.send(id, None)["state"], "waiting")
                self.run_of(); self.assertEqual(self.copied, [])

    def opened(self):
        return [l for l in self.log.read_text().splitlines() if " request-tab " in f" {l} "] if self.log.exists() else []

    def refused(self, d, id, **press):
        with mock.patch.object(doors, "deliver", return_value=doors.answer("refused", "the agent is no longer open", "gone")) as at:
            return d.act({"do": "send", "id": id, **press}), at.call_count

    def test_a_send_that_cant_go_where_the_button_said_asks_and_starts_nothing(self):
        # The marketplace's review, 2026-12-20: a send goes only to the destination shown when it was pressed.
        f = self.claude()
        for shown, running, how in (("send", False, "reopen"), ("wake", False, "reopen"), ("send", True, "copy"), ("reopen", True, "copy"), (None, False, "reopen")):
            with self.subTest(shown=shown, how=how):
                shutil.rmtree(self.dir / "state", ignore_errors=True); shutil.rmtree(self.dir / "run", ignore_errors=True); (self.dir / "td.log").unlink(missing_ok=True)
                d, id = self.desk(sends="ask")
                if shown == "reopen": shown = self.place(d, id)  # what the button said, before it was opened somewhere
                direct = shown in ("send", "wake", None)
                if running: d.store.update(id, pid=os.getpid(), pid_started=started(os.getpid()))
                got, tried = self.refused(d, id, shown=shown)
                self.assertEqual(tried, int(direct), "its own pane is tried only when the button said so")
                self.assertEqual((got["state"], got["how"], got["good"], got["session"], got["because"]), ("ask", how, False, CLAUDE[:8], "the agent is no longer open" if direct else ""))
                self.assertEqual(self.opened(), [], "nothing is opened before the yes"); self.assertFalse(list((self.dir / "state/hotiron/told").glob("agent-*.md")), "and no notes are written out for one")
                self.assertEqual(d.store.queued(), []); self.assertIn("warmer, please", d.store.kept(id)); self.assertIn("warmer, please", self.copied[0])
                self.assertIsNone(d.store.label_of(d.store.get(id)), "the page isn't said to be sent")
                d.chase(); self.assertEqual(self.opened(), [], "and none later by itself")
                yes = d.act({"do": "send on", "id": id, "send": got["send"], "to": got["to"]})
                self.assertEqual((yes["state"], yes["how"], yes["good"], yes["n"]), ("waiting", how, True, 1)); self.assertEqual(len(self.opened()), 1)
                self.assertEqual(d.store.kept(id), "", "carried by that send, and nobody else's"); self.assertIn("queued for", d.store.label_of(d.store.get(id)))
                with self.assertRaises(ValueError): d.act({"do": "send on", "id": id, "send": got["send"], "to": got["to"]})
                self.assertEqual(len(self.opened()), 1, "one yes opens one agent")

    def test_a_send_to_the_place_the_button_named_asks_nothing(self):
        self.claude(); d, id = self.desk(sends="ask"); got, _ = self.refused(d, id, shown=self.place(d, id), session=CLAUDE)
        self.assertEqual((got["state"], got["how"]), ("waiting", "reopen")); self.assertEqual(len(self.opened()), 1)

    def test_a_yes_is_for_the_place_the_card_named_and_for_that_agents_page(self):
        self.claude(); d, id = self.desk(sends="ask"); got, _ = self.refused(d, id, shown="send")
        d.store.update(id, pid=os.getpid(), pid_started=started(os.getpid()))  # its conversation was opened meanwhile, so it would be a copy now
        again = d.act({"do": "send on", "id": id, "send": got["send"], "to": got["to"]})
        self.assertEqual((again["state"], again["how"], again["n"]), ("ask", "copy", 1)); self.assertEqual(self.opened(), [])
        d.store.update(id, session=CODEX)
        with self.assertRaises(ValueError): d.act({"do": "send on", "id": id, "send": again["send"], "to": again["to"]})
        self.assertEqual(self.opened(), []); self.assertIn("warmer, please", d.store.kept(id))

    def test_a_send_shown_another_place_never_goes_into_the_pane_of_the_agent_that_made_the_page(self):
        # The marketplace's review, 2026-12-23: the original conversation was tried before the place the button named.
        for case in ("reopen", "copy", "new"):
            with self.subTest(case):
                shutil.rmtree(self.dir / "state", ignore_errors=True); shutil.rmtree(self.dir / "claude", ignore_errors=True); (self.dir / "td.log").unlink(missing_ok=True)
                if case != "new": self.claude()
                d, id = self.desk(sends="ask")
                if case == "copy": d.store.update(id, pid=os.getpid(), pid_started=started(os.getpid()))
                with mock.patch.object(doors, "deliver", return_value=doors.answer("delivered")) as door:
                    got = d.act({"do": "send", "id": id, "shown": self.place(d, id), "session": CLAUDE})
                door.assert_not_called(); self.assertEqual((got["state"], got["how"]), ("waiting", case)); self.assertEqual(len(self.opened()), 1)

    def test_a_yes_is_for_the_very_agent_and_folder_the_card_named(self):
        # The same review: the yes was for a kind of place, so another agent or folder could take the notes after it.
        a, b = self.dir / "a", self.dir / "b"; a.mkdir(); b.mkdir()
        for moved in ("folder", "agent"):
            with self.subTest(moved):
                shutil.rmtree(self.dir / "state", ignore_errors=True); (self.dir / "td.log").unlink(missing_ok=True)
                d, id = self.desk(sends="ask"); d.store.update(id, session="", window="", pane="", folder=str(a)); button = self.place(d, id)
                got, _ = self.refused(d, id, shown="send"); self.assertEqual((got["how"], got["opens"], got["folder"]), ("new", "Claude", str(a)))
                if moved == "folder": d.store.update(id, folder=str(b))
                with mock.patch.dict(os.environ, {"HOTIRON_AGENT_OPENS": "codex"} if moved == "agent" else {}):
                    again = d.act({"do": "send on", "id": id, "send": got["send"], "to": got["to"]})
                    self.assertEqual((again["state"], again["opens"], again["folder"]), ("ask", "Codex" if moved == "agent" else "Claude", str(b if moved == "folder" else a)))
                    self.assertEqual(self.opened(), [], "nothing opens where the card didn't say")
                    yes = d.act({"do": "send on", "id": id, "send": again["send"], "to": again["to"]})
                self.assertEqual(yes["state"], "waiting"); self.assertEqual(len(self.opened()), 1); line = self.opened()[0]
                self.assertIn(f"--cwd {b if moved == 'folder' else a} ", line); self.assertIn("--agent codex" if moved == "agent" else "--agent claude", line)
                self.assertNotEqual(button, again["to"], "and a press the button made for the first place asks as well")

    def test_what_was_compared_is_what_opens(self):
        d, id = self.desk(sends="ask"); d.store.update(id, session="", window="", pane=""); real, asked = agent.chosen, []
        def turns():  # the default changes the moment after it was read
            asked.append(1); return real() if len(asked) < 3 else "codex"
        with mock.patch.object(agent, "chosen", turns): got = d.act({"do": "send", "id": id, "shown": self.place(d, id)})
        self.assertEqual(got["state"], "waiting"); self.assertIn("--agent claude", self.opened()[0])

    def test_an_agent_back_and_waiting_is_not_handed_notes_meant_for_another(self):
        self.claude(); d, id = self.desk(sends="ask"); shown = self.place(d, id); d.store.listen(id)
        with self.assertRaises(ValueError): d.act({"do": "send", "id": id, "shown": shown, "session": CLAUDE})
        self.assertTrue(d.store.compose(id), "still to be sent"); self.assertEqual(self.opened(), [])

    def test_a_page_of_an_agent_that_names_no_conversation_is_that_seats(self):
        d, id = self.desk(sends="ask"); d.store.update(id, session="", window="", pane="", seat='{"tmux": {"pane": "%1"}}'); was = agent.whose(d.store.get(id))
        d.store.update(id, seat='{"tmux": {"pane": "%2"}}')
        with mock.patch.object(doors, "deliver") as door, self.assertRaises(ValueError): d.act({"do": "send", "id": id, "shown": "send", "session": was})
        door.assert_not_called()

    def test_a_press_meant_for_one_agent_never_reaches_the_next_one_to_have_the_page(self):
        self.claude(); d, id = self.desk(sends="ask"); d.store.update(id, session=CODEX)
        with mock.patch.object(doors, "deliver") as door, self.assertRaises(ValueError):
            d.act({"do": "send", "id": id, "shown": "send", "session": CLAUDE})
        door.assert_not_called(); self.assertTrue(d.store.compose(id), "and the notes are still to be sent")
        d.store.update(id, session=CLAUDE)
        with mock.patch.object(d, "pull", side_effect=lambda *_: d.store.update(id, session=CODEX)), mock.patch.object(doors, "deliver") as door, self.assertRaises(ValueError):
            d.act({"do": "send", "id": id, "shown": "send", "session": CLAUDE})
        door.assert_not_called()  # nor when it changes hands while the notes are being saved

    def test_notes_an_agent_picked_up_while_the_card_asked_start_nobody(self):
        self.claude(); d, id = self.desk(sends="ask"); got, _ = self.refused(d, id, shown="send")
        d.store.take(id, "news", lambda texts: None)
        with self.assertRaises(ValueError): d.act({"do": "send on", "id": id, "send": got["send"], "to": got["to"]})
        self.assertEqual(self.opened(), [])

    def test_with_no_terminal_delight_there_is_nothing_to_ask(self):
        self.claude(); d, id = self.desk(sends="ask")
        with mock.patch.object(agent, "ready", return_value=None): got, _ = self.refused(d, id, shown="send")
        self.assertEqual(got["state"], "copied"); self.assertIn("warmer, please", d.store.kept(id))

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
        self.assertEqual(got["how"], "reopen"); self.assertTrue(got["folder"].endswith("work")); self.assertEqual(got["to"], self.place(d, id), "and hands back exactly what it named")
        with mock.patch.object(d, "agent", return_value={"state": "asleep"}), mock.patch.object(doors, "where", return_value="sock"):
            self.assertEqual(d.act({"do": "route", "id": id})["how"], "wake")
        self.assertEqual(d.act({"do": "route", "id": 999})["how"], "send")


if __name__ == "__main__":
    unittest.main()
