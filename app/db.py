import json
import sqlite3
import uuid
from datetime import datetime, timezone

from .schemas import TRANSITIONS, Status

SCHEMA = """
CREATE TABLE IF NOT EXISTS leads(id TEXT PRIMARY KEY, source TEXT, name TEXT, email TEXT, phone TEXT,
  instagram TEXT, company TEXT, fields TEXT, score TEXT, reason TEXT, confidence REAL, signals TEXT,
  status TEXT, owner TEXT, messages TEXT, clarify_rounds INTEGER DEFAULT 0, created_at TEXT, updated_at TEXT);
CREATE TABLE IF NOT EXISTS identities(key TEXT PRIMARY KEY, lead_id TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS events(event_id TEXT PRIMARY KEY, lead_id TEXT, done INTEGER, result TEXT);
CREATE TABLE IF NOT EXISTS outbox(dedupe_key TEXT PRIMARY KEY, lead_id TEXT, template TEXT, body TEXT,
  state TEXT, attempts INTEGER, created_at TEXT);
CREATE TABLE IF NOT EXISTS activity(id INTEGER PRIMARY KEY, lead_id TEXT, kind TEXT, detail TEXT, at TEXT);
CREATE TABLE IF NOT EXISTS errors(id INTEGER PRIMARY KEY, stage TEXT, ref TEXT, error TEXT, payload TEXT, at TEXT);
"""


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class InvalidTransition(Exception):
    pass


class DB:
    def __init__(self, path=":memory:"):
        self.conn = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(SCHEMA)

    def run(self, sql, *args):
        return self.conn.execute(sql, args)

    def one(self, sql, *args):
        row = self.run(sql, *args).fetchone()
        return dict(row) if row else None

    def lead(self, lead_id):
        return self.one("SELECT * FROM leads WHERE id=?", lead_id)

    def log(self, lead_id, kind, detail):
        self.run("INSERT INTO activity(lead_id,kind,detail,at) VALUES(?,?,?,?)",
                 lead_id, kind, json.dumps(detail, default=str), now())

    def error(self, stage, ref, error, payload=""):
        self.run("INSERT INTO errors(stage,ref,error,payload,at) VALUES(?,?,?,?,?)",
                 stage, ref, str(error)[:500], payload, now())

    def resolve(self, lead):
        """De-duplicate on email, phone or Instagram handle. Returns (lead_id, is_new, conflict)."""
        keys = [f"{k}:{getattr(lead, k)}" for k in ("email", "phone", "instagram") if getattr(lead, k)]
        found = []
        for key in keys:
            row = self.one("SELECT lead_id FROM identities WHERE key=?", key)
            if row and row["lead_id"] not in found:
                found.append(row["lead_id"])
        lead_id = found[0] if found else uuid.uuid4().hex[:12]
        if not found:
            self.run("INSERT INTO leads(id,source,status,owner,messages,created_at,updated_at) "
                     "VALUES(?,?,?,?,?,?,?)", lead_id, lead.source, Status.NEW.value, "agent", "[]", now(), now())
        for key in keys:
            self.run("INSERT OR IGNORE INTO identities VALUES(?,?)", key, lead_id)
        for col in ("name", "email", "phone", "instagram", "company"):
            if getattr(lead, col):
                self.run(f"UPDATE leads SET {col}=COALESCE({col},?) WHERE id=?", getattr(lead, col), lead_id)
        return lead_id, not found, len(found) > 1

    def update(self, lead_id, **cols):
        assert "status" not in cols, "use transition()"
        cols["updated_at"] = now()
        sets = ",".join(f"{c}=?" for c in cols)
        self.run(f"UPDATE leads SET {sets} WHERE id=?", *cols.values(), lead_id)

    def transition(self, lead_id, new: Status):
        old = Status(self.lead(lead_id)["status"])
        if old == new:
            return
        if new not in TRANSITIONS[old]:
            raise InvalidTransition(f"{old.value} -> {new.value}")
        self.run("UPDATE leads SET status=?, updated_at=? WHERE id=?", new.value, now(), lead_id)
        self.log(lead_id, "status", {"from": old.value, "to": new.value})
