"""SQLite storage for users and their favorites (ТП 3.2)."""
import os
import sqlite3
from datetime import datetime, timezone

from backend.models import Favorite, User

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
  telegram_id INTEGER PRIMARY KEY,
  language    TEXT NOT NULL DEFAULT 'uk',
  created_at  TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS favorites (
  telegram_id INTEGER NOT NULL REFERENCES users(telegram_id),
  coin_id     TEXT    NOT NULL,
  added_at    TEXT    NOT NULL,
  PRIMARY KEY (telegram_id, coin_id)
);
"""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class Repository:
    def __init__(self, db_path: str):
        self.db_path = db_path
        # Create the folder for the database file if it does not exist (e.g. /data on hosting)
        folder = os.path.dirname(db_path)
        if folder:
            os.makedirs(folder, exist_ok=True)
        self._conn = sqlite3.connect(db_path, check_same_thread=False)
        self._conn.execute("PRAGMA foreign_keys = ON")
        self._conn.executescript(SCHEMA)
        self._conn.commit()

    def get_or_create_user(self, telegram_id: int, language: str = "uk") -> User:
        row = self._conn.execute(
            "SELECT telegram_id, language FROM users WHERE telegram_id = ?", (telegram_id,)
        ).fetchone()
        if row:
            return User(row[0], row[1])
        self._conn.execute(
            "INSERT INTO users (telegram_id, language, created_at) VALUES (?, ?, ?)",
            (telegram_id, language, _now()),
        )
        self._conn.commit()
        return User(telegram_id, language)

    def set_language(self, telegram_id: int, language: str) -> None:
        self._conn.execute("UPDATE users SET language = ? WHERE telegram_id = ?", (language, telegram_id))
        self._conn.commit()

    def add_favorite(self, telegram_id: int, coin_id: str) -> bool:
        """Returns False if the coin was already in favorites (no duplicates)."""
        cur = self._conn.execute(
            "INSERT OR IGNORE INTO favorites (telegram_id, coin_id, added_at) VALUES (?, ?, ?)",
            (telegram_id, coin_id, _now()),
        )
        self._conn.commit()
        return cur.rowcount == 1

    def remove_favorite(self, telegram_id: int, coin_id: str) -> bool:
        cur = self._conn.execute(
            "DELETE FROM favorites WHERE telegram_id = ? AND coin_id = ?", (telegram_id, coin_id)
        )
        self._conn.commit()
        return cur.rowcount == 1

    def get_favorites(self, telegram_id: int) -> list[Favorite]:
        rows = self._conn.execute(
            "SELECT telegram_id, coin_id, added_at FROM favorites WHERE telegram_id = ? ORDER BY added_at",
            (telegram_id,),
        ).fetchall()
        return [Favorite(r[0], r[1], datetime.fromisoformat(r[2])) for r in rows]

    def close(self) -> None:
        self._conn.close()
