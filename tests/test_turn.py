"""The turn-end check: what counts as a page made for the person, when a turn is held, and what setup changes.
Every conversation and settings file here is invented and lives in the test's own folder."""
import io, json, os, subprocess, sys, tempfile, time, unittest
from contextlib import redirect_stdout
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))
import still  # nothing here reaches the desktop
from hotiron import turn
from hotiron.store import Store

BIN = Path(__file__).resolve().parents[1] / "bin/hotiron"
SHOW, NAME = "mcp__terminal-delight__open_document", "mcp__terminal-delight__declare_deliverable"


def at(ago):
    return datetime.fromtimestamp(time.time() - ago, timezone.utc).isoformat().replace("+00:00", "Z")


def person(text="Make me a page", ago=60):
    return json.dumps({"type": "user", "timestamp": at(ago), "message": {"role": "user", "content": text}}) + "\n"


def tool(name, **given):
    return json.dumps({"type": "assistant", "timestamp": at(5), "message": {"content": [{"type": "tool_use", "name": name, "input": given}]}}) + "\n"


class Case(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup); self.dir = Path(d.name); self.t = self.dir / "t.jsonl"
        p = mock.patch.dict(os.environ, {"XDG_STATE_HOME": str(self.dir / "state"), "HOME": str(self.dir), "CLAUDE_CONFIG_DIR": str(self.dir / ".claude"), "CODEX_HOME": str(self.dir / ".codex")})
        p.start(); self.addCleanup(p.stop)
        self.page = self.dir / "work/plan.html"; self.page.parent.mkdir(); self.page.write_text("<title>Plan</title>")


class Turns(Case):
    def setUp(self):
        super().setUp(); self.s = Store(); self.addCleanup(self.s.db.close)

    def ends(self, *lines, said="Done.", **more):
        self.t.write_text("".join(lines))
        return turn.turn({"hook_event_name": "Stop", "transcript_path": str(self.t), "last_assistant_message": said, "stop_hook_active": False, **more})

    def held(self, *a, **k):
        got = self.ends(*a, **k); self.assertIsNotNone(got); self.assertIn(f"hotiron add {self.page} ", got["reason"])
        return got["decision"]

    def test_a_page_shown_and_not_handed_over_holds_the_turn(self):
        self.assertEqual(self.held(person(), tool(SHOW, path=str(self.page))), "block")
        self.assertEqual(self.held(person(), tool(NAME, href=f"file://{self.page}", label="Plan")), "block")

    def test_a_page_only_linked_in_chat_holds_it_too(self):
        for said in (f"Here it is: file://{self.page}", f"[the plan](file://{self.page})", f"See `file://{self.page}`.", f"| Plan | file://{self.page} |"):
            self.assertEqual(self.held(person(), said=said), "block", said)

    def test_a_link_to_a_page_from_before_this_turn_is_only_a_link(self):
        os.utime(self.page, (time.time() - 600,) * 2); self.assertIsNone(self.ends(person(), said=f"As in file://{self.page}"))

    def test_one_handed_over_ends_the_turn_and_one_only_opened_does_not(self):
        self.s.add(self.page); self.held(person(), tool(SHOW, path=str(self.page)))
        self.s.add(self.page, who={"agent": "Claude", "session": "a"}); self.assertIsNone(self.ends(person(), tool(SHOW, path=str(self.page))))

    def test_a_page_of_an_earlier_turn_is_not_brought_up_again(self):
        self.assertIsNone(self.ends(person(ago=90), tool(SHOW, path=str(self.page)), person("Thanks", ago=1)))

    def test_what_a_tool_answered_is_not_the_person_speaking(self):
        answer = json.dumps({"type": "user", "timestamp": at(1), "message": {"role": "user", "content": [{"type": "tool_result", "content": "ok"}]}}) + "\n"
        self.held(person(), tool(SHOW, path=str(self.page)), answer)

    def test_a_turn_is_never_held_twice(self):
        self.assertIsNone(self.ends(person(), tool(SHOW, path=str(self.page)), stop_hook_active=True))

    def test_other_files_and_pages_that_are_gone_are_left_out(self):
        code = self.dir / "work/a.py"; code.write_text("x")
        self.assertIsNone(self.ends(person(), tool(SHOW, path=str(code)), tool(SHOW, path=str(self.dir / "gone.html")), said=f"file://{code} and https://example.com/plan.html"))

    def test_codex_shows_a_page_from_code(self):
        begun = json.dumps({"type": "event_msg", "timestamp": at(60), "payload": {"type": "task_started"}}) + "\n"
        call = lambda code: json.dumps({"type": "response_item", "timestamp": at(5), "payload": {"type": "custom_tool_call", "name": "exec", "input": code}}) + "\n"
        self.assertEqual(self.held(begun, call(f'await tools.mcp__terminal_delight__open_document({{"path": "{self.page}"}})')), "block")
        self.assertIsNone(self.ends(begun, call(f'await tools.read({{"path": "{self.page}"}})')), "reading it shows it to nobody")

    def test_gemini_is_told_in_its_own_words(self):
        got = turn.turn({"hook_event_name": "AfterAgent", "prompt_response": f"file://{self.page}", "stop_hook_active": False}); self.assertEqual(got["decision"], "deny")


