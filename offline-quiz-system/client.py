"""Candidate desktop application. Run with python client.py."""
import queue
import socket
import threading
import time
import tkinter as tk
from tkinter import messagebox, ttk
from protocol import send_message, receive_message
import ui_theme as ui


class NetworkWorker(threading.Thread):
    def __init__(self, host, port, name, roll, events):
        super().__init__(daemon=True)
        self.host, self.port, self.name, self.roll = host, port, name, roll
        self.events = events
        self.commands = queue.Queue()
        self.sock = None

    def close(self):
        self.commands.put(None)
        if self.sock:
            try:
                self.sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass

    def run(self):
        try:
            with socket.create_connection((self.host, self.port), timeout=8) as sock:
                self.sock = sock
                sock.settimeout(None)
                send_message(sock, {"type": "REGISTER", "name": self.name, "roll": self.roll})
                reply = receive_message(sock)
                if reply["type"] != "QUIZ":
                    raise ValueError(reply.get("reason", "Unexpected server response"))
                self.events.put(("quiz", reply))
                while True:
                    cmd = self.commands.get()
                    if cmd is None:
                        return
                    send_message(sock, cmd)
                    reply = receive_message(sock)
                    if reply["type"] != "ACK":
                        raise ValueError(reply.get("reason", "Unexpected server response"))
                    if reply.get("done"):
                        self.events.put(("result", reply))
                        return
        except (OSError, EOFError, ValueError) as exc:
            self.events.put(("error", str(exc)))
        finally:
            self.sock = None


