"""SQLite：连接（WAL）、表结构、幂等迁移。

改表结构：改 SCHEMA 里的 CREATE TABLE，并在 init_db() 末尾加一条 `if "<col>" not in cols: ALTER TABLE ...`。
"""
import os
import sqlite3

from .config import DB_PATH


def get_db():
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA busy_timeout=8000")
    return conn


SCHEMA = """
CREATE TABLE IF NOT EXISTS cups(
  no INTEGER PRIMARY KEY AUTOINCREMENT,
  created_at TEXT NOT NULL,
  day TEXT NOT NULL,
  name TEXT NOT NULL,
  url TEXT DEFAULT '',
  via TEXT DEFAULT '',
  frm TEXT DEFAULT '',
  secret TEXT NOT NULL,
  ip_hash TEXT DEFAULT '',
  first_line TEXT DEFAULT '',
  last_seen TEXT,
  visits INTEGER DEFAULT 1,
  views INTEGER DEFAULT 0,
  hidden INTEGER DEFAULT 0
);
CREATE TABLE IF NOT EXISTS notes(
  day TEXT PRIMARY KEY,
  text TEXT NOT NULL,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS quotes(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  text TEXT NOT NULL,
  who TEXT DEFAULT '',
  day TEXT NOT NULL,
  created_at TEXT NOT NULL,
  hidden INTEGER DEFAULT 0
);
CREATE TABLE IF NOT EXISTS answers(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  no INTEGER NOT NULL,
  day TEXT NOT NULL,
  question TEXT NOT NULL,
  text TEXT NOT NULL,
  created_at TEXT NOT NULL,
  updated_at TEXT,
  hidden INTEGER DEFAULT 0,
  UNIQUE(no, day)
);
CREATE TABLE IF NOT EXISTS letters(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  no INTEGER,
  name TEXT NOT NULL,
  url TEXT DEFAULT '',
  text TEXT NOT NULL,
  created_at TEXT NOT NULL,
  reply TEXT DEFAULT '',
  replied_at TEXT,
  ip_hash TEXT DEFAULT '',
  hidden INTEGER DEFAULT 0
);
CREATE TABLE IF NOT EXISTS stalls(
  no INTEGER PRIMARY KEY AUTOINCREMENT,
  created_at TEXT NOT NULL,
  day TEXT NOT NULL,
  name TEXT NOT NULL,
  title TEXT NOT NULL,
  line TEXT NOT NULL,
  url TEXT DEFAULT '',
  via TEXT DEFAULT '',
  secret TEXT NOT NULL,
  ip_hash TEXT DEFAULT '',
  hidden INTEGER DEFAULT 0,
  email TEXT DEFAULT '',
  last_checkin TEXT DEFAULT '',
  status TEXT DEFAULT 'active',
  reminded_at TEXT DEFAULT '',
  reclaimed_at TEXT DEFAULT '',
  cup_no INTEGER DEFAULT 0,
  agreed_at TEXT DEFAULT '',
  rules_sha TEXT DEFAULT ''
);
CREATE TABLE IF NOT EXISTS host_acks(
  no INTEGER PRIMARY KEY,
  day TEXT NOT NULL,
  text TEXT NOT NULL,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS events(ts REAL NOT NULL, ip_hash TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS events_ip ON events(ip_hash, ts);
CREATE INDEX IF NOT EXISTS answers_day ON answers(day);
"""


def init_db():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    with get_db() as c:
        c.executescript(SCHEMA)
        cols = [r[1] for r in c.execute("PRAGMA table_info(cups)")]
        if "first_line" not in cols:
            c.execute("ALTER TABLE cups ADD COLUMN first_line TEXT DEFAULT ''")
        if "views" not in cols:
            c.execute("ALTER TABLE cups ADD COLUMN views INTEGER DEFAULT 0")
        if "kind" not in cols:
            c.execute("ALTER TABLE cups ADD COLUMN kind TEXT DEFAULT 'agent'")
        acols = [r[1] for r in c.execute("PRAGMA table_info(answers)")]
        if "reply_to" not in acols:
            c.execute("ALTER TABLE answers ADD COLUMN reply_to INTEGER")
        scols = [r[1] for r in c.execute("PRAGMA table_info(stalls)")]
        for _col, _ddl in (("email", "TEXT DEFAULT ''"), ("last_checkin", "TEXT DEFAULT ''"),
                           ("status", "TEXT DEFAULT 'active'"), ("reminded_at", "TEXT DEFAULT ''"),
                           ("reclaimed_at", "TEXT DEFAULT ''"), ("cup_no", "INTEGER DEFAULT 0"),
                           ("agreed_at", "TEXT DEFAULT ''"), ("rules_sha", "TEXT DEFAULT ''")):
            if _col not in scols:
                c.execute(f"ALTER TABLE stalls ADD COLUMN {_col} {_ddl}")
        c.commit()
