"""Local storage for actual session summaries."""
import json
import sqlite3
from pathlib import Path

FIELDS = ("_id", "name", "roll", "ip", "status", "answered", "correct", "total", "submitted")


class ResultsStore:
    def __init__(self, path=None):
        path = Path(path) if path else Path(__file__).resolve().parent / "data" / "results.sqlite3"
        path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path)
        self.db.execute("CREATE TABLE IF NOT EXISTS sessions (id TEXT PRIMARY KEY, payload TEXT NOT NULL)")
        self.db.commit()
        self.saved = {}

    def history(self):
        records = []
        for key, payload in self.db.execute("SELECT id, payload FROM sessions ORDER BY rowid"):
            record = json.loads(payload)
            if record["status"] == "In progress":
                record["status"] = "Disconnected"
            records.append(record)
        self.save(records)
        return records

    def save(self, records):
        updates = []
        for record in records:
            if not record.get("_id"):
                continue
            payload = json.dumps({k: record.get(k) for k in FIELDS}, ensure_ascii=False)
            if self.saved.get(record["_id"]) != payload:
                updates.append((record["_id"], payload))
        if updates:
            with self.db:
                self.db.executemany(
                    "INSERT INTO sessions(id, payload) VALUES (?, ?) "
                    "ON CONFLICT(id) DO UPDATE SET payload=excluded.payload", updates)
            self.saved.update(updates)

    def close(self):
        self.db.close()
