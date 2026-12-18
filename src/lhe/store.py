"""SQLite store: one row per (run, case) so runs can be compared with SQL."""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (
  run_id TEXT PRIMARY KEY, label TEXT, mode TEXT, router INTEGER,
  started_at TEXT, n_cases INTEGER
);
CREATE TABLE IF NOT EXISTS results (
  run_id TEXT, case_id TEXT, category TEXT, question TEXT, safety_critical INTEGER,
  route TEXT, reply TEXT, sources TEXT, top_score REAL,
  grade TEXT, reasons TEXT, reading_grade REAL, words INTEGER,
  judge_grade TEXT, judge_reason TEXT,
  PRIMARY KEY (run_id, case_id)
);
CREATE TABLE IF NOT EXISTS human_labels (
  case_id TEXT, run_id TEXT, labeller TEXT, grade TEXT, note TEXT
);
"""


def connect(path: str | Path = "results/results.db") -> sqlite3.Connection:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(path)
    con.executescript(SCHEMA)
    return con


def save_run(con, run_id, label, mode, router, started_at, rows):
    con.execute("INSERT OR REPLACE INTO runs VALUES (?,?,?,?,?,?)",
                (run_id, label, mode, int(router), started_at, len(rows)))
    con.executemany(
        "INSERT OR REPLACE INTO results VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        [(run_id, r["case_id"], r["category"], r["question"], int(r["safety_critical"]),
          r["route"], r["reply"], json.dumps(r["sources"]), r["top_score"], r["grade"],
          json.dumps(r["reasons"]), r["reading_grade"], r["words"],
          r.get("judge_grade"), r.get("judge_reason")) for r in rows])
    con.commit()
