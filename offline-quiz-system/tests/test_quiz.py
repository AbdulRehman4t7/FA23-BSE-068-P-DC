import csv
import random
import socket
import tempfile
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from openpyxl import Workbook, load_workbook
from protocol import receive_message, send_message
from quiz_core import QuizServer, create_template, export_results, grade, load_bank, make_paper
from results_store import ResultsStore

class QuizTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bank = [
            {"question": f"Test question {i}", "options": ["One", "Two", "Three", "Four"], "answer": i % 4}
            for i in range(4)
        ]

    def test_blank_template_and_loading(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "template.xlsx"
            create_template(path)
            with self.assertRaisesRegex(ValueError, "no questions"):
                load_bank(path)
            book = load_workbook(path)
            book.active.append(["Test question", "One", "Two", "Three", "Four", "B"])
            book.save(path)
            book.close()
            self.assertEqual(load_bank(path)[0]["answer"], 1)

    def test_results_store_reopens(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "results.sqlite3"
            store = ResultsStore(path)
            store.save([dict(_id="test", name="Test", roll="T1", ip="127.0.0.1",
                             status="In progress", answered=1, correct=None, total=4, submitted="")])
            store.close()
            store = ResultsStore(path)
            self.assertEqual(store.history()[0]["status"], "Disconnected")
            store.close()

    def test_fragmented_utf8_frame(self):
        payload = '{"type":"REGISTER","name":"Zoë"}'.encode("utf-8")
        frame = str(len(payload)).zfill(10).encode("ascii") + payload
        class FragmentedStream:
            def __init__(self, data):
                self.data = data
            def recv(self, size):
                part, self.data = self.data[:1], self.data[1:]
                return part
        self.assertEqual(receive_message(FragmentedStream(frame))["name"], "Zoë")

    def test_randomization_and_grading(self):
        paper, keys = make_paper(self.bank, random.Random(42))
        self.assertTrue(all("answer" not in q for q in paper))
        for q in paper:
            original = next(item for item in self.bank if item["question"] == q["question"])
            self.assertEqual(q["options"][keys[q["id"]]], original["options"][original["answer"]])
        self.assertEqual(grade(keys, keys), (len(self.bank), len(self.bank)))

    def test_invalid_bank(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bad.xlsx"
            book = Workbook()
            book.active.append(["Question", "OptionA", "OptionB", "OptionC", "OptionD", "Answer"])
            book.active.append(["Question?", "A", "B", "", "D", "Z"])
            book.save(path)
            with self.assertRaisesRegex(ValueError, "Row 2"):
                load_bank(path)

    def test_concurrent_candidates(self):
        server = QuizServer(self.bank, 20)
        port = server.start("127.0.0.1", 0)
        try:
            def candidate(i):
                with socket.create_connection(("127.0.0.1", port), timeout=10) as conn:
                    send_message(conn, {"type": "REGISTER", "name": f"Student {i}", "roll": str(i)})
                    paper = receive_message(conn)
                    self.assertEqual(paper["type"], "QUIZ")
                    send_message(conn, {"type": "ANSWER", "id": paper["questions"][0]["id"], "choice": 0})
                    self.assertFalse(receive_message(conn)["done"])
                    send_message(conn, {"type": "SUBMIT"})
                    return receive_message(conn)
            with ThreadPoolExecutor(max_workers=36) as pool:
                replies = list(pool.map(candidate, range(36)))
            self.assertTrue(all(r["done"] and r["status"] == "Submitted" for r in replies))
            records = server.snapshot()
            self.assertEqual(len(records), 36)
            self.assertTrue(all(r["answered"] == 1 for r in records))
            with tempfile.TemporaryDirectory() as tmp:
                xlsx, csv_path = Path(tmp) / "results.xlsx", Path(tmp) / "results.csv"
                export_results(xlsx, records)
                export_results(csv_path, records)
                book = load_workbook(xlsx, read_only=True)
                self.assertEqual(book.active.max_row, 37)
                book.close()
                with csv_path.open(encoding="utf-8-sig", newline="") as stream:
                    self.assertEqual(len(list(csv.reader(stream))), 37)
        finally:
            server.stop()

    def test_timeout(self):
        server = QuizServer(self.bank, 0.35)
        port = server.start("127.0.0.1", 0)
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=5) as conn:
                send_message(conn, {"type": "REGISTER", "name": "Test", "roll": "T1"})
                receive_message(conn)
                time.sleep(0.6)
                send_message(conn, {"type": "SUBMIT"})
                reply = receive_message(conn)
                self.assertEqual(reply["status"], "Timed out")
                self.assertEqual(reply["correct"], 0)
        finally:
            server.stop()

    def test_time_extension(self):
        server = QuizServer(self.bank, 10)
        port = server.start("127.0.0.1", 0)
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=5) as conn:
                send_message(conn, {"type": "REGISTER", "name": "Test", "roll": "T1"})
                receive_message(conn)
                self.assertEqual(server.extend_time(60), 1)
                send_message(conn, {"type": "SYNC"})
                self.assertGreater(receive_message(conn)["remaining"], 60)
                send_message(conn, {"type": "SUBMIT"})
                receive_message(conn)
        finally:
            server.stop()


if __name__ == "__main__":
    unittest.main()
