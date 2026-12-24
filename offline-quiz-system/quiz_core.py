"""Quiz data, marking, export, and the LAN server."""
import csv
import random
import socket
import threading
import time
import uuid
from datetime import datetime
from pathlib import Path
from openpyxl import Workbook, load_workbook
from protocol import receive_message, send_message

HEADERS = ("Question", "OptionA", "OptionB", "OptionC", "OptionD", "Answer")


def create_template(path):
    """Write only the column headers. The teacher supplies all questions."""
    book = Workbook()
    sheet = book.active
    sheet.title = "Questions"
    sheet.append(HEADERS)
    from openpyxl.styles import Font, PatternFill
    for cell in sheet[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="003B1B")
    for col, width in zip("ABCDEF", (55, 25, 25, 25, 25, 12)):
        sheet.column_dimensions[col].width = width
    sheet.freeze_panes = "A2"
    book.save(path)


def load_bank(path):
    book = load_workbook(path, read_only=True, data_only=True)
    try:
        rows = book.worksheets[0].iter_rows(values_only=True)
        header = next(rows, ())
        names = [str(v or "").strip().lower() for v in header]
        if any(h.lower() not in names for h in HEADERS):
            raise ValueError("Required columns are: " + ", ".join(HEADERS))
        if any(names.count(h.lower()) != 1 for h in HEADERS):
            raise ValueError("Column names must be unique")
        indexes = [names.index(h.lower()) for h in HEADERS]
        questions, errors = [], []
        for number, row in enumerate(rows, 2):
            values = [str(row[i] if i < len(row) and row[i] is not None else "").strip() for i in indexes]
            if not any(values):
                continue
            question, *options, answer = values
            answer = answer.upper()
            if not question or not all(options) or answer not in ("A", "B", "C", "D"):
                errors.append(f"Row {number}: fill all fields and use A, B, C or D for Answer")
            elif len(set(options)) != 4:
                errors.append(f"Row {number}: options must be different")
            else:
                questions.append({"question": question, "options": options, "answer": "ABCD".index(answer)})
        if errors:
            raise ValueError("\n".join(errors[:12]) + (f"\nAnd {len(errors)-12} more" if len(errors) > 12 else ""))
        if not questions:
            raise ValueError("The question bank contains no questions")
        return questions
    finally:
        book.close()


def make_paper(bank, rng=None):
    rng = rng or random.SystemRandom()
    order = list(bank)
    rng.shuffle(order)
    public, keys = [], {}
    for i, item in enumerate(order):
        choices = list(enumerate(item["options"]))
        rng.shuffle(choices)
        qid = str(i)
        public.append({"id": qid, "question": item["question"], "options": [v for _, v in choices]})
        keys[qid] = next(j for j, (original, _) in enumerate(choices) if original == item["answer"])
    return public, keys


def grade(keys, answers):
    correct = sum(answers.get(qid) == answer for qid, answer in keys.items())
    return correct, len(keys)


def export_results(path, records):
    columns = ["Name", "Roll number", "IP", "Status", "Answered", "Correct", "Total", "Percent", "Submitted"]
    rows = []
    for r in records:
        total = r["total"]
        rows.append([r["name"], r["roll"], r["ip"], r["status"], r["answered"],
                     r["correct"] if r["correct"] is not None else "",
                     total, round(100 * r["correct"] / total, 2) if total and r["correct"] is not None else "",
                     r.get("submitted", "")])
    path = Path(path)
    if path.suffix.lower() == ".csv":
        with path.open("w", newline="", encoding="utf-8-sig") as stream:
            writer = csv.writer(stream)
            writer.writerow(columns)
            writer.writerows(rows)
    elif path.suffix.lower() == ".xlsx":
        book = Workbook()
        sheet = book.active
        sheet.title = "Results"
        sheet.append(columns)
        for row in rows:
            sheet.append(row)
        from openpyxl.styles import Font, PatternFill
        for cell in sheet[1]:
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill("solid", fgColor="003B1B")
        sheet.freeze_panes = "A2"
        sheet.auto_filter.ref = sheet.dimensions
        for col in sheet.columns:
            sheet.column_dimensions[col[0].column_letter].width = min(36, max(14, max(len(str(c.value or "")) for c in col) + 2))
        book.save(path)
    else:
        raise ValueError("Choose a .csv or .xlsx file")


