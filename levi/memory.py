import hashlib
import hmac
import sqlite3
from typing import Protocol


class MemoryPort(Protocol):
    def get_profile(self, key: str) -> tuple[str, str] | None: ...
    def upsert_profile(self, key: str, name: str, topic: str) -> None: ...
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

    def get_profile(self, key):
        return self.db.execute("SELECT name, topic FROM profiles WHERE id=?", (key,)).fetchone()

    def upsert_profile(self, key, name, topic):
        with self.db:
            self.db.execute("INSERT OR REPLACE INTO profiles VALUES (?,?,?)", (key, name, topic))

    def forget(self, key):
        with self.db:
            self.db.execute("DELETE FROM profiles WHERE id=?", (key,))
