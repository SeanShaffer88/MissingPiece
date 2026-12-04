"""Native Tk interface; shares every operation with the JSON CLI."""
import json
from pathlib import Path
import tkinter as tk
from tkinter import font as tkfont
from tkinter import ttk, filedialog, messagebox
from .core import Case, CaseError
from .widgets import EvidencePicker, Predictions, WrapBar


class Form(tk.Toplevel):
    def __init__(self, parent, title, fields, submit, hidden=False, evidence=(), predictions=()):
        super().__init__(parent)
        self.withdraw()
        self.title(title)
        self.transient(parent)
        self.result = None
        self.variables = {}
        self.submit_action = submit
        self.hidden = hidden
        self.widgets = {}
        canvas = tk.Canvas(self, highlightthickness=0)
        scrollbar = ttk.Scrollbar(self, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)
        body = ttk.Frame(canvas, padding=20)
        window = canvas.create_window((0, 0), window=body, anchor="nw")
        body.bind("<Configure>", lambda event: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.bind("<Configure>", lambda event: canvas.itemconfigure(window, width=max(event.width, body.winfo_reqwidth())))
        self.bind("<Next>", lambda event: canvas.yview_scroll(1, "pages"))
        self.bind("<Prior>", lambda event: canvas.yview_scroll(-1, "pages"))
        for row, (key, label, default, choices) in enumerate(fields):
            ttk.Label(body, text=label, wraplength=220).grid(row=row, column=0, sticky="nw", padx=(0, 15), pady=6)
            variable = tk.StringVar(self, value=default) if not isinstance(default, dict) else None
            if key == "sources":
                entry = variable = EvidencePicker(body, evidence, default)
            elif key == "attributes":
                entry = variable = Predictions(body, default, predictions)
            else:
                entry = ttk.Combobox(body, textvariable=variable, values=choices, state="normal" if key == "field" else "readonly", width=48) if choices else ttk.Entry(body, textvariable=variable, width=51)
            self.variables[key] = variable
            self.widgets[key] = entry
            entry.grid(row=row, column=1, sticky="ew", pady=6)
            if key == "source":
                ttk.Button(body, text="Choose file…", command=lambda v=variable: self.choose(v)).grid(row=row, column=2, padx=6)
            elif key in ("folder", "destination"):
                ttk.Button(body, text="Browse…", command=lambda v=variable, k=key: self.choose_destination(v, k)).grid(row=row, column=2, padx=6)
        self.error = ttk.Label(body, text="", foreground="#a21d22", wraplength=500)
        self.error.grid(row=len(fields), column=0, columnspan=3, sticky="w")
        ttk.Button(body, text="Save", command=self.save).grid(row=len(fields) + 1, column=1, sticky="e", pady=(16, 0))
        ttk.Button(body, text="Cancel", command=self.destroy).grid(row=len(fields) + 1, column=0, sticky="w", pady=(16, 0))
        self.bind("<Control-Return>", lambda event: self.save())
        self.bind("<Escape>", lambda event: self.destroy())
        self.update_idletasks()
        self.geometry(f"{min(body.winfo_reqwidth() + 28, self.winfo_screenwidth() - 80)}x{min(body.winfo_reqheight() + 8, self.winfo_screenheight() - 140)}")
        if not hidden:
            self.deiconify()
            self.grab_set()
            first = next(iter(self.widgets.values()), None)
            if first:
                first.focus_set()

    def choose(self, variable):
        name = filedialog.askopenfilename(parent=self, title="Choose only the evidence you want to add")
        if name:
            variable.set(name)

    def choose_destination(self, variable, key):
        if "backup" in self.title().casefold() and key == "destination":
            name = filedialog.asksaveasfilename(parent=self, title="New backup file", defaultextension=".zip", filetypes=[("Case backup", "*.zip")])
        else:
            name = filedialog.askdirectory(parent=self, title="Choose parent folder")
            if name:
                name = str(Path(name) / ("Recovered case" if key == "destination" else "New case"))
        if name:
            variable.set(name)

    def save(self):
        try:
            self.result = self.submit_action({k: v.get() for k, v in self.variables.items()})
        except (CaseError, OSError, ValueError) as exc:
            self.error.configure(text=str(exc))
            return
        self.destroy()


def field(key, label, default="", choices=None):
    return (key, label, default, choices)


class App(ttk.Frame):
    def __init__(self, root, case=None):
        super().__init__(root, padding=16)
        self.pack(fill="both", expand=True)
        self.root = root
        self.case = Case(case) if case else None
        self.report = None
        root.title("Missing Piece")
        root.geometry("1140x780")
        root.minsize(820, 540)
        style = ttk.Style(root)
        style.theme_use("clam")
        style.configure("TButton", padding=(12, 7))
        style.configure("Title.TLabel", font=("Segoe UI", 20, "bold"))
        style.configure("Treeview", rowheight=30, font=("Segoe UI", 10))
        style.configure("Treeview.Heading", font=("Segoe UI", 10, "bold"))
        top = WrapBar(self)
        top.pack(fill="x")
        ttk.Label(top, text="Missing Piece", style="Title.TLabel").pack(side="left")
        for text, command in [("New case", self.new_case), ("Open case", self.open_case), ("Fictional demo", self.demo), ("Refresh", self.refresh)]:
            ttk.Button(top, text=text, command=command).pack(side="left", padx=(10, 0))
        ttk.Label(self, text="Reconstruct an event from evidence you choose. Your case stays in its folder.").pack(anchor="w", pady=(8, 2))
        self.location = ttk.Label(self, text="Create or open a case folder to begin.")
        self.location.pack(anchor="w", pady=(0, 12))
        recovery = WrapBar(self)
        recovery.pack(fill="x", pady=(0, 8))
        for label, command in [("Back up case", self.backup), ("Restore backup", self.restore_backup), ("Recover previous save", self.recover_previous), ("Revision history", self.history)]:
            ttk.Button(recovery, text=label, command=command).pack(side="left", padx=(0, 8))
        self.content = ttk.Panedwindow(self, orient="vertical")
        self.tabs = ttk.Notebook(self.content)
        self.content.add(self.tabs, weight=3)
        self.trees = {}
        self.pages = {}
        columns = {
            "Timeline": [("id", 65), ("date / uncertainty", 190), ("assessment", 100), ("claim", 420), ("sources", 130)],
            "Evidence": [("id", 65), ("title", 260), ("storage", 80), ("source / notes", 460)],
            "Facts & guesses": [("id", 65), ("assessment", 100), ("field", 100), ("claim", 390), ("sources", 120)],
            "Possibilities": [("id", 65), ("possibility", 230), ("state", 100), ("attributes", 340), ("sources", 100)],
            "Next clues": [("id", 65), ("question", 390), ("expected removed", 130), ("at least removed", 120), ("sources", 100)]}
        overview = ttk.Frame(self.tabs, padding=12)
        self.tabs.add(overview, text="Overview")
        self.overview = tk.Text(overview, wrap="word", font=("Segoe UI", 11), padx=14, pady=14, relief="flat")
        self.overview.pack(fill="both", expand=True)
        for name, specs in columns.items():
            page = ttk.Frame(self.tabs, padding=10)
            self.pages[name] = page
            self.tabs.add(page, text=name)
            bar = WrapBar(page)
            bar.pack(fill="x", pady=(0, 8))
            if name == "Evidence":
                ttk.Button(bar, text="Add evidence", command=self.add_evidence).pack(side="left")
                for label, action in [("Check files", self.check_files), ("Repair file", self.repair_file), ("Keep a copy", self.preserve_file)]:
                    ttk.Button(bar, text=label, command=action).pack(side="left", padx=(6, 0))
            elif name in ("Timeline", "Facts & guesses"):
                ttk.Button(bar, text="Add claim", command=self.add_fact).pack(side="left")
                if name == "Facts & guesses":
                    for status in ("confirmed", "guess"):
                        ttk.Button(bar, text=f"Mark {status}", command=lambda s=status: self.set_fact(s)).pack(side="left", padx=8)
            elif name == "Possibilities":
                ttk.Button(bar, text="Add possibility", command=self.add_hypothesis).pack(side="left")
                ttk.Button(bar, text="Change selected state", command=self.set_hypothesis).pack(side="left", padx=8)
            else:
                ttk.Button(bar, text="Add next clue", command=self.add_clue).pack(side="left")
            ttk.Button(bar, text="Edit selected", command=lambda n=name: self.edit_selected(n)).pack(side="left", padx=(6, 0))
            area = ttk.Frame(page)
            area.pack(fill="both", expand=True)
            tree = ttk.Treeview(area, columns=[s[0] for s in specs], show="headings", selectmode="browse")
            for label, width in specs:
                tree.heading(label, text=label.capitalize())
                minimum = tkfont.Font(root, font=("Segoe UI", 10, "bold")).measure(label.capitalize()) + 24
                if label == "id":
                    minimum = max(minimum, tkfont.Font(root, font=("Segoe UI", 10)).measure("E0001") + 24)
                tree.column(label, width=max(width, minimum), minwidth=minimum, stretch=label not in ("id", "assessment", "state", "storage"))
            scroll = ttk.Scrollbar(area, orient="vertical", command=tree.yview)
            horizontal = ttk.Scrollbar(area, orient="horizontal", command=tree.xview)
            tree.configure(yscrollcommand=scroll.set, xscrollcommand=horizontal.set)
            scroll.pack(side="right", fill="y")
            horizontal.pack(side="bottom", fill="x")
            tree.pack(side="left", fill="both", expand=True)
            tree.bind("<<TreeviewSelect>>", lambda event, n=name: self.details(n))
            self.trees[name] = tree
        detail_frame = ttk.Frame(self.content)
        self.content.add(detail_frame, weight=1)
        self.detail = tk.Text(detail_frame, height=9, wrap="word", font=("Segoe UI", 10), padx=12, pady=10, relief="flat")
        detail_scroll = ttk.Scrollbar(detail_frame, orient="vertical", command=self.detail.yview)
        self.detail.configure(yscrollcommand=detail_scroll.set)
        detail_scroll.pack(side="right", fill="y")
        self.detail.pack(side="left", fill="both", expand=True)
        self.detail_scroll = detail_scroll
        self.write(self.detail, "Choose a row to see its source, uncertainty, or ranking explanation. Confirmed means you assessed the claim; the app does not independently verify it.")
        self.status = ttk.Label(self, text="Offline • No accounts • No automatic searching or outreach")
        self.status.pack(side="bottom", anchor="w", pady=(10, 0))
        self.content.pack(fill="both", expand=True)
        self.content.bind("<Configure>", lambda event: self.content.sashpos(0, int(event.height * .65)))
        self.bind("<Configure>", lambda event: self.location.configure(wraplength=max(250, event.width - 30)))
        self.refresh()

    @staticmethod
    def write(widget, text):
        widget.configure(state="normal")
        widget.delete("1.0", "end")
        widget.insert("1.0", text)
        widget.configure(state="disabled")

    def new_case(self):
        def save(v):
            c = Case(v["folder"])
            c.run(dict(op="create", title=v["title"]))
            self.case = c
            self.refresh()
        Form(self.root, "Create local case", [field("title", "Case title"), field("folder", "New case folder (full path)")], save)

    def open_case(self):
        folder = filedialog.askdirectory(parent=self.root, title="Open a folder containing case.json")
        if folder:
            c = Case(folder)
            try:
                c.run(dict(op="report"))
            except (CaseError, OSError) as exc:
                messagebox.showerror("Could not open case", str(exc), parent=self.root)
                return
            self.case = c
            self.refresh()

    def demo(self):
        from .demo import create_demo
        def save(v):
            create_demo(v["folder"])
            self.case = Case(v["folder"])
            self.refresh()
        Form(self.root, "Create fictional demo", [field("folder", "New demo folder (full path)", str(Path.cwd() / "cases" / "fictional-dance"))], save)

    def form(self, title, fields, convert, hidden=False):
        if not self.case:
            messagebox.showinfo("Open a case", "Create or open a case folder first.", parent=self.root)
            return
        try:
            data = self.case.read()
        except (CaseError, OSError) as exc:
            self.status.configure(text=str(exc))
            return
        def save(v):
            result = self.case.run(convert(v))
            self.refresh()
            if result.get("duplicate_of"):
                self.status.configure(text=f"Exact duplicate of {result['duplicate_of']}; no second item added.")
            return result
        predictions = sorted({k for h in data["hypotheses"] for k in h["attributes"]} | {"date", "venue"})
        return Form(self.root, title, fields, save, hidden=hidden, evidence=data["evidence"], predictions=predictions)

    def selected(self, name, collection):
        if not self.case:
            return None
        ids = self.trees[name].selection()
        if not ids:
            self.status.configure(text="Select a row first.")
            return None
        try:
            return self.case.find(self.case.read()[collection], ids[0])
        except (CaseError, OSError) as exc:
            self.status.configure(text=str(exc))
            return None

    def edit_selected(self, name, hidden=False):
        collection = {"Timeline": "facts", "Facts & guesses": "facts", "Evidence": "evidence", "Possibilities": "hypotheses", "Next clues": "clues"}[name]
        item = self.selected(name, collection)
        if not item:
            return
        op = {"facts": "edit_fact", "evidence": "edit_evidence", "hypotheses": "edit_hypothesis", "clues": "edit_clue"}[collection]
        specifications = {
            "facts": [("field", "Question field"), ("kind", "Claim type"), ("value", "Claim"), ("status", "Your assessment"), ("start", "Earliest date (YYYY-MM-DD)"), ("end", "Latest date (YYYY-MM-DD)"), ("sources", "Supporting evidence"), ("notes", "Notes / uncertainty")],
            "evidence": [("title", "Evidence title"), ("notes", "Notes / provenance")],
            "hypotheses": [("label", "Possibility label"), ("attributes", "Predicted answers"), ("sources", "Supporting evidence")],
            "clues": [("question", "What could you check?"), ("field", "Prediction field"), ("explanation", "Why this clue?"), ("sources", "Supporting evidence")]
        }
        if collection == "evidence" and item["mode"] == "note":
            specifications["evidence"].append(("source", "Reference (not read)"))
        choices = dict(kind=["text", "date"], status=["guess", "confirmed"])
        fields = [field(k, label, item.get(k, "date" if k == "kind" and item.get("field", "").casefold() == "date" else "text"), choices.get(k)) for k, label in specifications[collection]]
        fields.append(field("reason", "Reason for correction"))
        return self.form("Edit selected record", fields, lambda v: dict(op=op, id=item["id"], reason=v.pop("reason"), changes=v), hidden)

    def check_files(self):
        if not self.case:
            return
        try:
            checks = self.case.run(dict(op="check_evidence"))
            self.write(self.detail, "EVIDENCE INTEGRITY — explicitly checked now\n" + "\n".join(f"{r['title']} ({r['id']}): {r['status']}" for r in checks) + "\nChanged bytes must be added as new evidence. Repair accepts only the original recorded bytes.")
            self.status.configure(text=f"Checked {len(checks)} evidence records; notes were not read.")
        except (CaseError, OSError) as exc:
            self.status.configure(text=str(exc))

    def repair_file(self, hidden=False):
        item = self.selected("Evidence", "evidence")
        if item:
            return self.form("Repair file reference", [field("source", "Replacement file with the same bytes"), field("reason", "Reason for repair")], lambda v: dict(op="repair_evidence", id=item["id"], **v), hidden)

    def preserve_file(self, hidden=False):
        item = self.selected("Evidence", "evidence")
        if item:
            return self.form("Keep linked evidence as a copy", [field("reason", "Reason for keeping a copy")], lambda v: dict(op="preserve_evidence", id=item["id"], **v), hidden)

    def backup(self, hidden=False):
        return self.form("Create verified backup", [field("destination", "New backup ZIP filename")], lambda v: dict(op="backup", **v), hidden)

    def restore_backup(self, hidden=False):
        def restore(v):
            result = Case(Path.cwd()).run(dict(op="restore_backup", **v))
            self.case = Case(result["destination"])
            self.refresh()
            return result
        return Form(self.root, "Restore into a new case folder", [field("source", "Backup ZIP"), field("destination", "New case folder")], restore, hidden)

    def recover_previous(self, hidden=False):
        def recover(v):
            result = self.case.run(dict(op="recover_previous", **v))
            self.case = Case(result["destination"])
            self.refresh()
            return result
        if self.case:
            return Form(self.root, "Recover previous save into a new folder", [field("destination", "New recovery folder")], recover, hidden)

    def history(self, hidden=False):
        if not self.case:
            return
        try:
            revisions = self.case.run(dict(op="history"))
        except (CaseError, OSError) as exc:
            self.status.configure(text=str(exc))
            return
        window = tk.Toplevel(self.root)
        window.withdraw()
        window.title("Revision history — original and corrected values")
        window.geometry("850x600")
        text = tk.Text(window, wrap="word", padx=15, pady=15)
        scroll = ttk.Scrollbar(window, command=text.yview)
        text.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        text.pack(side="left", fill="both", expand=True)
        self.write(text, "\n\n".join(f"Revision {r['revision']} — {r['operation']} — {r['reason']}\nBefore: {json.dumps(r['before'], ensure_ascii=False, indent=2)}\nAfter: {json.dumps(r['after'], ensure_ascii=False, indent=2)}" for r in revisions) or "No corrections recorded yet. Earlier v0.1 changes cannot be reconstructed.")
        window.bind("<Escape>", lambda event: window.destroy())
        if not hidden:
            window.deiconify()
        return window

    @staticmethod
    def sources(text):
        if isinstance(text, list):
            return text
        return [x.strip() for x in text.split(",") if x.strip()]

    def add_evidence(self, hidden=False):
        return self.form("Add chosen evidence", [field("title", "Evidence title"), field("mode", "Storage", "note", ["note", "link", "copy"]), field("source", "File path or reference (note = not read)"), field("notes", "Notes / provenance")], lambda v: dict(op="add_evidence", **v), hidden)

    def add_fact(self, hidden=False):
        return self.form("Add a claim", [field("field", "Question field", "venue", ["venue", "date"]), field("kind", "Claim type", "text", ["text", "date"]), field("value", "Claim"), field("status", "Your assessment", "guess", ["guess", "confirmed"]), field("start", "Earliest date (YYYY-MM-DD; optional)"), field("end", "Latest date (same for exact date)"), field("sources", "Supporting evidence"), field("notes", "Reason / uncertainty")], lambda v: dict(op="add_fact", **{**v, "sources": self.sources(v["sources"])}), hidden)

    def add_hypothesis(self, hidden=False):
        def convert(v):
            return dict(op="add_hypothesis", label=v["label"], attributes=v["attributes"], sources=self.sources(v["sources"]))
        return self.form("Add a possibility", [field("label", "Possibility label"), field("attributes", "Predictions", {"date": "2001-10-12", "venue": "School gym"}), field("sources", "Supporting evidence")], convert, hidden)

    def add_clue(self, hidden=False):
        predictions = sorted({k for h in self.report["hypotheses"] for k in h["attributes"]}) if self.report else ["date", "venue"]
        return self.form("Add a next clue", [field("question", "What could you check?"), field("field", "Prediction field to answer", "", predictions or ["date", "venue"]), field("explanation", "Why this clue?"), field("sources", "Evidence pointing to this clue")], lambda v: dict(op="add_clue", **{**v, "sources": self.sources(v["sources"])}), hidden)

    def set_fact(self, status):
        selected = self.trees["Facts & guesses"].selection()
        if selected:
            self.form("Change assessment", [field("reason", "Reason for this assessment")], lambda v: dict(op="set_fact_status", id=selected[0], status=status, **v))

    def set_hypothesis(self):
        selected = self.trees["Possibilities"].selection()
        if selected:
            self.form("Assess possibility", [field("state", "State", "ruled_out", ["plausible", "ruled_out"]), field("reason", "Reason for this assessment")], lambda v: dict(op="set_hypothesis_state", id=selected[0], **v))

    def refresh(self):
        if not self.case:
            self.write(self.overview, "Start with one question about an old event.\n\nCreate a case folder, then add only the evidence you choose. Keep a copy, link a file, or record notes without reading or copying the source.\n\nWrite claims as confirmed or guesses, keeping their sources and date ranges. Add plausible possibilities and the predictions each makes. A next clue is useful when its possible answers split those possibilities.\n\nTry the entirely fictional school-dance demo to see uncertainty, conflicting claims, exact duplicates and next-clue ranking.")
            return
        try:
            r = self.case.run(dict(op="report"))
        except (CaseError, OSError) as exc:
            self.report = None
            for tree in self.trees.values():
                tree.delete(*tree.get_children())
            self.write(self.overview, "This case could not be loaded. Original files have been preserved. Open a valid case, restore a backup, or recover the previous save into a new folder.")
            self.write(self.detail, str(exc))
            self.status.configure(text=str(exc))
            return
        self.report = r
        self.location.configure(text=f"{r['title']}  |  {self.case.folder}")
        conflict_text = "\n".join(f"• {' / '.join(c['facts'])}: {c['field']} — {c['reason']}" for c in r["contradictions"]) or "No conflicting claims detected."
        self.write(self.overview, f"{r['title']}\n\n{len(r['evidence'])} evidence items   •   {len(r['confirmed'])} confirmed claims   •   {len(r['guesses'])} guesses\n\nCLAIMS TO REVIEW\n{conflict_text}\n\nConflicts are prompts to review the original evidence, not proof that a source is wrong. Multiple events or contexts may explain different claims. Overlapping date ranges are compatible.\n\nHOW NEXT CLUES ARE RANKED\n{r['ranking_assumption']}\n\nAll clues and possibilities are entered by you. Nothing is searched, fetched, contacted, or uploaded. A linked file is hashed when added; a note never reads its source. Copies and case notes are ordinary local files, not encrypted. Back up the whole folder if you want a portable copy; links remain references to their original locations.")
        rows = {
            "Timeline": [(f["id"], f"{f['start']} … {f['end']}" if f["start"] else "Undated", f["status"], f"{f['field']}: {f['value']}", ", ".join(f["sources"])) for f in r["timeline"]],
            "Evidence": [(e["id"], e["title"], e["mode"], e["source"] or e["notes"]) for e in r["evidence"]],
            "Facts & guesses": [(f["id"], f["status"], f["field"], f["value"], ", ".join(f["sources"])) for f in r["timeline"]],
            "Possibilities": [(h["id"], h["label"], h["state"], "; ".join(f"{k}={v}" for k, v in h["attributes"].items()), ", ".join(h["sources"])) for h in r["hypotheses"]],
            "Next clues": [(c["id"], c["question"], "Needs predictions" if c["expected_eliminated"] is None else f"{c['expected_eliminated']:.2f} / {c['remaining']}", "—" if c["guaranteed_eliminated"] is None else str(c["guaranteed_eliminated"]), ", ".join(c["sources"])) for c in r["next_clues"]]}
        for name, values in rows.items():
            tree = self.trees[name]
            tree.delete(*tree.get_children())
            for row in values:
                tree.insert("", "end", iid=row[0], values=row)

    def details(self, name):
        if not self.report:
            return
        selection = self.trees[name].selection()
        if not selection:
            return
        key = {"Timeline": "timeline", "Facts & guesses": "timeline", "Evidence": "evidence", "Possibilities": "hypotheses", "Next clues": "next_clues"}[name]
        item = next(x for x in self.report[key] if x["id"] == selection[0])
        lines = []
        for k, v in item.items():
            if k == "source_details":
                continue
            if isinstance(v, dict):
                v = "; ".join(f"{a}: {', '.join(b) if isinstance(b, list) else b}" for a, b in v.items())
            elif isinstance(v, list):
                v = ", ".join(map(str, v))
            lines.append(f"{k.replace('_', ' ').capitalize()}: {v}")
        for source in self.report["evidence"]:
            if source["id"] in item.get("sources", []):
                lines.append(f"Source {source['id']}: {source['title']} — {source['notes']} ({source['source']})")
        self.write(self.detail, "\n".join(lines))


def launch(case=None, smoke=False):
    root = tk.Tk()
    root.withdraw()
    app = App(root, case)
    if smoke:
        # Exercise actual form submit callbacks without mapping any windows.
        if not app.case:
            raise CaseError("--smoke-test requires --case with a disposable fixture")
        assert app.report is not None
        form = app.add_evidence(hidden=True)
        form.variables["title"].set("Offscreen UI note")
        form.variables["notes"].set("Disposable smoke-test fixture")
        form.save()
        assert form.result["mode"] == "note"
        evidence_id = form.result["id"]
        form = app.add_fact(hidden=True)
        for key, value in dict(field="test", value="Offscreen claim", sources=evidence_id, start="2001-10-10", end="2001-10-14").items():
            form.variables[key].set(value)
        form.save()
        assert form.result["status"] == "guess"
        form = app.add_hypothesis(hidden=True)
        form.variables["label"].set("Offscreen possibility")
        form.variables["sources"].set(evidence_id)
        form.save()
        assert form.result["state"] == "plausible"
        form = app.add_clue(hidden=True)
        for key, value in dict(question="Offscreen clue", field="venue", explanation="A disposable form test", sources=evidence_id).items():
            form.variables[key].set(value)
        form.save()
        assert form.result["field"] == "venue"
        for name, tree in app.trees.items():
            children = tree.get_children()
            if children:
                tree.selection_set(children[0])
                app.details(name)
        root.update_idletasks()
        result = dict(ok=True, windows_mapped=bool(root.winfo_ismapped()), tabs=len(app.tabs.tabs()), evidence_rows=len(app.trees["Evidence"].get_children()), tested="All four add forms submitted, persistence, all tab rendering and detail selection")
        root.destroy()
        print(json.dumps(result, sort_keys=True))
        return 0
    root.deiconify()
    root.mainloop()
    return 0
