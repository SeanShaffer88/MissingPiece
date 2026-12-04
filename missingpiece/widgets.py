"""Small keyboard-operable editors for evidence references and predictions."""
import tkinter as tk
from tkinter import ttk


class WrapBar(ttk.Frame):
    """Wrap toolbar controls when text scaling or window size needs more room."""
    def __init__(self, parent):
        super().__init__(parent)
        self.last_width = None
        self.bind("<Configure>", self.reflow)

    def reflow(self, event):
        if event.width == self.last_width:
            return
        self.last_width = event.width
        children = self.winfo_children()
        for child in children:
            child.pack_forget()
            child.grid_forget()
        row, column, used = 0, 0, 0
        for child in children:
            width = child.winfo_reqwidth() + 8
            if used and used + width > event.width:
                row, column, used = row + 1, 0, 0
            child.grid(row=row, column=column, sticky="w", padx=(0, 8), pady=(0, 4))
            used += width
            column += 1


class EvidencePicker(ttk.Frame):
    def __init__(self, parent, evidence, initial=""):
        super().__init__(parent)
        self.ids = [e["id"] for e in evidence]
        box = ttk.Frame(self)
        box.pack(fill="x")
        self.list = tk.Listbox(box, selectmode="multiple", exportselection=False, height=min(5, max(2, len(evidence))), width=55)
        scroll = ttk.Scrollbar(box, command=self.list.yview)
        self.list.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        for e in evidence:
            self.list.insert("end", f"{e['title']} ({e['id']})")
        self.list.pack(side="left", fill="x", expand=True)
        ttk.Label(self, text="Select evidence titles; Space toggles the focused row." if evidence else "Add evidence before confirming claims or suggesting clues.").pack(anchor="w")
        self.list.bind("<space>", self.toggle)
        self.set(initial)

    def toggle(self, event):
        active = self.list.index("active")
        if active in self.list.curselection():
            self.list.selection_clear(active)
        else:
            self.list.selection_set(active)
        return "break"

    def get(self):
        return [self.ids[i] for i in self.list.curselection()]

    def set(self, ids):
        if isinstance(ids, str):
            ids = [x.strip() for x in ids.split(",") if x.strip()]
        self.list.selection_clear(0, "end")
        for index, id_ in enumerate(self.ids):
            if id_ in ids:
                self.list.selection_set(index)


class Predictions(ttk.Frame):
    def __init__(self, parent, initial, suggestions=()):
        super().__init__(parent)
        self.rows = []
        self.suggestions = suggestions
        self.gridbox = ttk.Frame(self)
        self.gridbox.pack(fill="x")
        ttk.Label(self.gridbox, text="Question field").grid(row=0, column=0, sticky="w")
        ttk.Label(self.gridbox, text="Predicted answer").grid(row=0, column=1, sticky="w")
        ttk.Button(self, text="Add prediction row", command=self.add).pack(anchor="w", pady=4)
        self.set(initial)

    def add(self, key="", value=""):
        row = len(self.rows) + 1
        a, b = tk.StringVar(self, key), tk.StringVar(self, value)
        ttk.Combobox(self.gridbox, textvariable=a, values=self.suggestions, width=20).grid(row=row, column=0, sticky="ew", padx=(0, 8), pady=3)
        ttk.Entry(self.gridbox, textvariable=b, width=34).grid(row=row, column=1, sticky="ew", pady=3)
        self.rows.append((a, b))

    def get(self):
        from .core import CaseError
        result = {}
        for a, b in self.rows:
            key, value = a.get().strip(), b.get().strip()
            if not key and not value:
                continue
            if not key or not value or key in result:
                raise CaseError("Each prediction needs a unique field and an answer")
            result[key] = value
        return result

    def set(self, attributes):
        if isinstance(attributes, str):
            attributes = dict(x.split("=", 1) for x in attributes.split(";") if "=" in x)
        for child in self.gridbox.winfo_children():
            if int(child.grid_info()["row"]) > 0:
                child.destroy()
        self.rows.clear()
        for key, value in attributes.items():
            self.add(key, value)
        if not self.rows:
            self.add()
