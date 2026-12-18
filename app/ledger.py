"""SQLite audit log. It also drives rate limits and monthly budgets."""
import sqlite3
import threading
import time


class Ledger:
    def __init__(self, path=":memory:"):
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.lock = threading.RLock()
        self.db.execute("""CREATE TABLE IF NOT EXISTS calls(
            ts REAL, month TEXT, team TEXT, model TEXT, outcome TEXT,
            question TEXT, sources TEXT, cost_usd REAL)""")

    def record(self, team, model, outcome, question="", sources="", cost=0.0):
        with self.lock, self.db:
            self.db.execute("INSERT INTO calls VALUES (?,?,?,?,?,?,?,?)",
                            (time.time(), time.strftime("%Y-%m", time.gmtime()), team, model, outcome,
                             question, sources, cost))

    def calls_last_minute(self, team) -> int:
        with self.lock:
            return self.db.execute("SELECT COUNT(*) FROM calls WHERE team=? AND ts>?",
                                   (team, time.time() - 60)).fetchone()[0]

    def spend_this_month(self, team) -> float:
        with self.lock:
            return self.db.execute("SELECT COALESCE(SUM(cost_usd),0) FROM calls WHERE team=? AND month=?",
                                   (team, time.strftime("%Y-%m", time.gmtime()))).fetchone()[0]

    def outcomes(self, team) -> dict:
        with self.lock:
            return dict(self.db.execute("SELECT outcome, COUNT(*) FROM calls WHERE team=? GROUP BY outcome", (team,)))
