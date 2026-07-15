"""Pengujian lapisan penyimpanan tanpa menjalankan tampilan Streamlit."""

from __future__ import annotations

import unittest
from pathlib import Path
from uuid import uuid4

from database import ChatRepository, ChatStorageError


class ChatRepositoryTest(unittest.TestCase):
    def setUp(self) -> None:
        test_temp_root = Path(__file__).resolve().parent / ".tmp"
        test_temp_root.mkdir(parents=True, exist_ok=True)
        self.test_id = uuid4().hex
        self.upload_dir = test_temp_root / f"uploads-{self.test_id}"
        self.db_path = test_temp_root / f"{self.test_id}.db"
        self.repository = ChatRepository(
            db_path=self.db_path,
            upload_dir=self.upload_dir,
        )
        self.repository.initialize()

    def tearDown(self) -> None:
        if self.upload_dir.exists():
            for file_path in self.upload_dir.iterdir():
                file_path.unlink(missing_ok=True)
            self.upload_dir.rmdir()
        self.db_path.unlink(missing_ok=True)
        self.db_path.with_name(f"{self.db_path.name}-shm").unlink(missing_ok=True)
        self.db_path.with_name(f"{self.db_path.name}-wal").unlink(missing_ok=True)

    def test_text_message_is_shared_in_history(self) -> None:
        message_id = self.repository.add_text_message("Ata", "Halo!")
        messages = self.repository.list_messages()

        self.assertEqual(messages[0]["id"], message_id)
        self.assertEqual(messages[0]["sender"], "Ata")
        self.assertEqual(messages[0]["content"], "Halo!")
        self.assertEqual(messages[0]["message_type"], "text")

    def test_file_is_saved_with_safe_unique_name(self) -> None:
        self.repository.add_file_message(
            sender="Budi",
            file_name="../../contoh.txt",
            mime_type="text/plain",
            file_data=b"isi file",
        )
        message = self.repository.list_messages()[0]
        stored_path = self.repository.get_file_path(message["stored_name"])

        self.assertEqual(message["file_name"], "contoh.txt")
        self.assertEqual(stored_path.read_bytes(), b"isi file")
        self.assertEqual(stored_path.parent, self.repository.upload_dir.resolve())

    def test_empty_message_is_rejected(self) -> None:
        with self.assertRaises(ChatStorageError):
            self.repository.add_text_message("Ata", "   ")

    def test_limit_returns_the_latest_messages_in_order(self) -> None:
        for index in range(4):
            self.repository.add_text_message("Ata", f"Pesan {index}")

        messages = self.repository.list_messages(limit=2)
        self.assertEqual([item["content"] for item in messages], ["Pesan 2", "Pesan 3"])


if __name__ == "__main__":
    unittest.main()
