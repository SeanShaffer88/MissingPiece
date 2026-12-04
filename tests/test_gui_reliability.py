from pathlib import Path
import tkinter as tk
import unittest
import test_entrypoints as support
from missingpiece.gui import App
from missingpiece.core import Case


class GuiReliability(unittest.TestCase):
    setUp = support.EntryPoints.setUp
    process = support.EntryPoints.process
    demo = support.EntryPoints.demo

    def app(self):
        self.demo()
        root = tk.Tk()
        root.withdraw()
        self.addCleanup(root.destroy)
        return root, App(root, self.folder)

    def test_edit_forms_use_evidence_titles_and_prediction_rows(self):
        root, app = self.app()
        for tab, id_, values in [
            ("Evidence", "E0002", dict(notes="Changed through form")),
            ("Facts & guesses", "F0002", dict(value="Corrected through form")),
            ("Possibilities", "H0001", dict(attributes={"date": "2001-10-12", "venue": "Gym; east wing"})),
            ("Next clues", "C0001", dict(question="Check the original date"))]:
            app.trees[tab].selection_set(id_)
            form = app.edit_selected(tab, hidden=True)
            for key, value in values.items():
                form.variables[key].set(value)
            form.variables["reason"].set("Fictional GUI correction")
            if "sources" in form.variables:
                picker = form.variables["sources"]
                self.assertIn("Fictional ticket", picker.list.get(0))
                picker.set(["E0001"])
            form.save()
            self.assertIsNotNone(form.result, form.error.cget("text") if form.winfo_exists() else "")
        self.assertEqual(len(app.case.run(dict(op="history"))), 4)
        self.assertEqual(app.case.read()["hypotheses"][0]["attributes"]["venue"], "Gym; east wing")
        history = app.history(hidden=True)
        self.assertFalse(history.winfo_ismapped())
        history.destroy()
        self.assertFalse(root.winfo_ismapped())

    def test_backup_restore_and_recovery_forms(self):
        root, app = self.app()
        archive = Path(self.temp.name) / "backup.zip"
        form = app.backup(hidden=True)
        form.variables["destination"].set(str(archive))
        form.save()
        self.assertTrue(archive.exists())
        restored = Path(self.temp.name) / "restored"
        form = app.restore_backup(hidden=True)
        form.variables["source"].set(str(archive))
        form.variables["destination"].set(str(restored))
        form.save()
        self.assertEqual(app.case.folder, restored.resolve())
        # Use original case with a valid previous save, then corrupt the live JSON.
        app.case = Case(self.folder)
        app.case.path.write_text("broken")
        app.refresh()
        self.assertIsNone(app.report)
        self.assertFalse(app.trees["Evidence"].get_children())
        recovered = Path(self.temp.name) / "recovered"
        form = app.recover_previous(hidden=True)
        form.variables["destination"].set(str(recovered))
        form.save()
        self.assertEqual(app.case.folder, recovered.resolve())
        self.assertTrue(app.report)

    def test_invalid_correction_keeps_form_and_original(self):
        root, app = self.app()
        app.trees["Facts & guesses"].selection_set("F0002")
        before = app.case.path.read_bytes()
        form = app.edit_selected("Facts & guesses", hidden=True)
        form.variables["value"].set("Typo")
        form.save()
        self.assertIsNone(form.result)
        self.assertTrue(form.winfo_exists())
        self.assertIn("reason", form.error.cget("text"))
        self.assertEqual(app.case.path.read_bytes(), before)
        form.destroy()
