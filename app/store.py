import json
import sqlite3
import time
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path


class Store:
    def __init__(self, path: str):
        self.path = path
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        with closing(self._connect()) as db, db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS responses "
                "(path TEXT PRIMARY KEY, body TEXT NOT NULL, saved_at REAL NOT NULL)"
            )
            db.execute(
                "CREATE TABLE IF NOT EXISTS api_calls "
                "(month TEXT PRIMARY KEY, used INTEGER NOT NULL)"
            )

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.path, timeout=10)

    def get(self, path: str):
        with closing(self._connect()) as db:
            row = db.execute(
                "SELECT body, saved_at FROM responses WHERE path = ?", (path,)
            ).fetchone()
        if row is None:
            return None
        return json.loads(row[0]), time.time() - row[1]

    def save(self, path: str, body) -> None:
        with closing(self._connect()) as db, db:
            db.execute(
                "INSERT OR REPLACE INTO responses VALUES (?, ?, ?)",
                (path, json.dumps(body), time.time()),
            )

    def use_call(self, limit: int) -> bool:
        month = datetime.now(timezone.utc).strftime("%Y-%m")
        with closing(self._connect()) as db, db:
            db.execute("INSERT OR IGNORE INTO api_calls VALUES (?, 0)", (month,))
            cursor = db.execute(
                "UPDATE api_calls SET used = used + 1 WHERE month = ? AND used < ?",
                (month, limit),
            )
            return cursor.rowcount == 1
