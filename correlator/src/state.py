from __future__ import annotations

import sqlite3
import time
from typing import Dict, List, Tuple, Any


SCHEMA = """
CREATE TABLE IF NOT EXISTS hits (
  rule_id TEXT NOT NULL,
  group_key TEXT NOT NULL,
  ts REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_hits_rule_group_ts ON hits(rule_id, group_key, ts);

CREATE TABLE IF NOT EXISTS suppress (
  rule_id TEXT NOT NULL,
  group_key TEXT NOT NULL,
  last_alert_ts REAL NOT NULL,
  PRIMARY KEY(rule_id, group_key)
);
"""


class SqliteState:
    def __init__(self, path: str) -> None:
        self.path = path
        self.conn = sqlite3.connect(self.path, check_same_thread=False)
        self.conn.executescript(SCHEMA)
        self.conn.commit()

    def add_hit(self, rule_id: str, group_key: str, ts: float) -> None:
        self.conn.execute("INSERT INTO hits(rule_id, group_key, ts) VALUES(?,?,?)", (rule_id, group_key, ts))
        self.conn.commit()

    def count_hits(self, rule_id: str, group_key: str, since_ts: float) -> int:
        cur = self.conn.execute(
            "SELECT COUNT(*) FROM hits WHERE rule_id=? AND group_key=? AND ts>=?",
            (rule_id, group_key, since_ts),
        )
        return int(cur.fetchone()[0])

    def prune(self, older_than_ts: float) -> None:
        self.conn.execute("DELETE FROM hits WHERE ts < ?", (older_than_ts,))
        self.conn.commit()

    def is_suppressed(self, rule_id: str, group_key: str, now: float, suppression_seconds: int) -> bool:
        cur = self.conn.execute("SELECT last_alert_ts FROM suppress WHERE rule_id=? AND group_key=?", (rule_id, group_key))
        row = cur.fetchone()
        if not row:
            return False
        return (now - float(row[0])) < suppression_seconds

    def set_suppressed(self, rule_id: str, group_key: str, now: float) -> None:
        self.conn.execute(
            "INSERT INTO suppress(rule_id, group_key, last_alert_ts) VALUES(?,?,?) "
            "ON CONFLICT(rule_id, group_key) DO UPDATE SET last_alert_ts=excluded.last_alert_ts",
            (rule_id, group_key, now),
        )
        self.conn.commit()
