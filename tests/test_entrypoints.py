"""Regression checks through the shipped CLI and hidden GUI entry points."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class EntryPoints(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="missingpiece-", dir=ROOT / "tests")
        self.addCleanup(self.temp.cleanup)
        self.folder = Path(self.temp.name) / "case"

    def process(self, args, request=None, code=0):
        p = subprocess.run([sys.executable, "-m", "missingpiece", *args], input=json.dumps(request) if request is not None else None, capture_output=True, text=True, cwd=ROOT, timeout=30)
        self.assertEqual(p.returncode, code, p.stdout + p.stderr)
        self.assertFalse(p.stderr, p.stderr)
        return json.loads(p.stdout)

    def cli(self, request, code=0):
        return self.process(["cli", "--case", str(self.folder)], request, code)

    def create(self):
        return self.cli(dict(op="create", title="Disposable fictional case"))

    def demo(self):
        return self.process(["demo", "--case", str(self.folder)])["result"]

    def test_demo_dates_conflicts_and_ranking(self):
        r = self.demo()
        self.assertEqual(r["duplicate_check"]["duplicate_of"], "E0001")
        report = r["report"]
        self.assertEqual(len(report["evidence"]), 3)
        self.assertEqual(len(report["confirmed"]), 2)
        conflicts = [c["facts"] for c in report["contradictions"]]
        self.assertNotIn(["F0001", "F0002"], conflicts)
        self.assertIn(["F0001", "F0003"], conflicts)
        self.assertIn(["F0004", "F0005"], conflicts)
        self.assertAlmostEqual(report["next_clues"][0]["expected_eliminated"], 4 / 3, places=5)
        self.assertEqual(report["next_clues"][0]["guaranteed_eliminated"], 1)
        self.assertEqual(report["next_clues"][-1]["expected_eliminated"], 0)
        self.assertTrue(report["next_clues"][0]["source_details"])

    def test_reports_are_byte_deterministic(self):
        self.demo()
        def raw():
            return subprocess.check_output([sys.executable, "-m", "missingpiece", "cli", "--case", str(self.folder)], input=b'{"op":"report"}', cwd=ROOT)
        self.assertEqual(raw(), raw())

    def test_no_overwrite_on_create_or_demo(self):
        self.demo()
        before = (self.folder / "case.json").read_bytes()
        self.cli(dict(op="create", title="Overwrite"), code=1)
        self.process(["demo", "--case", str(self.folder)], code=1)
        self.assertEqual(before, (self.folder / "case.json").read_bytes())

    def test_copy_survives_source_loss_and_duplicate_is_not_added(self):
        self.create()
        source = Path(self.temp.name) / "one.txt"
        source.write_bytes(b"fictional evidence")
        a = self.cli(dict(op="add_evidence", title="One", mode="copy", source=str(source)))["result"]
        other = Path(self.temp.name) / "two.bin"
        other.write_bytes(source.read_bytes())
        b = self.cli(dict(op="add_evidence", title="Duplicate", mode="copy", source=str(other)))["result"]
        self.assertEqual(b["duplicate_of"], a["id"])
        source.unlink()
        self.assertEqual((self.folder / a["stored_path"]).read_bytes(), b"fictional evidence")
        self.assertFalse((self.folder / ".attachment.tmp").exists())

    def test_note_does_not_read_source_or_hash(self):
        self.create()
        r = self.cli(dict(op="add_evidence", title="No copy", mode="note", source="Z:/does-not-exist/private.jpg", notes="Metadata only"))["result"]
        self.assertIsNone(r["sha256"])
        self.assertIsNone(r["stored_path"])
        self.assertFalse((self.folder / "attachments").exists())

    def test_link_stores_no_copy(self):
        self.create()
        source = Path(self.temp.name) / "prop.txt"
        source.write_text("Fictional", encoding="utf-8")
        r = self.cli(dict(op="add_evidence", title="Link", mode="link", source=str(source)))["result"]
        self.assertEqual(r["source"], str(source.resolve()))
        self.assertTrue(r["sha256"])
        self.assertFalse((self.folder / "attachments").exists())

    def test_invalid_mutations_preserve_case(self):
        self.create()
        before = (self.folder / "case.json").read_bytes()
        for req in [dict(op="add_fact", field="date", value="x", status="confirmed"), dict(op="add_fact", field="date", value="x", start="2001-02-29", end="2001-03-01"), dict(op="add_fact", field="date", value="x", start="2001-10-20", end="2001-10-01"), dict(op="add_fact", field="venue", value="x", sources=["E9999"]), dict(op="add_clue", field="date", question="What date?", explanation="Because"), dict(op="add_evidence", title="x", mode="invalid"), dict(op="unknown")]:
            self.cli(req, code=1)
            self.assertEqual(before, (self.folder / "case.json").read_bytes())

    def test_missing_attributes_block_score(self):
        self.demo()
        self.cli(dict(op="add_hypothesis", label="Unknown date", attributes=dict(venue="School gym")))
        clues = self.cli(dict(op="report"))["result"]["next_clues"]
        date_clue = next(c for c in clues if c["field"] == "date")
        self.assertIsNone(date_clue["expected_eliminated"])
        self.assertEqual(date_clue["missing_attributes"], ["H0004"])

    def test_assessments_and_explicit_elimination(self):
        self.demo()
        self.cli(dict(op="set_fact_status", id="F0004", status="guess"))
        self.cli(dict(op="set_hypothesis_state", id="H0003", state="ruled_out", reason="Disposable manual assessment"))
        report = self.cli(dict(op="report"))["result"]
        self.assertEqual(len(report["confirmed"]), 1)
        self.assertEqual(report["next_clues"][0]["field"], "venue")
        self.assertEqual(report["next_clues"][0]["expected_eliminated"], 1)
        self.cli(dict(op="set_hypothesis_state", id="H0003", state="plausible", reason="Reconsidered"))
        self.assertEqual(self.cli(dict(op="report"))["result"]["next_clues"][0]["remaining"], 3)

    def test_zero_and_one_possibility(self):
        self.demo()
        for id_ in ("H0001", "H0002"):
            self.cli(dict(op="set_hypothesis_state", id=id_, state="ruled_out", reason="Test"))
        self.assertEqual(self.cli(dict(op="report"))["result"]["next_clues"][0]["expected_eliminated"], 0)
        self.cli(dict(op="set_hypothesis_state", id="H0003", state="ruled_out", reason="Test"))
        self.assertIsNone(self.cli(dict(op="report"))["result"]["next_clues"][0]["expected_eliminated"])

    def test_lock_blocks_mutation(self):
        self.create()
        lock = self.folder / ".missingpiece.lock"
        lock.write_text("test")
        self.assertIn("busy", self.cli(dict(op="add_evidence", title="Test"), code=1)["error"])
        self.assertTrue(lock.exists())

    def test_damaged_case_is_preserved(self):
        self.create()
        (self.folder / "case.json").write_text("{broken")
        self.cli(dict(op="add_evidence", title="Test"), code=1)
        self.assertEqual((self.folder / "case.json").read_text(), "{broken")

    def test_hidden_gui_entrypoint(self):
        self.demo()
        result = self.process(["gui", "--case", str(self.folder), "--smoke-test"])
        self.assertFalse(result["windows_mapped"])
        self.assertEqual(result["tabs"], 6)
        self.assertEqual(result["evidence_rows"], 4)
        self.assertEqual(len(self.cli(dict(op="show"))["result"]["evidence"]), 4)

    @unittest.skipUnless(os.name == "nt", "Windows launcher")
    def test_windows_launcher_hidden(self):
        self.demo()
        # cmd.exe needs an outer quote pair around a quoted batch path with spaces.
        command = f'cmd.exe /d /s /c ""{ROOT / "Start Missing Piece.cmd"}" --case "{self.folder}" --smoke-test"'
        env = dict(os.environ)
        # A downloaded source package has no machine-local interpreter override.
        # Supply the test interpreter through this subprocess's PATH only.
        # cmd.exe ignores inherited PATH values exceeding its length limit.
        env["PATH"] = str(Path(sys.executable).parent) + os.pathsep + str(Path(os.environ["SystemRoot"]) / "System32")
        p = subprocess.run(command, capture_output=True, text=True, cwd=ROOT, env=env, timeout=30)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertFalse(json.loads(p.stdout)["windows_mapped"])

    @unittest.skipUnless(os.name == "nt", "Windows launcher")
    def test_portable_launcher_without_local_override(self):
        self.demo()
        launcher = Path(self.temp.name) / "Start Missing Piece.cmd"
        shutil.copyfile(ROOT / "Start Missing Piece.cmd", launcher)
        env = dict(os.environ)
        env["PYTHONPATH"] = str(ROOT)
        env["PATH"] = str(Path(sys.executable).parent) + os.pathsep + str(Path(os.environ["SystemRoot"]) / "System32")
        command = f'cmd.exe /d /s /c ""{launcher}" --case "{self.folder}" --smoke-test"'
        p = subprocess.run(command, capture_output=True, text=True, cwd=ROOT, env=env, timeout=30)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertFalse(json.loads(p.stdout)["windows_mapped"])


if __name__ == "__main__":
    unittest.main()