class StudentApp:
    def __init__(self, root):
        self.root = root
        root.title("Lumen Quiz Studio | Candidate")
        root.geometry("1050x720")
        ui.configure(root)
        self.events = queue.Queue()
        self.worker = None
        self.deadline = None
        self.submitting = False
        self.reset_job = None
        self.questions = []
        self.answers = {}
        self.index = 0
        self.host = tk.StringVar(value="127.0.0.1")
        self.port = tk.StringVar(value="5050")
        self.name = tk.StringVar()
        self.roll = tk.StringVar()
        ui.banner(root, "Candidate workspace  •  Examination portal")
        self.body = tk.Frame(root, bg=ui.BG)
        self.body.pack(fill="both", expand=True, padx=26, pady=(0, 20))
        self.registration()
        root.protocol("WM_DELETE_WINDOW", self.close)
        root.after(100, self.poll)

    def clear(self):
        for child in self.body.winfo_children():
            child.destroy()

    def registration(self):
        self.clear()
        self.deadline = None
        self.submitting = False
        panel = ui.card(self.body, padx=22, pady=22)
        panel.pack(fill="both", expand=True)
        feature = ui.card(panel, bg=ui.CARD, padx=16, pady=18)
        feature.pack(side="left", fill="y", padx=(0, 24))
        ui.badge(feature, "CANDIDATE PORTAL", ui.VIOLET).pack(anchor="w")
        ui.workspace_art(feature).pack(pady=(14, 8))
        ui.label(feature, "Ready for your quiz?", 17, ui.TEXT, weight="bold").pack(anchor="w")
        ui.label(feature, "Connect to the teacher's server, answer your questions and submit when ready.",
                 11, ui.MUTED, wraplength=245, justify="left").pack(anchor="w", pady=(7, 16))
        ui.badge(feature, "LAN SESSION", ui.CYAN).pack(anchor="w")
        form_area = tk.Frame(panel, bg=ui.PANEL)
        form_area.pack(side="left", fill="both", expand=True)
        ui.label(form_area, "Join an examination", 23, ui.TEXT, weight="bold").pack(anchor="w")
        ui.label(form_area, "Enter your details and the teacher's LAN address.", 11, ui.MUTED,
                 wraplength=440, justify="left").pack(anchor="w", pady=(5, 20))
        form = tk.Frame(form_area, bg=ui.PANEL)
        form.pack(fill="x")
        for row, (caption, var) in enumerate([("Full name", self.name), ("Roll number", self.roll),
                                               ("Server address", self.host), ("Port", self.port)]):
            field = tk.Frame(form, bg=ui.PANEL)
            field.grid(row=row//2, column=row%2, sticky="ew", padx=(0, 12), pady=(0, 14))
            ui.label(field, caption, 10, ui.MUTED, weight="bold").pack(anchor="w", pady=(0, 5))
            ui.entry(field, var, 19).pack(fill="x", ipady=8)
        form.columnconfigure(0, weight=3)
        form.columnconfigure(1, weight=2)
        self.join_button = ui.button(form_area, "Join examination  →", self.join, "#167F75")
        self.join_button.pack(anchor="w", pady=(8, 12))
        self.notice = ui.label(form_area, "Use the address shown on the teacher dashboard.", 10, ui.MUTED,
                               wraplength=400, justify="left")
        self.notice.pack(anchor="w")

    def join(self):
        if not self.name.get().strip() or not self.roll.get().strip() or not self.host.get().strip():
            self.notice.configure(text="Complete all fields before joining.", fg=ui.PINK)
            return
        try:
            port = int(self.port.get())
            if not 1 <= port <= 65535:
                raise ValueError()
        except ValueError:
            self.notice.configure(text="Enter a valid port number.", fg=ui.PINK)
            return
        self.join_button.configure(state="disabled")
        self.notice.configure(text="Connecting to the teacher server...", fg=ui.CYAN)
        self.worker = NetworkWorker(self.host.get().strip(), port, self.name.get().strip(), self.roll.get().strip(), self.events)
        self.worker.start()

    def start_quiz(self, reply):
        self.questions = reply["questions"]
        self.answers = {}
        self.index = 0
        self.deadline = time.monotonic() + reply["duration"]
        self.submitting = False
        self.clear()
        header = ui.card(self.body, padx=18, pady=12)
        header.pack(fill="x", pady=(0, 10))
        self.progress_text = ui.label(header, "", 12, ui.CYAN, weight="bold")
        self.progress_text.pack(side="left")
        self.timer = ui.badge(header, "00:00", ui.PINK)
        self.timer.pack(side="right")
        self.progress = ttk.Progressbar(self.body, style="Quiz.Horizontal.TProgressbar", maximum=len(self.questions))
        self.progress.pack(fill="x", pady=(0, 10))
        self.card = ui.card(self.body, padx=22, pady=16)
        self.card.pack(fill="both", expand=True)
        self.nav = tk.Frame(self.card, bg=ui.PANEL)
        self.nav.pack(side="bottom", fill="x", pady=(14, 0))
        scroll_area = tk.Frame(self.card, bg=ui.PANEL)
        scroll_area.pack(fill="both", expand=True)
        self.canvas = tk.Canvas(scroll_area, bg=ui.PANEL, highlightthickness=0)
        scrollbar = ttk.Scrollbar(scroll_area, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)
        self.question_area = tk.Frame(self.canvas, bg=ui.PANEL)
        window = self.canvas.create_window((0, 0), window=self.question_area, anchor="nw")
        self.question_area.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfigure(window, width=e.width))
        self.draw_question()

    def draw_question(self):
        for child in self.question_area.winfo_children():
            child.destroy()
        for child in self.nav.winfo_children():
            child.destroy()
        self.canvas.yview_moveto(0)
        q = self.questions[self.index]
        self.progress_text.configure(text=f"Question {self.index + 1} of {len(self.questions)}")
        self.progress["value"] = len(self.answers)
        ui.label(self.question_area, q["question"], 17, ui.TEXT, weight="bold", wraplength=700,
                 justify="left").pack(anchor="w", pady=(0, 15))
        self.choice = tk.IntVar(value=self.answers.get(q["id"], -1))
        for i, option in enumerate(q["options"]):
            item = ui.choice(self.question_area, chr(65+i), option, self.choice, i, self.select)
            item.pack(fill="x", pady=4)
        nav = self.nav
        if self.index:
            ui.button(nav, "Previous", lambda: self.move(-1), "#493C83").pack(side="left")
        ui.button(nav, "Submit quiz", self.confirm_submit, "#167F75").pack(side="right")
        if self.index < len(self.questions) - 1:
            ui.button(nav, "Next", lambda: self.move(1)).pack(side="right", padx=8)

    def select(self):
        if self.submitting:
            return
        qid = self.questions[self.index]["id"]
        self.answers[qid] = self.choice.get()
        self.progress["value"] = len(self.answers)
        self.worker.commands.put({"type": "ANSWER", "id": qid, "choice": self.choice.get()})

    def move(self, delta):
        if not self.submitting:
            self.index = max(0, min(len(self.questions) - 1, self.index + delta))
            self.draw_question()

    def confirm_submit(self):
        if not self.submitting and messagebox.askyesno("Submit quiz",
                f"You answered {len(self.answers)} of {len(self.questions)} questions. Submit now?", parent=self.root):
            self.submit()

    def submit(self):
        if self.submitting or not self.worker:
            return
        self.submitting = True
        self.deadline = None
        self.worker.commands.put({"type": "SUBMIT"})
        self.clear()
        ui.label(self.body, "Submitting your answers...", 19, ui.CYAN, weight="bold").pack(pady=40)

    def result(self, reply):
        self.deadline = None
        self.submitting = True
        self.worker = None
        self.clear()
        panel = ui.card(self.body, padx=28, pady=28)
        panel.pack(fill="both", expand=True)
        ui.badge(panel, "COMPLETED", ui.CYAN).pack(anchor="w", pady=(0, 12))
        ui.label(panel, "Examination complete", 22, ui.TEXT, weight="bold").pack(anchor="w")
        ui.label(panel, f'{reply.get("correct", 0)} / {reply.get("total", 0)} correct', 27, ui.CYAN,
                 weight="bold").pack(anchor="w", pady=18)
        ui.label(panel, reply.get("status", "Submitted"), 11, ui.MUTED).pack(anchor="w")
        ui.button(panel, "Next candidate", self.next_candidate, "#167F75").pack(anchor="w", pady=18)
        self.reset_job = self.root.after(15000, self.auto_reset)

    def auto_reset(self):
        self.reset_job = None
        if self.worker is None and self.deadline is None and getattr(self, "submitting", False):
            self.next_candidate()

    def next_candidate(self):
        if self.reset_job is not None:
            self.root.after_cancel(self.reset_job)
            self.reset_job = None
        self.name.set("")
        self.roll.set("")
        self.questions = []
        self.answers = {}
        self.registration()

    def poll(self):
        try:
            while True:
                kind, data = self.events.get_nowait()
                if kind == "quiz":
                    self.start_quiz(data)
                elif kind == "result":
                    self.result(data)
                else:
                    self.worker = None
                    self.registration()
                    self.notice.configure(text=f"Connection ended: {data}", fg=ui.PINK)
        except queue.Empty:
            pass
        if self.deadline is not None:
            remaining = max(0, int(self.deadline - time.monotonic() + 0.999))
            self.timer.configure(text=f"{remaining // 60:02d}:{remaining % 60:02d}")
            if remaining == 0:
                self.submit()
        self.root.after(100, self.poll)

    def close(self):
        if self.worker:
            self.worker.close()
        self.root.destroy()


if __name__ == "__main__":
    root = tk.Tk()
    StudentApp(root)
    root.mainloop()