class QuizServer:
    """One worker per connection. Shared records are guarded by a reentrant lock."""
    def __init__(self, bank, duration):
        self.bank = list(bank)
        self.duration = duration
        self.lock = threading.RLock()
        self.records = {}
        self.running = threading.Event()
        self.listener = None
        self.connections = set()
        self.next_id = 0

    def start(self, host, port):
        if self.running.is_set():
            raise RuntimeError("Server is already running")
        listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            listener.bind((host, port))
            listener.listen(64)
            listener.settimeout(0.5)
        except Exception:
            listener.close()
            raise
        self.listener = listener
        self.running.set()
        threading.Thread(target=self._accept, args=(listener,), daemon=True).start()
        threading.Thread(target=self._clock, daemon=True).start()
        return listener.getsockname()[1]

    def stop(self):
        self.running.clear()
        if self.listener:
            self.listener.close()
        with self.lock:
            for r in self.records.values():
                if r["status"] == "In progress":
                    r["status"] = "Disconnected"
            for conn in list(self.connections):
                try:
                    conn.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass
                conn.close()

    def snapshot(self):
        with self.lock:
            return [dict(r) for r in self.records.values()]

    def extend_time(self, seconds):
        """Extend the remaining time for currently running quiz sessions."""
        if seconds <= 0:
            raise ValueError("Extension must be positive")
        count = 0
        with self.lock:
            now = time.monotonic()
            for r in self.records.values():
                if r["status"] == "In progress":
                    if now >= r["_deadline"]:
                        self._finish(r, "Timed out")
                    else:
                        r["_deadline"] += seconds
                        count += 1
        return count

    def _accept(self, listener):
        while self.running.is_set():
            try:
                conn, addr = listener.accept()
            except socket.timeout:
                continue
            except OSError:
                break
            with self.lock:
                self.connections.add(conn)
            threading.Thread(target=self._handle, args=(conn, addr[0]), daemon=True).start()

    def _finish(self, r, status):
        if r["status"] != "In progress":
            return
        r["correct"], _ = grade(r["_keys"], r["_answers"])
        r["status"] = status
        r["submitted"] = datetime.now().isoformat(timespec="seconds")

    def _clock(self):
        while self.running.is_set():
            with self.lock:
                now = time.monotonic()
                for r in self.records.values():
                    if r["status"] == "In progress" and now >= r["_deadline"]:
                        self._finish(r, "Timed out")
            time.sleep(0.2)

    def _handle(self, conn, ip):
        sid = None
        try:
            first = receive_message(conn)
            if first["type"] != "REGISTER":
                raise ValueError("Registration required")
            name, roll = first.get("name"), first.get("roll")
            if not isinstance(name, str) or not isinstance(roll, str) or not name.strip() or not roll.strip():
                raise ValueError("Enter a name and roll number")
            public, keys = make_paper(self.bank)
            with self.lock:
                self.next_id += 1
                sid = self.next_id
                self.records[sid] = dict(name=name.strip()[:100], roll=roll.strip()[:60], ip=ip,
                    status="In progress", answered=0, correct=None, total=len(keys), submitted="",
                    _id=uuid.uuid4().hex, _keys=keys, _answers={}, _deadline=time.monotonic() + self.duration)
            send_message(conn, {"type": "QUIZ", "questions": public, "duration": self.duration})
            while self.running.is_set():
                msg = receive_message(conn)
                with self.lock:
                    r = self.records[sid]
                    if time.monotonic() >= r["_deadline"]:
                        self._finish(r, "Timed out")
                    if msg["type"] == "ANSWER" and r["status"] == "In progress":
                        qid, choice = msg.get("id"), msg.get("choice")
                        if not isinstance(qid, str) or qid not in r["_keys"] or type(choice) is not int or choice not in range(4):
                            raise ValueError("Invalid answer")
                        r["_answers"][qid] = choice
                        r["answered"] = len(r["_answers"])
                    elif msg["type"] == "SUBMIT":
                        self._finish(r, "Submitted")
                    elif msg["type"] not in ("ANSWER", "SYNC"):
                        raise ValueError("Unknown message type")
                    done = r["status"] != "In progress"
                    reply = {"type": "ACK", "done": done, "status": r["status"],
                             "remaining": max(0, r["_deadline"] - time.monotonic()) if not done else 0}
                    if done:
                        reply.update(correct=r["correct"], total=r["total"], answered=r["answered"])
                send_message(conn, reply)
                if done:
                    break
        except (EOFError, OSError):
            pass
        except (ValueError, UnicodeError) as exc:
            try:
                send_message(conn, {"type": "ERROR", "reason": str(exc)})
            except OSError:
                pass
        finally:
            conn.close()
            with self.lock:
                self.connections.discard(conn)
                if sid is not None and self.records[sid]["status"] == "In progress":
                    self.records[sid]["status"] = "Disconnected"