class Quiet(Case):
    def run_it(self, text):
        return subprocess.run([BIN, "turn"], input=text, capture_output=True, text=True, timeout=30, env=dict(os.environ))

    def test_nothing_is_said_or_made_where_hotiron_was_never_used(self):
        self.t.write_text(person() + tool(SHOW, path=str(self.page)))
        r = self.run_it(json.dumps({"transcript_path": str(self.t)})); self.assertEqual((r.returncode, r.stdout, r.stderr), (0, "", "")); self.assertFalse((self.dir / "state").exists())

    def test_a_check_that_fails_lets_the_turn_end(self):
        (self.dir / "state/hotiron").mkdir(parents=True); (self.dir / "state/hotiron/stack.db").write_text("not a list")
        self.t.write_text(person() + tool(SHOW, path=str(self.page)))
        for text in (json.dumps({"transcript_path": str(self.t)}), "", "[]", "{"):
            r = self.run_it(text); self.assertEqual((r.returncode, r.stdout, r.stderr), (0, "", ""), text)


class Settings(Case):
    def put(self, **k):
        return list(turn.setup(command="/opt/hotiron", **k))

    def test_it_goes_in_beside_what_is_there_and_comes_out_again(self):
        f = self.dir / ".claude/settings.json"; f.parent.mkdir(); mine = {"model": "x", "hooks": {"Stop": [{"hooks": [{"type": "command", "command": "mine"}]}]}}
        f.write_text(json.dumps(mine)); f.chmod(0o600); (self.dir / ".codex").mkdir()
        self.assertEqual(len(self.put()), 2, "only the programs that are here"); self.assertEqual(json.loads(f.read_text()), mine, "asking changes nothing")
        self.put(put=True); got = json.loads(f.read_text()); self.assertEqual(got["hooks"]["Stop"][0], mine["hooks"]["Stop"][0]); self.assertEqual(len(got["hooks"]["Stop"]), 2)
        self.assertEqual(f.stat().st_mode & 0o777, 0o600); self.assertIn("Stop", json.loads((self.dir / ".codex/hooks.json").read_text())["hooks"])
        self.put(put=True); self.assertEqual(json.loads(f.read_text()), got, "asked twice, there is one"); self.assertIn("check on", self.put()[0])
        self.assertEqual(json.loads(next((self.dir / "state/hotiron/settings-before").glob("claude-settings.json.*")).read_text()), mine, "the file as it was is kept")
        self.put(undo=True); self.assertEqual(json.loads(f.read_text()), mine)

    def test_a_check_of_their_own_is_left_to_do_it(self):
        f = self.dir / ".claude/settings.json"; f.parent.mkdir(); text = json.dumps({"hooks": {"Stop": [{"hooks": [{"type": "command", "command": "python3 my-hotiron-check.py"}]}]}}); f.write_text(text)
        self.assertIn("a check of your own", self.put(put=True)[0]); self.put(undo=True); self.assertEqual(f.read_text(), text)

    def test_settings_that_cant_be_read_are_left_alone(self):
        f = self.dir / ".claude/settings.json"; f.parent.mkdir(); f.write_text("{ // mine\n}")
        self.assertIn("left alone", self.put(put=True)[0]); self.assertEqual(f.read_text(), "{ // mine\n}")

    def test_what_it_puts_in_runs_and_is_silent_once_hotiron_is_gone(self):
        (self.dir / ".claude").mkdir(); self.put(put=True); run = json.loads((self.dir / ".claude/settings.json").read_text())["hooks"]["Stop"][0]["hooks"][0]["command"]
        r = subprocess.run(["sh", "-c", run], input="{}", capture_output=True, text=True); self.assertEqual((r.returncode, r.stdout, r.stderr), (0, "", ""))


if __name__ == "__main__":
    unittest.main()
