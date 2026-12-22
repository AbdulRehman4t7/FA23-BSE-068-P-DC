"""Teacher dashboard. Run with python server.py."""
import socket
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from pathlib import Path
from quiz_core import QuizServer, load_bank, export_results
import ui_theme as ui


class TeacherApp:
    def __init__(self, root):
        self.root = root
        root.title("Lumen Quiz Studio | Teacher")
        root.geometry("1200x780")
        ui.configure(root)
        self.server = None
        self.archive = []
        self.bank = []
        self.bank_path = None
        self.port = tk.StringVar(value="5050")
        self.minutes = tk.StringVar(value="15")
        self.host = tk.StringVar(value="0.0.0.0")
        self.status = tk.StringVar(value="Offline")
        self.bank_text = tk.StringVar(value="No bank loaded")
        ui.banner(root, "Teacher dashboard  •  Examination management")
        config = ui.card(root, padx=20, pady=16)
        config.pack(fill="x", padx=26, pady=(0, 14))
        ui.label(config, "Exam setup", 16, ui.TEXT, weight="bold").grid(row=0, column=0, columnspan=4, sticky="w", pady=(0, 12))
        self.live_badge = ui.badge(config, "OFFLINE", "#65728B")
        self.live_badge.grid(row=0, column=4, sticky="e", pady=(0, 12))
        config.columnconfigure(4, weight=1)
        for col, (caption, variable, width) in enumerate([
            ("Bind address", self.host, 16), ("Port", self.port, 8), ("Minutes", self.minutes, 8)
        ]):
            box = tk.Frame(config, bg=ui.PANEL)
            box.grid(row=1, column=col, sticky="w", padx=(0, 18))
            ui.label(box, caption, 10, ui.MUTED, weight="bold").pack(anchor="w")
            ui.entry(box, variable, width).pack(ipady=5, pady=(3, 0))
        actions = tk.Frame(config, bg=ui.PANEL)
        actions.grid(row=1, column=3, columnspan=2, sticky="e")
        self.load_button = ui.button(actions, "Load Excel bank", self.choose_bank)
        self.load_button.pack(side="left", padx=(0, 8))
        self.toggle = ui.button(actions, "Start server", self.toggle_server, "#167F75")
        self.toggle.pack(side="left")
        ui.label(config, "", 10, ui.CYAN, textvariable=self.bank_text).grid(row=2, column=0, columnspan=5, sticky="w", pady=(12, 0))
        stats = tk.Frame(root, bg=ui.BG)
        stats.pack(fill="x", padx=26, pady=(0, 14))
        self.stat_values = []
        for title, color, tint in [("Server", ui.CYAN, "#D9F6F1"), ("Candidates", ui.VIOLET, "#E8E4FF"),
                                    ("In progress", ui.BLUE, "#DCEEFF"), ("Finished", ui.PINK, "#FFE3EF")]:
            card = ui.card(stats, padx=16, pady=13)
            card.pack(side="left", fill="x", expand=True, padx=(0, 9))
            ui.label(card, title, 10, ui.MUTED, weight="bold").pack(anchor="w")
            metric = tk.Frame(card, bg=ui.PANEL)
            metric.pack(fill="x", pady=(5, 0))
            ui.label(metric, "●", 15, color, bg=tint, padx=8, pady=3).pack(side="right")
            value = ui.label(metric, "0", 21, color, weight="bold")
            value.pack(side="left")
            self.stat_values.append(value)
        body = ui.card(root, padx=18, pady=16)
        body.pack(fill="both", expand=True, padx=26, pady=(0, 12))
        top = tk.Frame(body, bg=ui.PANEL)
        top.pack(fill="x", pady=(0, 9))
        ui.label(top, "Candidate activity", 16, ui.TEXT, weight="bold").pack(side="left")
        ui.badge(top, "LIVE MATRIX", ui.BLUE).pack(side="left", padx=12)
        ui.button(top, "Export results", self.export, "#493C83").pack(side="right")
        columns = ("name", "roll", "ip", "status", "answered", "score")
        self.tree = ttk.Treeview(body, columns=columns, show="headings", style="Quiz.Treeview")
        for col, title, width in zip(columns, ["Name", "Roll number", "IP address", "Status", "Answered", "Score"], [190, 120, 130, 120, 90, 80]):
            self.tree.heading(col, text=title)
            self.tree.column(col, width=width, minwidth=65, anchor="w")
        scroll = ttk.Scrollbar(body, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        self.tree.pack(fill="both", expand=True)
        self.tree.tag_configure("active", foreground="#086B65", background="#E3F8F3")
        self.tree.tag_configure("finished", foreground=ui.TEXT, background="#F4F6FF")
        self.tree.tag_configure("other", foreground="#983660", background="#FFF0F5")
        self.footer = ui.label(root, "Load a question bank to begin.", 10, ui.MUTED)
        self.footer.pack(anchor="w", padx=30, pady=(0, 12))
        root.protocol("WM_DELETE_WINDOW", self.close)
        sample = Path(__file__).with_name("question_bank.xlsx")
        if sample.exists():
            self.read_bank(sample)
        self.refresh()

    def read_bank(self, path):
        try:
            bank = load_bank(path)
        except Exception as exc:
            messagebox.showerror("Invalid question bank", str(exc), parent=self.root)
            return
        self.bank, self.bank_path = bank, Path(path)
        self.bank_text.set(f"{self.bank_path.name}  |  {len(bank)} questions validated")

    def choose_bank(self):
        path = filedialog.askopenfilename(parent=self.root, filetypes=[("Excel workbook", "*.xlsx")])
        if path:
            self.read_bank(path)

    def toggle_server(self):
        if self.server and self.server.running.is_set():
            self.server.stop()
            self.toggle.configure(text="Start server", bg="#167F75")
            self.load_button.configure(state="normal")
            self.status.set("Offline")
            self.live_badge.configure(text="OFFLINE", bg="#65728B")
            self.footer.configure(text="Server stopped. Results remain available for export.")
            return
        if not self.bank:
            messagebox.showerror("Question bank", "Load a valid Excel bank first.", parent=self.root)
            return
        try:
            port, minutes = int(self.port.get()), int(self.minutes.get())
            if not 1 <= port <= 65535 or not 1 <= minutes <= 180:
                raise ValueError("Use a port from 1 to 65535 and a duration from 1 to 180 minutes.")
            server = QuizServer(self.bank, minutes * 60)
            server.start(self.host.get().strip(), port)
        except (ValueError, OSError) as exc:
            messagebox.showerror("Cannot start server", str(exc), parent=self.root)
            return
        if self.server:
            self.archive.extend(self.server.snapshot())
        self.server = server
        self.toggle.configure(text="Stop server", bg="#A44165")
        self.load_button.configure(state="disabled")
        self.status.set("Online")
        self.live_badge.configure(text="● ONLINE", bg="#087F83")
        try:
            addresses = sorted(set(x[4][0] for x in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET)))
        except OSError:
            addresses = []
        self.footer.configure(text=f"Listening on port {port}  |  Local addresses: {', '.join(addresses) or '127.0.0.1'}")

    def refresh(self):
        records = self.archive + (self.server.snapshot() if self.server else [])
        values = [self.status.get(), len(records), sum(r["status"] == "In progress" for r in records),
                  sum(r["correct"] is not None for r in records)]
        for widget, value in zip(self.stat_values, values):
            widget.configure(text=str(value))
        existing = set(self.tree.get_children())
        for i, r in enumerate(records):
            iid = str(i)
            row = (r["name"], r["roll"], r["ip"], r["status"], f'{r["answered"]}/{r["total"]}',
                   f'{r["correct"]}/{r["total"]}' if r["correct"] is not None else "—")
            tag = "active" if r["status"] == "In progress" else "finished" if r["correct"] is not None else "other"
            if iid in existing:
                self.tree.item(iid, values=row, tags=(tag,))
                existing.remove(iid)
            else:
                self.tree.insert("", "end", iid=iid, values=row, tags=(tag,))
        for iid in existing:
            self.tree.delete(iid)
        self.root.after(500, self.refresh)

    def export(self):
        records = self.archive + (self.server.snapshot() if self.server else [])
        if not records:
            messagebox.showinfo("Results", "No candidate records yet.", parent=self.root)
            return
        path = filedialog.asksaveasfilename(parent=self.root, defaultextension=".xlsx", initialfile="quiz_results.xlsx",
                                            filetypes=[("Excel workbook", "*.xlsx"), ("CSV file", "*.csv")])
        if path:
            try:
                export_results(path, records)
                self.footer.configure(text=f"Results exported to {Path(path).name}")
            except (OSError, ValueError) as exc:
                messagebox.showerror("Export failed", str(exc), parent=self.root)

    def close(self):
        if self.server:
            self.server.stop()
        self.root.destroy()


if __name__ == "__main__":
    root = tk.Tk()
    TeacherApp(root)
    root.mainloop()
