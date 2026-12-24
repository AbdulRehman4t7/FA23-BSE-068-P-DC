"""Candidate desktop application. Run with python client.py."""
import queue
import socket
import threading
import time
import tkinter as tk
from tkinter import messagebox, ttk
from protocol import send_message, receive_message
import ui_theme as ui


def clock(seconds):
    seconds = max(0, int(seconds + 0.999))
    return f"{seconds // 60:02d}:{seconds % 60:02d}"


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
                    try:
                        cmd = self.commands.get(timeout=1)
                    except queue.Empty:
                        cmd = {"type": "SYNC"}
                    if cmd is None:
                        return
                    send_message(sock, cmd)
                    reply = receive_message(sock)
                    if reply["type"] != "ACK":
                        raise ValueError(reply.get("reason", "Unexpected server response"))
                    if reply.get("done"):
                        self.events.put(("result", reply))
                        return
                    if cmd["type"] == "SYNC":
                        self.events.put(("sync", reply["remaining"]))
        except (OSError, EOFError, ValueError) as exc:
            self.events.put(("error", str(exc)))
        finally:
            self.sock = None


class StudentApp:
    def __init__(self, root):
        self.root = root
        root.title("CSC-334 Student Quiz")
        root.geometry(f"{min(1100, root.winfo_screenwidth()-30)}x{min(740, root.winfo_screenheight()-75)}")
        ui.configure(root)
        self.events = queue.Queue()
        self.worker = None
        self.deadline = None
        self.submitting = False
        self.questions = []
        self.answers = {}
        self.index = 0
        self.name = tk.StringVar()
        self.roll = tk.StringVar()
        self.host = tk.StringVar()
        self.port = tk.StringVar(value="5050")
        _, self.actions = ui.header(root, "CSC-334 Student Quiz", "Candidate workspace  /  Offline LAN")
        self.body = ui.frame(root)
        self.body.pack(fill="both", expand=True, padx=20, pady=20)
        self.registration()
        root.protocol("WM_DELETE_WINDOW", self.close)
        root.after(100, self.poll)

    def clear(self):
        for child in self.body.winfo_children():
            child.destroy()
        for child in self.actions.winfo_children():
            child.destroy()

    def centered(self, width=550):
        self.body.columnconfigure(0, weight=1)
        self.body.rowconfigure(0, weight=1)
        panel = ui.panel(self.body, padx=24, pady=22, width=width)
        panel.grid(row=0, column=0)
        return panel

    def registration(self):
        self.clear()
        self.deadline = None
        self.submitting = False
        ui.chip(self.actions, "NOT CONNECTED", ui.SURFACE, ui.MUTED).pack()
        panel = self.centered()
        ui.label(panel, "Candidate Registration", 20, bold=True, title=True).pack(anchor="w")
        ui.label(panel, "Enter your details and the teacher's LAN address.", 11, ui.MUTED,
                 wraplength=510, justify="left").pack(anchor="w", pady=(5, 12))
        ui.rule(panel).pack(fill="x", pady=(0, 14))
        form = ui.frame(panel, ui.PANEL)
        form.pack(fill="x")
        form.columnconfigure(0, weight=2)
        form.columnconfigure(1, weight=1)
        for row, (caption, var, width, mono) in enumerate([
            ("Full name", self.name, 26, False), ("Roll no", self.roll, 17, True),
            ("Teacher server LAN IP", self.host, 26, True), ("TCP port", self.port, 17, True)
        ]):
            box = ui.field(form, caption, var, width, mono)
            box.grid(row=row//2, column=row%2, sticky="ew", padx=(0, 10) if row%2 == 0 else (0, 0), pady=(0, 12))
        info = ui.frame(panel, ui.SURFACE, padx=12, pady=10, highlightbackground=ui.BORDER, highlightthickness=1)
        info.pack(fill="x", pady=(2, 12))
        ui.label(info, "Connection details", 10, ui.GREEN, bold=True).pack(anchor="w")
        ui.label(info, "Use the address and port shown on the teacher dashboard.", 10, ui.MUTED,
                 wraplength=480, justify="left").pack(anchor="w", pady=(3, 0))
        ui.rule(panel).pack(fill="x", pady=(0, 10))
        bottom = ui.frame(panel, ui.PANEL)
        bottom.pack(fill="x")
        self.join_button = ui.button(bottom, "Connect & Start Quiz", self.join)
        self.join_button.pack(side="right")
        self.notice = ui.label(panel, "", 10, ui.ORANGE, wraplength=500, justify="left")
        self.notice.pack(anchor="w", pady=(6, 0))

    def join(self):
        if not self.name.get().strip() or not self.roll.get().strip() or not self.host.get().strip():
            self.notice.configure(text="Enter your name, roll no and teacher server address.")
            return
        try:
            port = int(self.port.get())
            if not 1 <= port <= 65535:
                raise ValueError()
        except ValueError:
            self.notice.configure(text="Enter a valid TCP port.")
            return
        self.join_button.configure(state="disabled")
        self.notice.configure(text="Connecting to the teacher server…", fg=ui.GREEN)
        self.worker = NetworkWorker(self.host.get().strip(), port, self.name.get().strip(), self.roll.get().strip(), self.events)
        self.worker.start()

    def start_quiz(self, reply):
        self.questions = reply["questions"]
        self.answers = {}
        self.index = 0
        self.deadline = time.monotonic() + reply["duration"]
        self.submitting = False
        self.clear()
        ui.label(self.actions, self.name.get(), 10, ui.GREEN, bold=True).pack(side="left", padx=(0, 10))
        self.timer = ui.chip(self.actions, clock(reply["duration"]), ui.SURFACE, ui.GREEN, mono=True)
        self.timer.pack(side="left", padx=(0, 10))
        ui.button(self.actions, "Submit Quiz", self.confirm_submit).pack(side="left")
        self.body.columnconfigure(0, weight=1)
        self.body.columnconfigure(1, weight=0)
        self.body.rowconfigure(0, weight=1)
        main = ui.panel(self.body, padx=18, pady=16)
        main.grid(row=0, column=0, sticky="nsew", padx=(0, 14))
        main.columnconfigure(0, weight=1)
        main.rowconfigure(1, weight=1)
        self.question_meta = ui.label(main, "", 10, ui.GREEN, mono=True, bold=True)
        self.question_meta.grid(row=0, column=0, sticky="w", pady=(0, 10))
        scroll_area = ui.frame(main, ui.PANEL)
        scroll_area.grid(row=1, column=0, sticky="nsew")
        scroll_area.columnconfigure(0, weight=1)
        scroll_area.rowconfigure(0, weight=1)
        self.canvas = tk.Canvas(scroll_area, bg=ui.PANEL, highlightthickness=0)
        self.canvas.grid(row=0, column=0, sticky="nsew")
        bar = ttk.Scrollbar(scroll_area, orient="vertical", style="Quiz.Vertical.TScrollbar", command=self.canvas.yview)
        bar.grid(row=0, column=1, sticky="ns")
        self.canvas.configure(yscrollcommand=bar.set)
        self.question_area = ui.frame(self.canvas, ui.PANEL)
        window = self.canvas.create_window((0, 0), window=self.question_area, anchor="nw")
        self.question_area.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfigure(window, width=e.width))
        ui.rule(main).grid(row=2, column=0, sticky="ew", pady=(10, 8))
        self.nav = ui.frame(main, ui.PANEL)
        self.nav.grid(row=3, column=0, sticky="ew")
        self.navigator = ui.panel(self.body, padx=12, pady=12)
        self.navigator.grid(row=0, column=1, sticky="ns")
        ui.label(self.navigator, "Question Navigator", 14, bold=True, title=True).pack(anchor="w")
        self.answered_label = ui.label(self.navigator, "", 10, ui.MUTED, mono=True)
        self.answered_label.pack(anchor="w", pady=(4, 8))
        nav_area = ui.frame(self.navigator, ui.PANEL)
        nav_area.pack(fill="both", expand=True)
        self.nav_canvas = tk.Canvas(nav_area, bg=ui.PANEL, width=190, highlightthickness=0)
        self.nav_canvas.pack(side="left", fill="both", expand=True)
        nav_scroll = ttk.Scrollbar(nav_area, orient="vertical", style="Quiz.Vertical.TScrollbar",
                                   command=self.nav_canvas.yview)
        nav_scroll.pack(side="right", fill="y")
        self.nav_canvas.configure(yscrollcommand=nav_scroll.set)
        self.nav_grid = ui.frame(self.nav_canvas, ui.PANEL)
        nav_window = self.nav_canvas.create_window((0, 0), window=self.nav_grid, anchor="nw")
        self.nav_grid.bind("<Configure>", lambda e: self.nav_canvas.configure(scrollregion=self.nav_canvas.bbox("all")))
        self.nav_canvas.bind("<Configure>", lambda e: self.nav_canvas.itemconfigure(nav_window, width=e.width))
        self.nav_buttons = []
        ui.rule(self.navigator).pack(fill="x", pady=10)
        ui.label(self.navigator, "Green  Answered\nDark  Current\nGray  Unanswered", 9, ui.MUTED,
                 justify="left").pack(anchor="w")
        self.draw_question()

    def draw_question(self):
        for child in self.question_area.winfo_children():
            child.destroy()
        for child in self.nav.winfo_children():
            child.destroy()
        self.canvas.yview_moveto(0)
        q = self.questions[self.index]
        self.question_meta.configure(text=f"Question {self.index+1:02d} of {len(self.questions)}   /   1 mark")
        ui.rule(self.question_area).pack(fill="x", pady=(0, 12))
        ui.label(self.question_area, q["question"], 15, bold=True, title=True,
                 wraplength=640, justify="left", anchor="w").pack(fill="x", pady=(0, 14))
        self.option_buttons = []
        for i, option in enumerate(q["options"]):
            b = tk.Button(self.question_area, text=f"{chr(65+i)}    {option}", command=lambda n=i: self.select(n),
                          bg=ui.SURFACE, fg=ui.TEXT, activebackground=ui.GREEN_LIGHT, activeforeground=ui.GREEN,
                          font=(ui.FONT, 11), relief="flat", bd=0, highlightthickness=1,
                          highlightbackground=ui.BORDER, padx=12, pady=12, anchor="w",
                          justify="left", wraplength=620, cursor="hand2")
            b.pack(fill="x", pady=(0, 8))
            self.option_buttons.append(b)
        if self.index:
            ui.button(self.nav, "← Previous", lambda: self.jump(self.index-1), "secondary").pack(side="left")
        if self.index < len(self.questions)-1:
            ui.button(self.nav, "Save & Next →", lambda: self.jump(self.index+1)).pack(side="right")
        else:
            ui.button(self.nav, "Submit Quiz", self.confirm_submit).pack(side="right")
        self.update_choices()
        self.update_navigator()

    def update_choices(self):
        qid = self.questions[self.index]["id"]
        for i, b in enumerate(self.option_buttons):
            selected = self.answers.get(qid) == i
            b.configure(bg=ui.GREEN_LIGHT if selected else ui.SURFACE,
                        fg=ui.GREEN if selected else ui.TEXT,
                        highlightbackground=ui.GREEN if selected else ui.BORDER)

    def update_navigator(self):
        self.answered_label.configure(text=f"{len(self.answers)} / {len(self.questions)} answered")
        for i, q in enumerate(self.questions):
            bg = ui.GREEN if i == self.index else ui.GREEN_LIGHT if q["id"] in self.answers else ui.SURFACE
            if i == len(self.nav_buttons):
                b = tk.Button(self.nav_grid, text=f"{i+1:02d}", width=3, relief="flat", bd=0,
                              highlightthickness=1, highlightbackground=ui.BORDER, font=(ui.MONO, 10),
                              command=lambda n=i: self.jump(n), cursor="hand2")
                b.grid(row=i//5, column=i%5, sticky="ew", padx=2, pady=2, ipady=5)
                self.nav_buttons.append(b)
            self.nav_buttons[i].configure(bg=bg, fg="white" if i == self.index else ui.TEXT)

    def select(self, choice):
        if self.submitting:
            return
        qid = self.questions[self.index]["id"]
        if self.answers.get(qid) != choice:
            self.answers[qid] = choice
            self.worker.commands.put({"type": "ANSWER", "id": qid, "choice": choice})
        self.update_choices()
        self.update_navigator()

    def jump(self, index):
        if not self.submitting and 0 <= index < len(self.questions):
            self.index = index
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
        ui.label(self.body, "Submitting your answers…", 16, ui.GREEN, bold=True).pack(pady=35)

    def result(self, reply):
        self.deadline = None
        self.submitting = True
        self.worker = None
        self.clear()
        ui.chip(self.actions, "SESSION CLOSED", ui.SURFACE, ui.MUTED).pack()
        panel = self.centered(510)
        ui.chip(panel, "Confirmed", ui.GREEN_LIGHT).pack(anchor="e")
        ui.label(panel, "Quiz Submitted", 20, bold=True, title=True).pack(anchor="w")
        ui.label(panel, "Your answers have been recorded and graded by the teacher server.", 11, ui.MUTED,
                 wraplength=470, justify="left").pack(anchor="w", pady=(4, 12))
        ui.rule(panel).pack(fill="x", pady=(0, 12))
        details = ui.frame(panel, ui.SURFACE, padx=12, pady=9, highlightbackground=ui.BORDER, highlightthickness=1)
        details.pack(fill="x")
        rows = [("Candidate", self.name.get()), ("Roll no", self.roll.get()),
                ("Questions answered", f"{reply['answered']} / {reply['total']}"),
                ("Score", f"{reply['correct']} / {reply['total']}"), ("Submission mode", reply["status"])]
        for caption, value in rows:
            row = ui.frame(details, ui.SURFACE)
            row.pack(fill="x", pady=3)
            ui.label(row, caption, 10, ui.MUTED).pack(side="left")
            ui.label(row, value, 10, ui.TEXT, mono=True, bold=True).pack(side="right")
        ui.rule(panel).pack(fill="x", pady=12)
        ui.button(panel, "Reset for Next Candidate", self.next_candidate).pack(anchor="e")

    def next_candidate(self):
        self.name.set("")
        self.roll.set("")
        self.questions = []
        self.answers = {}
        self.body.columnconfigure(1, weight=0)
        self.registration()

    def poll(self):
        try:
            while True:
                kind, data = self.events.get_nowait()
                if kind == "quiz":
                    self.start_quiz(data)
                elif kind == "sync" and self.deadline is not None:
                    self.deadline = time.monotonic() + data
                elif kind == "result":
                    self.result(data)
                elif kind == "error":
                    self.worker = None
                    self.body.columnconfigure(1, weight=0)
                    self.registration()
                    self.notice.configure(text=f"Connection ended: {data}")
        except queue.Empty:
            pass
        if self.deadline is not None:
            remaining = max(0, self.deadline - time.monotonic())
            self.timer.configure(text=clock(remaining),
                                 bg=ui.ORANGE_LIGHT if remaining < 60 else ui.SURFACE,
                                 fg=ui.ORANGE if remaining < 60 else ui.GREEN)
            if remaining <= 0:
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
