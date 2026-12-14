import sqlite3
import time

SCHEMA = """
CREATE TABLE IF NOT EXISTS runs(id INTEGER PRIMARY KEY, started REAL, finished REAL, items INTEGER);
CREATE TABLE IF NOT EXISTS snapshots(
    run_id INTEGER, url TEXT, title TEXT, price REAL, currency TEXT, in_stock INTEGER, rating INTEGER,
    PRIMARY KEY(run_id, url));
"""


class Storage:
    def __init__(self, path: str):
        self.db = sqlite3.connect(path)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)

    def start_run(self) -> int:
        cur = self.db.execute("INSERT INTO runs(started) VALUES (?)", (time.time(),))
        self.db.commit()
        return cur.lastrowid

    def save_items(self, run_id: int, items) -> None:
        self.db.executemany(
            "INSERT OR REPLACE INTO snapshots VALUES (?,?,?,?,?,?,?)",
            [(run_id, i.url, i.title, i.price, i.currency, int(i.in_stock), i.rating) for i in items])
        self.db.commit()

    def finish_run(self, run_id: int) -> None:
        n = self.db.execute("SELECT COUNT(*) FROM snapshots WHERE run_id=?", (run_id,)).fetchone()[0]
        self.db.execute("UPDATE runs SET finished=?, items=? WHERE id=?", (time.time(), n, run_id))
        self.db.commit()

    def finished_runs(self) -> list[int]:
        return [r["id"] for r in self.db.execute("SELECT id FROM runs WHERE finished IS NOT NULL ORDER BY id")]

    def snapshot(self, run_id: int) -> dict[str, sqlite3.Row]:
        return {r["url"]: r for r in self.db.execute("SELECT * FROM snapshots WHERE run_id=?", (run_id,))}
