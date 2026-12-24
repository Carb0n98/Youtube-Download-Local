"""Persistência local do histórico de downloads."""
from __future__ import annotations

import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path


def database_path() -> Path:
    base = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
    folder = base / "YTDownloadManager"
    folder.mkdir(parents=True, exist_ok=True)
    return folder / "downloads.db"


class DownloadHistory:
    def __init__(self, path: Path | None = None):
        self.path = path or database_path()
        self._initialize()

    @contextmanager
    def _connect(self):
        connection = sqlite3.connect(self.path, timeout=10)
        connection.row_factory = sqlite3.Row
        try:
            yield connection
            connection.commit()
        finally:
            connection.close()

    def _initialize(self):
        with self._connect() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS downloads (
                id TEXT PRIMARY KEY, url TEXT NOT NULL, title TEXT NOT NULL,
                format TEXT NOT NULL, quality TEXT NOT NULL, scope TEXT NOT NULL,
                destination TEXT NOT NULL, status TEXT NOT NULL,
                created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
                estimated_bytes INTEGER, downloaded_bytes INTEGER NOT NULL DEFAULT 0,
                output_path TEXT NOT NULL DEFAULT '', error TEXT NOT NULL DEFAULT ''
            )""")
            now = self._now()
            db.execute("""UPDATE downloads SET status='Interrompido', updated_at=?
                WHERE status IN ('Pendente','Obtendo informações','Baixando','Pausado','Processando arquivo','Cancelando')""", (now,))

    @staticmethod
    def _now():
        return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")

    def add(self, task):
        now = self._now()
        with self._connect() as db:
            db.execute("""INSERT OR REPLACE INTO downloads
                (id,url,title,format,quality,scope,destination,status,created_at,updated_at)
                VALUES (?,?,?,?,?,?,?,?,?,?)""", (task.id, task.url, task.title, task.format,
                task.quality, task.scope, str(task.destination), task.status, now, now))

    def update(self, task_id: str, *, status=None, title=None, estimated=None,
               downloaded=None, output_path=None, error=None):
        values = {"updated_at": self._now()}
        for key, value in (("status", status), ("title", title),
                           ("estimated_bytes", estimated), ("downloaded_bytes", downloaded),
                           ("output_path", output_path), ("error", error)):
            if value is not None:
                values[key] = value
        assignments = ",".join(f"{key}=?" for key in values)
        with self._connect() as db:
            db.execute(f"UPDATE downloads SET {assignments} WHERE id=?", (*values.values(), task_id))

    def recent(self, limit=500):
        with self._connect() as db:
            return db.execute("SELECT * FROM downloads ORDER BY created_at DESC LIMIT ?", (limit,)).fetchall()

    def get(self, task_id: str):
        with self._connect() as db:
            return db.execute("SELECT * FROM downloads WHERE id=?", (task_id,)).fetchone()

    def clear_older_than(self, days=90):
        cutoff = datetime.now().astimezone().timestamp() - days * 86400
        cutoff_iso = datetime.fromtimestamp(cutoff).isoformat(timespec="seconds")
        with self._connect() as db:
            cursor = db.execute("DELETE FROM downloads WHERE created_at < ?", (cutoff_iso,))
            return cursor.rowcount
