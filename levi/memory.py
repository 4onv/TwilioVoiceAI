import hashlib
import hmac
import sqlite3
from typing import Protocol


class MemoryPort(Protocol):
    def get_profile(self, key: str) -> tuple[str, str] | None: ...
    def upsert_profile(self, key: str, name: str, topic: str) -> None: ...
    def get_show(self, key: str) -> str: ...
    def save_show(self, key: str, ending: str) -> None: ...
    def forget_show(self, key: str) -> None: ...
    def forget(self, key: str) -> None: ...


def caller_key(secret: str, identity: str) -> str:
    return hmac.new(secret.encode(), identity.encode(), hashlib.sha256).hexdigest()


class Memory:
    """One small opt-in profile per caller. Calls run on a single event loop."""

    def __init__(self, path: str):
        self.db = sqlite3.connect(path, timeout=0.1, check_same_thread=False)
        self.db.execute("PRAGMA secure_delete=ON")
        self.db.execute(
            "CREATE TABLE IF NOT EXISTS profiles (id TEXT PRIMARY KEY, name TEXT, topic TEXT)"
        )
        # Independent consent. Existing profiles need no migration or rewrite.
        self.db.execute(
            "CREATE TABLE IF NOT EXISTS shows (id TEXT PRIMARY KEY, ending TEXT NOT NULL)"
        )

    def get_show(self, key):
        row = self.db.execute("SELECT ending FROM shows WHERE id=?", (key,)).fetchone()
        return row[0] if row else ""

    def save_show(self, key, ending):
        with self.db:
            self.db.execute("INSERT OR REPLACE INTO shows VALUES (?,?)", (key, ending))

    def forget_show(self, key):
        with self.db:
            self.db.execute("DELETE FROM shows WHERE id=?", (key,))

    def get_profile(self, key):
        return self.db.execute("SELECT name, topic FROM profiles WHERE id=?", (key,)).fetchone()

    def upsert_profile(self, key, name, topic):
        with self.db:
            self.db.execute("INSERT OR REPLACE INTO profiles VALUES (?,?,?)", (key, name, topic))

    def forget(self, key):
        with self.db:
            self.db.execute("DELETE FROM profiles WHERE id=?", (key,))
            self.db.execute("DELETE FROM shows WHERE id=?", (key,))
