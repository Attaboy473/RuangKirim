"""Lapisan penyimpanan SQLite dan file untuk RuangKirim."""

from __future__ import annotations

import sqlite3
import uuid
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator


BASE_DIR = Path(__file__).resolve().parent
DEFAULT_DB_PATH = BASE_DIR / "data" / "chat.db"
DEFAULT_UPLOAD_DIR = BASE_DIR / "uploads"


class ChatStorageError(RuntimeError):
    """Kesalahan penyimpanan yang aman ditampilkan sebagai pesan umum."""


class ChatRepository:
    """Satu pintu untuk membaca dan menulis pesan bersama."""

    def __init__(
        self,
        db_path: Path | str = DEFAULT_DB_PATH,
        upload_dir: Path | str = DEFAULT_UPLOAD_DIR,
    ) -> None:
        self.db_path = Path(db_path)
        self.upload_dir = Path(upload_dir)

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        """Buka koneksi singkat dan selalu tutup setelah operasi selesai."""

        connection = sqlite3.connect(self.db_path, timeout=10)
        connection.row_factory = sqlite3.Row
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def initialize(self) -> None:
        """Buat folder dan tabel bila aplikasi baru pertama kali dijalankan."""

        try:
            self.db_path.parent.mkdir(parents=True, exist_ok=True)
            self.upload_dir.mkdir(parents=True, exist_ok=True)
            with self._connect() as connection:
                connection.execute("PRAGMA journal_mode=WAL")
                connection.execute("PRAGMA busy_timeout=10000")
                connection.execute(
                    """
                    CREATE TABLE IF NOT EXISTS messages (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        sender TEXT NOT NULL,
                        message_type TEXT NOT NULL
                            CHECK (message_type IN ('text', 'file')),
                        content TEXT,
                        file_name TEXT,
                        stored_name TEXT,
                        mime_type TEXT,
                        file_size INTEGER,
                        created_at TEXT NOT NULL DEFAULT
                            (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
                    )
                    """
                )
        except (OSError, sqlite3.Error) as exc:
            raise ChatStorageError("Gagal menyiapkan penyimpanan") from exc

    def add_text_message(self, sender: str, content: str) -> int:
        """Simpan pesan teks dan kembalikan ID-nya."""

        sender = sender.strip()
        content = content.strip()
        if not sender or not content:
            raise ChatStorageError("Pengirim dan pesan wajib diisi")

        try:
            with self._connect() as connection:
                cursor = connection.execute(
                    """
                    INSERT INTO messages (sender, message_type, content)
                    VALUES (?, 'text', ?)
                    """,
                    (sender, content),
                )
                return int(cursor.lastrowid)
        except sqlite3.Error as exc:
            raise ChatStorageError("Gagal menyimpan pesan") from exc

    def add_file_message(
        self,
        sender: str,
        file_name: str,
        mime_type: str,
        file_data: bytes,
    ) -> int:
        """Simpan file memakai nama acak dan catat metadatanya di SQLite."""

        sender = sender.strip()
        safe_name = Path(file_name.replace("\\", "/")).name.strip()
        if not sender or not safe_name or not file_data:
            raise ChatStorageError("Data file tidak lengkap")

        suffix = Path(safe_name).suffix.lower()[:12]
        stored_name = f"{uuid.uuid4().hex}{suffix}"
        final_path = self.upload_dir / stored_name
        temporary_path = self.upload_dir / f".{stored_name}.part"

        try:
            self.upload_dir.mkdir(parents=True, exist_ok=True)
            temporary_path.write_bytes(file_data)
            temporary_path.replace(final_path)

            with self._connect() as connection:
                cursor = connection.execute(
                    """
                    INSERT INTO messages (
                        sender, message_type, file_name, stored_name,
                        mime_type, file_size
                    )
                    VALUES (?, 'file', ?, ?, ?, ?)
                    """,
                    (
                        sender,
                        safe_name,
                        stored_name,
                        mime_type or "application/octet-stream",
                        len(file_data),
                    ),
                )
                return int(cursor.lastrowid)
        except (OSError, sqlite3.Error) as exc:
            temporary_path.unlink(missing_ok=True)
            final_path.unlink(missing_ok=True)
            raise ChatStorageError("Gagal menyimpan file") from exc

    def list_messages(self, limit: int = 50) -> list[dict]:
        """Ambil pesan terbaru dan urutkan dari yang paling lama."""

        safe_limit = max(1, min(int(limit), 200))
        try:
            with self._connect() as connection:
                rows = connection.execute(
                    """
                    SELECT * FROM (
                        SELECT id, sender, message_type, content, file_name,
                               stored_name, mime_type, file_size, created_at
                        FROM messages
                        ORDER BY id DESC
                        LIMIT ?
                    )
                    ORDER BY id ASC
                    """,
                    (safe_limit,),
                ).fetchall()
            return [dict(row) for row in rows]
        except (ValueError, sqlite3.Error) as exc:
            raise ChatStorageError("Gagal mengambil pesan") from exc

    def get_file_path(self, stored_name: str) -> Path:
        """Kembalikan path file dan tolak nama yang mencoba keluar folder."""

        if not stored_name or Path(stored_name).name != stored_name:
            raise ChatStorageError("Nama file penyimpanan tidak valid")

        upload_root = self.upload_dir.resolve()
        candidate = (self.upload_dir / stored_name).resolve()
        if candidate.parent != upload_root:
            raise ChatStorageError("Lokasi file tidak valid")
        return candidate
