"""The one matcher behind the keys card's search, the settings book's, and file names in the search over every page, run as the window runs it."""
import json, shutil, subprocess, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
KEYS = [["Ctrl Shift C", "Copy your new notes"], ["Ctrl Shift Enter", "Send your notes to the agent"], ["Ctrl F", "Find words on this page"],
        ["Ctrl B", "Open the page in your web browser"], ["Esc", "From the page to the cards"]]


def run(code):
    """Evaluate code with fuzzy.js loaded, as JSON."""
    lib = (ROOT / "window/fuzzy.js").read_text().replace(".pragma library", "", 1)
    out = subprocess.run(["node", "-e", lib + "\nconsole.log(JSON.stringify(" + code + "))"], capture_output=True, text=True, timeout=20)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


@unittest.skipUnless(shutil.which("node"), "no node here")
class Fuzzy(unittest.TestCase):
    def find(self, q):
        return [KEYS[h["index"]][1] for h in run(f"find({json.dumps(q)}, {json.dumps(KEYS)})")]

    def test_letters_in_order_find_a_key(self):
        self.assertEqual(self.find("cpy nts"), ["Copy your new notes"])
        self.assertEqual(self.find("brwsr"), ["Open the page in your web browser"])

    def test_letters_strung_across_a_sentence_are_not_a_match(self):
        self.assertEqual(self.find("screen"), [], "s, c, r, e, e, n from six different words")
        self.assertEqual(self.find("cpy"), ["Copy your new notes"])

    def test_every_word_must_be_found(self):
        self.assertEqual(self.find("notes zebra"), [])
        self.assertEqual(self.find("qqq"), [])

    def test_a_whole_word_ranks_above_letters_in_order(self):
        self.assertEqual(self.find("notes")[:2], ["Copy your new notes", "Send your notes to the agent"])
        self.assertEqual(self.find("page")[0], "Find words on this page", "a whole word, before the same word made of scattered letters")

    def test_the_key_itself_is_searched(self):
        self.assertEqual(self.find("ctrl f")[0], "Find words on this page", "the whole of what was typed, as written, ranks first")
        self.assertEqual(self.find("esc"), ["From the page to the cards"])

    def test_nothing_typed_finds_nothing(self):
        self.assertEqual(self.find(""), [])
        self.assertEqual(self.find("   "), [])

    def test_what_matched_is_given_back_to_be_lit(self):
        got = run('match("cpy nts", ["Ctrl Shift C", "Copy your new notes"])')
        self.assertEqual(got["marks"][0], [])
        self.assertEqual(sorted(got["marks"][1]), [0, 2, 3, 14, 16, 18], "c_p_y of Copy, then n_t_s of notes, the closest run")
        self.assertEqual(run('lit("a<b", [1], "#fff")'), 'a<b><font color="#fff">&lt;</font></b>b', "the rest is escaped")

    FILES = [[1, "/home/x/reports/market/brief.html"], [2, "/home/x/reports/2026-market-brief.html"], [3, "/home/x/garden/brief.html"], [4, "/home/x/brief/seeds.html"], [5, "/home/x/garden/bean plan.md"]]

    def files(self, q):
        return [h["id"] for h in run(f"files({json.dumps(q)}, {json.dumps(self.FILES)})")]

    def test_a_file_is_found_by_its_name_and_its_folder_only_narrows(self):
        self.assertEqual(self.files("mktbrf"), [2], "letters in order")
        self.assertEqual(self.files("brief"), [1, 3, 2], "the very name first; a folder called brief is no file called brief")
        self.assertEqual(self.files("garden brief"), [3])
        self.assertEqual(self.files("garden"), [])
        self.assertEqual(self.files(""), [])

    def test_a_whole_path_or_address_finds_its_file_first(self):
        self.assertEqual(self.files("/home/x/garden/brief.html")[0], 3)
        self.assertEqual(self.files("file:///home/x/garden/bean%20plan.md"), [5])

    def test_a_name_as_typed_is_told_from_its_letters_in_order(self):
        sure = lambda q: [h["sure"] for h in run(f"files({json.dumps(q)}, {json.dumps(self.FILES)})")]
        self.assertEqual((sure("seeds"), sure("sds"), sure("market brf")[:1]), ([True], [False], [False]))


if __name__ == "__main__":
    unittest.main()
