"""Teacher dashboard. Run with python server.py."""
import socket
import sqlite3
import time
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from pathlib import Path
from quiz_core import QuizServer, create_template, load_bank, export_results
from results_store import ResultsStore
import ui_theme as ui


def clock(seconds):
    seconds = max(0, int(seconds + 0.999))
    return f"{seconds // 60:02d}:{seconds % 60:02d}"


class TeacherApp:
    def __init__(self, root):
        self.root = root
        root.title("CSC-334 Offline Quiz Server")
        root.geometry(f"{min(1280, root.winfo_screenwidth()-30)}x{min(800, root.winfo_screenheight()-75)}")
        ui.configure(root)
        self.server = None
        self.store = None
        self.archive = []
        try:
            self.store = ResultsStore()
            self.archive = self.store.history()
        except (OSError, sqlite3.Error, ValueError) as exc:
            if self.store:
                self.store.close()
                self.store = None
            messagebox.showwarning("Results storage", f"Local storage is unavailable. Export before closing.\n{exc}", parent=root)
        self.bank = []
        self.bank_text = tk.StringVar(value="No question bank loaded")
        self.bank_count = tk.StringVar(value="—")
        self.bank_status = tk.StringVar(value="Not loaded")
        self.host = tk.StringVar(value="0.0.0.0")
        self.port = tk.StringVar(value="5050")
        self.minutes = tk.StringVar(value="15")
        self.search = tk.StringVar()
        self.filter = "All"
        self.deadline_text = tk.StringVar(value="—")
        self.connection_text = tk.StringVar(value="Server offline")
        self.record_map = {}
        self.selected_id = None
        _, actions = ui.header(root, "CSC-334 Offline Quiz Server", "Teacher dashboard  /  Offline LAN")
        deadline = ui.frame(actions, ui.SURFACE, highlightbackground=ui.BORDER, highlightthickness=1, padx=10, pady=4)
        deadline.pack(side="left", padx=(0, 8))
        ui.label(deadline, "Next deadline", 9, ui.MUTED, bold=True).pack(anchor="w")
        ui.label(deadline, "", 16, ui.GREEN, mono=True, bold=True, textvariable=self.deadline_text).pack(anchor="w")
        self.extend_btn = ui.button(actions, "+1 min active", self.extend, "secondary", state="disabled")
        self.extend_btn.pack(side="left", padx=(0, 8))
        self.stop_btn = ui.button(actions, "Stop server", self.stop, "danger", state="disabled")
        self.stop_btn.pack(side="left")

        workspace = ui.frame(root)
        workspace.pack(fill="both", expand=True, padx=20, pady=20)
        workspace.columnconfigure(1, weight=1)
        workspace.rowconfigure(0, weight=1)
        rail_shell = ui.frame(workspace)
        rail_shell.grid(row=0, column=0, sticky="ns", padx=(0, 16))
        rail_canvas = tk.Canvas(rail_shell, width=254, bg=ui.BG, highlightthickness=0)
        rail_canvas.pack(side="left", fill="both", expand=True)
        rail_scroll = ttk.Scrollbar(rail_shell, orient="vertical", style="Quiz.Vertical.TScrollbar",
                                    command=rail_canvas.yview)
        rail_scroll.pack(side="right", fill="y")
        rail_canvas.configure(yscrollcommand=rail_scroll.set)
        rail = ui.frame(rail_canvas)
        rail_window = rail_canvas.create_window((0, 0), window=rail, anchor="nw")
        rail.bind("<Configure>", lambda e: rail_canvas.configure(scrollregion=rail_canvas.bbox("all")))
        rail_canvas.bind("<Configure>", lambda e: rail_canvas.itemconfigure(rail_window, width=e.width))
        self.build_rail(rail)
        main = ui.frame(workspace)
        main.grid(row=0, column=1, sticky="nsew")
        self.build_main(main)
        ui.label(root, "", 9, ui.MUTED, mono=True, textvariable=self.connection_text).pack(anchor="w", padx=20, pady=(0, 8))
        self.search.trace_add("write", lambda *_: self.render_rows())
        root.protocol("WM_DELETE_WINDOW", self.close)
        self.refresh()

    def build_rail(self, rail):
        bank = ui.panel(rail, padx=12, pady=12)
        bank.pack(fill="x", pady=(0, 12))
        ui.label(bank, "Question Bank", 13, bold=True, title=True).pack(anchor="w")
        ui.label(bank, "", 10, ui.MUTED, mono=True, textvariable=self.bank_text,
                 wraplength=220, justify="left").pack(anchor="w", pady=(5, 9))
        details = ui.frame(bank, ui.SURFACE, padx=8, pady=7)
        details.pack(fill="x")
        for caption, var in (("Questions", self.bank_count), ("Validation", self.bank_status)):
            row = ui.frame(details, ui.SURFACE)
            row.pack(fill="x", pady=2)
            ui.label(row, caption, 9, ui.MUTED).pack(side="left")
            ui.label(row, "", 9, ui.GREEN, mono=True, bold=True, textvariable=var).pack(side="right")
        ui.rule(bank).pack(fill="x", pady=10)
        self.load_btn = ui.button(bank, "Load .xlsx", self.choose_bank, "secondary")
        self.load_btn.pack(fill="x")
        ui.button(bank, "Save blank template", self.template, "quiet").pack(fill="x", pady=(5, 0))

        setup = ui.panel(rail, padx=12, pady=12)
        setup.pack(fill="x", pady=(0, 12))
        ui.label(setup, "Server Controls", 13, bold=True, title=True).pack(anchor="w", pady=(0, 8))
        for title, var, width, mono in (("Bind address", self.host, 23, True), ("TCP port", self.port, 23, True),
                                         ("Duration in minutes", self.minutes, 23, True)):
            ui.field(setup, title, var, width, mono).pack(fill="x", pady=(0, 7))
        self.start_btn = ui.button(setup, "Start server", self.start, state="disabled")
        self.start_btn.pack(fill="x", pady=(3, 0))

        exports = ui.panel(rail, padx=12, pady=12)
        exports.pack(fill="x")
        ui.label(exports, "Results Export", 13, bold=True, title=True).pack(anchor="w")
        ui.label(exports, "Export current candidate records.", 9, ui.MUTED,
                 wraplength=210, justify="left").pack(anchor="w", pady=(4, 8))
        self.xlsx_btn = ui.button(exports, "Export Results (.xlsx)", lambda: self.export(".xlsx"), state="disabled")
        self.csv_btn = ui.button(exports, "Export Summary (.csv)", lambda: self.export(".csv"), "secondary", state="disabled")
        self.xlsx_btn.pack(fill="x")
        self.csv_btn.pack(fill="x", pady=(5, 0))

    def build_main(self, main):
        metrics = ui.frame(main)
        metrics.pack(fill="x", pady=(0, 14))
        self.metrics = []
        for title in ("Connected", "In progress", "Submitted", "Timed out"):
            card = ui.panel(metrics, padx=10, pady=10)
            card.pack(side="left", fill="x", expand=True, padx=(0, 8))
            ui.label(card, title, 9, ui.MUTED, bold=True).pack(anchor="w")
            value = ui.label(card, "0", 20, ui.GREEN, mono=True, bold=True)
            value.pack(anchor="w", pady=(4, 0))
            self.metrics.append(value)
        area = ui.frame(main)
        area.pack(fill="both", expand=True)
        area.columnconfigure(0, weight=1)
        area.rowconfigure(0, weight=1)
        matrix = ui.panel(area, padx=10, pady=10)
        matrix.grid(row=0, column=0, sticky="nsew", padx=(0, 12))
        ui.label(matrix, "Live Student Connection Matrix", 14, bold=True, title=True).pack(anchor="w", pady=(0, 8))
        tools = ui.frame(matrix, ui.PANEL)
        tools.pack(fill="x", pady=(0, 8))
        filters = ui.frame(tools, ui.PANEL)
        filters.pack(side="left")
        self.filter_buttons = {}
        for name in ("All", "Active", "Submitted", "Timed out"):
            b = ui.button(filters, name, lambda n=name: self.set_filter(n), "quiet")
            b.configure(padx=6, pady=4)
            b.pack(side="left", padx=(0, 3))
            self.filter_buttons[name] = b
        search = ui.frame(matrix, ui.PANEL)
        search.pack(fill="x", pady=(0, 8))
        ui.label(search, "Search roll no or name", 9, ui.MUTED).pack(side="left", padx=(0, 8))
        ui.entry(search, self.search, 15).pack(side="left", fill="x", expand=True, ipady=3)
        table = ui.frame(matrix, ui.PANEL)
        table.pack(fill="both", expand=True)
        table.rowconfigure(0, weight=1)
        table.columnconfigure(0, weight=1)
        cols = ("roll", "name", "ip", "answered", "status", "score")
        self.tree = ttk.Treeview(table, columns=cols, show="headings", style="Quiz.Treeview", selectmode="browse")
        for col, title, width in zip(cols, ("Roll No", "Student Name", "LAN IP", "Answered", "Status", "Score"),
                                     (100, 130, 115, 76, 95, 65)):
            self.tree.heading(col, text=title)
            self.tree.column(col, width=width, minwidth=55, stretch=False, anchor="w")
        self.tree.grid(row=0, column=0, sticky="nsew")
        y = ttk.Scrollbar(table, orient="vertical", style="Quiz.Vertical.TScrollbar", command=self.tree.yview)
        x = ttk.Scrollbar(table, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=y.set, xscrollcommand=x.set)
        y.grid(row=0, column=1, sticky="ns")
        x.grid(row=1, column=0, sticky="ew")
        self.empty = ui.label(table, "No student connections yet", 11, ui.MUTED, bg=ui.PANEL, padx=12, pady=8)
        self.empty.place(relx=0.5, rely=0.35, anchor="center")
        self.tree.tag_configure("active", foreground=ui.GREEN, background="#E5F6E9")
        self.tree.tag_configure("complete", foreground=ui.TEXT, background=ui.SURFACE)
        self.tree.tag_configure("expired", foreground=ui.ORANGE, background=ui.ORANGE_LIGHT)
        self.tree.bind("<<TreeviewSelect>>", self.select_record)
        inspector = ui.panel(area, padx=12, pady=12)
        inspector.grid(row=0, column=1, sticky="ns")
        ui.label(inspector, "Session Inspector", 13, bold=True, title=True).pack(anchor="w")
        ui.rule(inspector).pack(fill="x", pady=9)
        self.inspect_name = tk.StringVar(value="No session selected")
        ui.label(inspector, "", 13, ui.GREEN, bold=True, title=True, textvariable=self.inspect_name,
                 wraplength=205, justify="left").pack(anchor="w")
        self.inspect_vars = {}
        for title in ("Roll No", "LAN IP", "Status", "Answered", "Score", "Time remaining"):
            ui.label(inspector, title, 9, ui.MUTED, bold=True).pack(anchor="w", pady=(9, 1))
            var = tk.StringVar(value="—")
            self.inspect_vars[title] = var
            ui.label(inspector, "", 10, ui.TEXT, mono=True, textvariable=var,
                     wraplength=205, justify="left").pack(anchor="w")
        self.set_filter("All")

    def choose_bank(self):
        path = filedialog.askopenfilename(parent=self.root, filetypes=[("Excel workbook", "*.xlsx")])
        if not path:
            return
        try:
            bank = load_bank(path)
        except Exception as exc:
            if not self.bank:
                self.bank_status.set("Invalid file")
            messagebox.showerror("Question Bank", str(exc), parent=self.root)
            return
        self.bank, self.bank_path = bank, Path(path)
        self.bank_text.set(self.bank_path.name)
        self.bank_count.set(str(len(bank)))
        self.bank_status.set("Validated")
        self.start_btn.configure(state="normal")

    def template(self):
        path = filedialog.asksaveasfilename(parent=self.root, defaultextension=".xlsx",
                                            initialfile="question_bank_template.xlsx",
                                            filetypes=[("Excel workbook", "*.xlsx")])
        if path:
            try:
                create_template(path)
            except OSError as exc:
                messagebox.showerror("Template", str(exc), parent=self.root)

    def start(self):
        if not self.bank or (self.server and self.server.running.is_set()):
            return
        try:
            port, minutes = int(self.port.get()), int(self.minutes.get())
            if not 1 <= port <= 65535 or not 1 <= minutes <= 180:
                raise ValueError("Port must be 1–65535 and duration 1–180 minutes.")
            server = QuizServer(self.bank, minutes * 60)
            server.start(self.host.get().strip(), port)
        except (ValueError, OSError) as exc:
            messagebox.showerror("Start server", str(exc), parent=self.root)
            return
        if self.server:
            self.archive.extend(self.server.snapshot())
        self.server = server
        self.load_btn.configure(state="disabled")
        self.start_btn.configure(state="disabled")
        self.stop_btn.configure(state="normal")
        self.extend_btn.configure(state="normal")
        self.connection_text.set(f"Listening on {self.host.get()}:{port}")
        self.refresh_now()

    def stop(self):
        if self.server:
            self.server.stop()
        self.load_btn.configure(state="normal")
        self.start_btn.configure(state="normal" if self.bank else "disabled")
        self.stop_btn.configure(state="disabled")
        self.extend_btn.configure(state="disabled")
        self.connection_text.set("Server offline")
        self.refresh_now()

    def extend(self):
        if self.server and self.server.running.is_set():
            count = self.server.extend_time(60)
            self.connection_text.set(f"Added one minute to {count} active sessions")
            self.refresh_now()

    def records(self):
        return self.archive + (self.server.snapshot() if self.server else [])

    def set_filter(self, name):
        self.filter = name
        for key, b in self.filter_buttons.items():
            b.configure(bg=ui.GREEN if key == name else ui.SURFACE,
                        fg="white" if key == name else ui.TEXT)
        self.render_rows()

    def render_rows(self):
        if not hasattr(self, "tree"):
            return
        records = self.records()
        query = self.search.get().strip().casefold()
        statuses = {"Active": "In progress", "Submitted": "Submitted", "Timed out": "Timed out"}
        visible = {}
        for i, r in enumerate(records):
            if self.filter != "All" and r["status"] != statuses[self.filter]:
                continue
            if query and query not in (r["name"] + " " + r["roll"]).casefold():
                continue
            visible[str(i)] = r
        self.record_map = visible
        for iid in self.tree.get_children():
            if iid not in visible:
                self.tree.delete(iid)
        for iid, r in visible.items():
            values = (r["roll"], r["name"], r["ip"], f'{r["answered"]}/{r["total"]}', r["status"],
                      f'{r["correct"]}/{r["total"]}' if r["correct"] is not None else "—")
            tag = "active" if r["status"] == "In progress" else "expired" if r["status"] == "Timed out" else "complete"
            if self.tree.exists(iid):
                self.tree.item(iid, values=values, tags=(tag,))
            else:
                self.tree.insert("", "end", iid=iid, values=values, tags=(tag,))
        if visible:
            self.empty.place_forget()
        else:
            self.empty.configure(text="No matching sessions" if records else "No student connections yet")
            self.empty.place(relx=0.5, rely=0.35, anchor="center")
        self.update_inspector()

    def select_record(self, event=None):
        selection = self.tree.selection()
        self.selected_id = selection[0] if selection else None
        self.update_inspector()

    def update_inspector(self):
        r = self.record_map.get(self.selected_id)
        self.inspect_name.set(r["name"] if r else "No session selected")
        values = ["—"] * 6
        if r:
            remaining = clock(r["_deadline"] - time.monotonic()) if r["status"] == "In progress" else "—"
            values = [r["roll"], r["ip"], r["status"], f'{r["answered"]}/{r["total"]}',
                      f'{r["correct"]}/{r["total"]}' if r["correct"] is not None else "—", remaining]
        for var, value in zip(self.inspect_vars.values(), values):
            var.set(value)

    def refresh_now(self):
        records = self.records()
        if self.store and self.server:
            try:
                self.store.save(self.server.snapshot())
            except sqlite3.Error as exc:
                self.store.close()
                self.store = None
                messagebox.showwarning("Results storage", f"Export results before closing.\n{exc}", parent=self.root)
        active = [r for r in records if r["status"] == "In progress"]
        counts = (len(active), len(active), sum(r["status"] == "Submitted" for r in records),
                  sum(r["status"] == "Timed out" for r in records))
        for label, count in zip(self.metrics, counts):
            label.configure(text=str(count))
        self.deadline_text.set(clock(min(r["_deadline"] for r in active) - time.monotonic()) if active else "—")
        for button in (self.xlsx_btn, self.csv_btn):
            button.configure(state="normal" if records else "disabled")
        self.render_rows()

    def refresh(self):
        self.refresh_now()
        self.root.after(500, self.refresh)

    def export(self, extension):
        records = self.records()
        if not records:
            return
        path = filedialog.asksaveasfilename(parent=self.root, defaultextension=extension,
                                            initialfile="quiz_results" + extension,
                                            filetypes=[("Excel workbook", "*.xlsx")] if extension == ".xlsx"
                                            else [("CSV file", "*.csv")])
        if path:
            try:
                export_results(path, records)
                self.connection_text.set(f"Exported {Path(path).name}")
            except (OSError, ValueError) as exc:
                messagebox.showerror("Export results", str(exc), parent=self.root)

    def close(self):
        if self.server:
            self.server.stop()
            if self.store:
                try:
                    self.store.save(self.server.snapshot())
                except sqlite3.Error as exc:
                    messagebox.showwarning("Results storage", f"Export results before closing.\n{exc}", parent=self.root)
        if self.store:
            self.store.close()
        self.root.destroy()


if __name__ == "__main__":
    root = tk.Tk()
    TeacherApp(root)
    root.mainloop()
