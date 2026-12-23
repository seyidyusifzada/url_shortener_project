"""SQLite data store. All queries are parameterised."""

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS links (
    code       TEXT PRIMARY KEY,
    url        TEXT NOT NULL,
    owner      TEXT NOT NULL,
    custom     INTEGER NOT NULL,
    created_at INTEGER NOT NULL,
    expires_at INTEGER,
    clicks     INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_links_owner_url ON links (owner, url);
"""


@dataclass(frozen=True)
class Link:
    code: str
    url: str
    owner: str
    custom: bool
    created_at: int
    expires_at: int | None
    clicks: int = 0


class Storage:
    def __init__(self, path: str, timeout: float = 5.0) -> None:
        self.path = path
        self.timeout = timeout
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as db:
            db.executescript(SCHEMA)

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        """One connection per operation, with a lock timeout (resilience)."""
        db = sqlite3.connect(self.path, timeout=self.timeout)
        db.row_factory = sqlite3.Row
        try:
            with db:  # commits on success, rolls back on error
                yield db
        finally:
            db.close()

    @staticmethod
    def _to_link(row: sqlite3.Row | None) -> Link | None:
        if row is None:
            return None
        return Link(**{**dict(row), "custom": bool(row["custom"])})

    def insert(self, link: Link) -> bool:
        """Return False if the code is already taken."""
        try:
            with self._connect() as db:
                db.execute(
                    "INSERT INTO links VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (link.code, link.url, link.owner, int(link.custom),
                     link.created_at, link.expires_at, link.clicks),
                )
        except sqlite3.IntegrityError:
            return False
        return True

    def get(self, code: str) -> Link | None:
        with self._connect() as db:
            row = db.execute("SELECT * FROM links WHERE code = ?", (code,)).fetchone()
        return self._to_link(row)

    def find_permanent(self, owner: str, url: str) -> Link | None:
        """Existing generated, non-expiring link of this owner for this URL."""
        with self._connect() as db:
            row = db.execute(
                "SELECT * FROM links WHERE owner = ? AND url = ? "
                "AND custom = 0 AND expires_at IS NULL LIMIT 1",
                (owner, url),
            ).fetchone()
        return self._to_link(row)

    def add_click(self, code: str) -> None:
        with self._connect() as db:
            db.execute("UPDATE links SET clicks = clicks + 1 WHERE code = ?", (code,))

    def delete(self, code: str) -> None:
        with self._connect() as db:
            db.execute("DELETE FROM links WHERE code = ?", (code,))

    def ping(self) -> None:
        with self._connect() as db:
            db.execute("SELECT 1 FROM links LIMIT 1")
