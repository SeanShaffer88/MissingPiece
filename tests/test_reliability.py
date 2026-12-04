import errno
import json
import subprocess
import sys
from pathlib import Path
import unittest
from unittest.mock import patch
import zipfile
import test_entrypoints as support
from missingpiece.core import Case, CaseError


class Reliability(unittest.TestCase):
    setUp = support.EntryPoints.setUp
    process = support.EntryPoints.process
    cli = support.EntryPoints.cli
    create = support.EntryPoints.create
    demo = support.EntryPoints.demo

    def test_overlapping_dated_venues_still_conflict(self):
        self.create()
        for venue in ("Gym", "Hall"):
            self.cli(dict(op="add_fact", field="venue", value=venue, start="2001-10-10", end="2001-10-14"))
        self.assertEqual(len(self.cli(dict(op="report"))["result"]["contradictions"]), 1)

    def test_explicit_date_type_supports_custom_date_field(self):
        self.create()
        for value, start, end in [("Broad memory", "2001-10-10", "2001-10-14"), ("Ticket", "2001-10-12", "2001-10-12")]:
            self.cli(dict(op="add_fact", field="dance day", kind="date", value=value, start=start, end=end))
        self.assertEqual(self.cli(dict(op="report"))["result"]["contradictions"], [])

    def test_edits_record_old_and_new_values_with_reasons(self):
        self.demo()
        for op, id_, changes in [("edit_evidence", "E0002", {"notes": "Corrected fictional note"}), ("edit_fact", "F0002", {"value": "Corrected memory"}), ("edit_hypothesis", "H0001", {"label": "Corrected possibility", "attributes": {"date": "2001-10-12", "venue": "Gym; east wing"}}), ("edit_clue", "C0001", {"question": "Corrected question"})]:
            self.cli(dict(op=op, id=id_, changes=changes, reason="Read the fictional prop again"))
        history = self.cli(dict(op="history"))["result"]
        self.assertEqual(len(history), 4)
        self.assertEqual(history[0]["before"]["notes"], "I remember a dance sometime October 10–14. Could have been the community hall. This is invented test data.")
        self.assertEqual(history[0]["after"]["notes"], "Corrected fictional note")
        self.assertEqual(len(self.cli(dict(op="history", id="F0002"))["result"]), 1)
        before = (self.folder / "case.json").read_bytes()
        self.cli(dict(op="edit_fact", id="F0002", changes={"value": "oops"}), code=1)
        self.cli(dict(op="edit_fact", id="F0002", changes={"sources": ["E9999"]}, reason="Bad reference"), code=1)
        self.assertEqual(before, (self.folder / "case.json").read_bytes())

    def test_integrity_repair_and_preserve_original_bytes(self):
        self.create()
        original = Path(self.temp.name) / "original.txt"
        moved = Path(self.temp.name) / "moved.txt"
        original.write_bytes(b"Fictional original")
        self.cli(dict(op="add_evidence", title="Link", mode="link", source=str(original)))
        self.assertEqual(self.cli(dict(op="check_evidence"))["result"][0]["status"], "ok")
        original.rename(moved)
        self.assertEqual(self.cli(dict(op="check_evidence"))["result"][0]["status"], "missing")
        self.cli(dict(op="repair_evidence", id="E0001", source=str(moved), reason="Moved fictional file"))
        moved.write_bytes(b"Changed")
        self.assertEqual(self.cli(dict(op="check_evidence"))["result"][0]["status"], "changed")
        self.cli(dict(op="preserve_evidence", id="E0001", reason="Keep original"), code=1)
        moved.write_bytes(b"Fictional original")
        self.cli(dict(op="preserve_evidence", id="E0001", reason="Keep original"))
        moved.unlink()
        self.assertEqual(self.cli(dict(op="check_evidence"))["result"][0]["status"], "ok")
        self.assertEqual(len(self.cli(dict(op="history"))["result"]), 2)

    def test_repair_copy_keeps_history_and_original_id(self):
        self.demo()
        (self.folder / "attachments" / "E0001.txt").write_bytes(b"Changed copy")
        repaired = self.cli(dict(op="repair_evidence", id="E0001", source=str(self.folder / "fictional-ticket.txt"), reason="Restore original bytes"))["result"]
        self.assertEqual(repaired["id"], "E0001")
        self.assertNotEqual(repaired["stored_path"], "attachments/E0001.txt")
        self.assertEqual(self.cli(dict(op="check_evidence", id="E0001"))["result"][0]["status"], "ok")

    def test_backup_restore_round_trip_and_no_overwrite(self):
        self.demo()
        self.cli(dict(op="edit_fact", id="F0002", changes={"notes": "More context"}, reason="Fictional correction"))
        backup = Path(self.temp.name) / "backup.zip"
        restored = Path(self.temp.name) / "restored"
        expected = self.cli(dict(op="show"))["result"]
        self.cli(dict(op="backup", destination=str(backup)))
        self.cli(dict(op="backup", destination=str(backup)), code=1)
        self.cli(dict(op="restore_backup", source=str(backup), destination=str(restored)))
        self.assertEqual(Case(restored).read(), expected)
        self.assertEqual(Case(restored).check_evidence("E0001")[0]["status"], "ok")
        self.cli(dict(op="restore_backup", source=str(backup), destination=str(restored)), code=1)

    def test_recover_previous_from_corrupted_case_without_changing_original(self):
        self.demo()
        expected = json.loads((self.folder / "case.previous.json").read_text(encoding="utf-8"))
        (self.folder / "case.json").write_text("broken")
        (self.folder / ".missingpiece.lock").write_text("Simulated crashed writer")
        dest = Path(self.temp.name) / "recovered"
        self.cli(dict(op="recover_previous", destination=str(dest)))
        self.assertEqual(Case(dest).read(), expected)
        self.assertEqual((self.folder / "case.json").read_text(), "broken")
        self.assertTrue((self.folder / ".missingpiece.lock").exists())

    def test_restore_rejects_bad_hash_and_unsafe_zip(self):
        self.demo()
        source = Path(self.temp.name) / "bad.zip"
        destination = Path(self.temp.name) / "restored"
        for entries in [{"../escape": b"bad"}, {"case.json": b"{}", "backup-manifest.json": json.dumps(dict(format="missingpiece-backup-1", files={"case.json": "bad"})).encode()}]:
            with zipfile.ZipFile(source, "w") as z:
                for name, value in entries.items():
                    z.writestr(name, value)
            self.cli(dict(op="restore_backup", source=str(source), destination=str(destination)), code=1)
            self.assertFalse(destination.exists())
        self.assertFalse((Path(self.temp.name) / "escape").exists())

    def test_record_validation_preserves_invalid_file(self):
        self.demo()
        data = self.cli(dict(op="show"))["result"]
        for mutate in [lambda d: d["facts"][0].pop("value"), lambda d: d["evidence"][0].update(stored_path="../outside.txt"), lambda d: d["facts"][0].update(sources=["E9999"]), lambda d: d["hypotheses"][0].update(attributes=[]), lambda d: d["facts"].append(d["facts"][0])]:
            candidate = json.loads(json.dumps(data))
            mutate(candidate)
            raw = json.dumps(candidate).encode()
            (self.folder / "case.json").write_bytes(raw)
            self.cli(dict(op="report"), code=1)
            self.cli(dict(op="add_evidence", title="Must not write"), code=1)
            self.assertEqual((self.folder / "case.json").read_bytes(), raw)

    def test_disk_full_and_replace_failure_preserve_case_and_remove_new_copy(self):
        self.demo()
        case = Case(self.folder)
        raw = case.path.read_bytes()
        source = Path(self.temp.name) / "another.txt"
        source.write_bytes(b"New fictional evidence")
        import missingpiece.core as core
        replace = core.os.replace
        def failing_replace(src, dest):
            if Path(dest) == case.path:
                raise OSError(errno.ENOSPC, "Injected disk-full during commit")
            return replace(src, dest)
        with patch.object(core.os, "replace", side_effect=failing_replace):
            with self.assertRaises(OSError):
                case.run(dict(op="add_evidence", title="New file", mode="copy", source=str(source)))
        self.assertEqual(case.path.read_bytes(), raw)
        self.assertEqual(len(list((self.folder / "attachments").iterdir())), 1)
        self.assertFalse((self.folder / ".missingpiece.lock").exists())
        self.assertFalse((self.folder / "case.json.tmp").exists())
        with patch.object(core.json, "dump", side_effect=OSError(errno.ENOSPC, "Injected write failure")):
            with self.assertRaises(OSError):
                case.run(dict(op="edit_fact", id="F0002", changes={"value": "Changed"}, reason="Test"))
        self.assertEqual(case.path.read_bytes(), raw)

    def test_backup_never_reads_external_links(self):
        self.create()
        source = Path(self.temp.name) / "link.txt"
        source.write_bytes(b"Linked fictional file")
        self.cli(dict(op="add_evidence", title="Link", mode="link", source=str(source)))
        source.unlink()
        dest = Path(self.temp.name) / "backup.zip"
        self.cli(dict(op="backup", destination=str(dest)))
        self.cli(dict(op="restore_backup", source=str(dest), destination=str(Path(self.temp.name) / "restored")))

    def test_process_interrupted_before_commit_recovers_without_unlocking_source(self):
        self.demo()
        before = (self.folder / "case.json").read_bytes()
        script = '''
import os,sys
from pathlib import Path
from missingpiece.core import Case
case=Case(sys.argv[1])
real=os.replace
def interrupted(src,dst):
    if Path(dst)==case.path:
        os._exit(91)
    return real(src,dst)
os.replace=interrupted
case.run(dict(op="edit_fact",id="F0002",changes={"value":"Interrupted"},reason="Fictional crash test"))
'''
        p = subprocess.run([sys.executable, "-c", script, str(self.folder)], cwd=support.ROOT, capture_output=True, timeout=30)
        self.assertEqual(p.returncode, 91)
        self.assertEqual((self.folder / "case.json").read_bytes(), before)
        self.assertTrue((self.folder / ".missingpiece.lock").exists())
        recovered = Path(self.temp.name) / "after-crash"
        self.cli(dict(op="recover_previous", destination=str(recovered)))
        self.assertEqual((recovered / "case.json").read_bytes(), before)
        self.assertTrue((self.folder / ".missingpiece.lock").exists())
