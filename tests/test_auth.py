import unittest
from pathlib import Path
from uuid import uuid4

from auth import AuthError, AuthRepository


class AuthRepositoryTests(unittest.TestCase):
    def setUp(self) -> None:
        test_root = Path(__file__).parent / ".tmp"
        test_root.mkdir(parents=True, exist_ok=True)
        self.db_path = test_root / f"auth-{uuid4().hex}.db"
        self.repository = AuthRepository(self.db_path)
        self.repository.initialize()

    def tearDown(self) -> None:
        self.db_path.unlink(missing_ok=True)
        self.db_path.with_name(f"{self.db_path.name}-shm").unlink(missing_ok=True)
        self.db_path.with_name(f"{self.db_path.name}-wal").unlink(missing_ok=True)

    def test_register_verify_and_login(self) -> None:
        otp = self.repository.begin_registration(
            "Ata", "ata@example.com", "rahasia123"
        )
        username = self.repository.verify_otp("ata@example.com", otp)
        user = self.repository.authenticate("Ata", "rahasia123")

        self.assertEqual(username, "Ata")
        self.assertEqual(user["email"], "ata@example.com")

    def test_login_rejected_before_verification(self) -> None:
        self.repository.begin_registration("Ata", "ata@example.com", "rahasia123")
        with self.assertRaises(AuthError):
            self.repository.authenticate("Ata", "rahasia123")

    def test_wrong_otp_is_rejected(self) -> None:
        otp = self.repository.begin_registration(
            "Ata", "ata@example.com", "rahasia123"
        )
        wrong_otp = "000000" if otp != "000000" else "111111"
        with self.assertRaises(AuthError):
            self.repository.verify_otp("ata@example.com", wrong_otp)

    def test_wrong_password_is_rejected(self) -> None:
        otp = self.repository.begin_registration(
            "Ata", "ata@example.com", "rahasia123"
        )
        self.repository.verify_otp("ata@example.com", otp)
        with self.assertRaises(AuthError):
            self.repository.authenticate("Ata", "password-salah")


if __name__ == "__main__":
    unittest.main()
