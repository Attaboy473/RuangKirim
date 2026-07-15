"""Registrasi, login, OTP email, dan penyimpanan akun RuangKirim."""

from __future__ import annotations

import hashlib
import hmac
import os
import re
import secrets
import smtplib
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from pathlib import Path
from typing import Iterator

from database import DEFAULT_DB_PATH


OTP_LIFETIME_MINUTES = 5
OTP_RESEND_SECONDS = 60
MAX_OTP_ATTEMPTS = 5
EMAIL_PATTERN = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")


class AuthError(RuntimeError):
    """Kesalahan autentikasi yang aman ditampilkan ke pengguna."""


def normalize_username(value: str) -> str:
    return " ".join(value.strip().split())[:30]


def normalize_email(value: str) -> str:
    return value.strip().lower()[:254]


def validate_registration(username: str, email: str, password: str) -> None:
    if len(username) < 3:
        raise AuthError("Username minimal 3 karakter.")
    if not EMAIL_PATTERN.fullmatch(email):
        raise AuthError("Format email tidak valid.")
    if len(password) < 8:
        raise AuthError("Password minimal 8 karakter.")


def _derive_hash(value: str, salt: bytes, iterations: int) -> bytes:
    return hashlib.pbkdf2_hmac("sha256", value.encode("utf-8"), salt, iterations)


def _password_parts(password: str) -> tuple[bytes, bytes]:
    salt = os.urandom(16)
    return salt, _derive_hash(password, salt, 310_000)


def _otp_parts(otp: str) -> tuple[bytes, bytes]:
    salt = os.urandom(16)
    return salt, _derive_hash(otp, salt, 50_000)


def generate_otp() -> str:
    return f"{secrets.randbelow(1_000_000):06d}"


def send_otp_email(sender_email: str, app_password: str, recipient: str, otp: str) -> None:
    """Kirim OTP melalui SMTP Gmail memakai App Password."""

    sender_email = normalize_email(sender_email)
    app_password = app_password.replace(" ", "").strip()
    if not sender_email or not app_password:
        raise AuthError("Konfigurasi Gmail belum diisi.")

    message = EmailMessage()
    message["Subject"] = "Kode OTP RuangKirim"
    message["From"] = sender_email
    message["To"] = recipient
    message.set_content(
        "Kode OTP RuangKirim kamu adalah:\n\n"
        f"{otp}\n\n"
        f"Kode berlaku selama {OTP_LIFETIME_MINUTES} menit. "
        "Abaikan email ini jika kamu tidak melakukan pendaftaran."
    )

    try:
        with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=20) as smtp:
            smtp.login(sender_email, app_password)
            smtp.send_message(message)
    except (OSError, smtplib.SMTPException) as exc:
        raise AuthError("OTP gagal dikirim. Periksa konfigurasi Gmail dan koneksi internet.") from exc


class AuthRepository:
    def __init__(self, db_path: Path | str = DEFAULT_DB_PATH) -> None:
        self.db_path = Path(db_path)

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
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
        try:
            self.db_path.parent.mkdir(parents=True, exist_ok=True)
            with self._connect() as connection:
                connection.execute("PRAGMA busy_timeout=10000")
                connection.execute(
                    """
                    CREATE TABLE IF NOT EXISTS users (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        username TEXT NOT NULL UNIQUE COLLATE NOCASE,
                        email TEXT NOT NULL UNIQUE COLLATE NOCASE,
                        password_salt BLOB NOT NULL,
                        password_hash BLOB NOT NULL,
                        is_verified INTEGER NOT NULL DEFAULT 0,
                        otp_salt BLOB,
                        otp_hash BLOB,
                        otp_expires_at TEXT,
                        otp_last_sent_at TEXT,
                        otp_attempts INTEGER NOT NULL DEFAULT 0,
                        created_at TEXT NOT NULL DEFAULT
                            (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
                    )
                    """
                )
        except (OSError, sqlite3.Error) as exc:
            raise AuthError("Database akun gagal disiapkan.") from exc

    def begin_registration(self, username: str, email: str, password: str) -> str:
        username = normalize_username(username)
        email = normalize_email(email)
        validate_registration(username, email, password)

        password_salt, password_hash = _password_parts(password)
        otp = generate_otp()
        otp_salt, otp_hash = _otp_parts(otp)
        now = datetime.now(timezone.utc)
        expires_at = now + timedelta(minutes=OTP_LIFETIME_MINUTES)

        try:
            with self._connect() as connection:
                verified_conflict = connection.execute(
                    """
                    SELECT username, email FROM users
                    WHERE is_verified = 1 AND (username = ? COLLATE NOCASE OR email = ? COLLATE NOCASE)
                    """,
                    (username, email),
                ).fetchone()
                if verified_conflict:
                    if verified_conflict["username"].lower() == username.lower():
                        raise AuthError("Username sudah digunakan.")
                    raise AuthError("Email sudah terdaftar.")

                connection.execute(
                    "DELETE FROM users WHERE is_verified = 0 AND (username = ? COLLATE NOCASE OR email = ? COLLATE NOCASE)",
                    (username, email),
                )
                connection.execute(
                    """
                    INSERT INTO users (
                        username, email, password_salt, password_hash,
                        otp_salt, otp_hash, otp_expires_at, otp_last_sent_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        username,
                        email,
                        password_salt,
                        password_hash,
                        otp_salt,
                        otp_hash,
                        expires_at.isoformat(),
                        now.isoformat(),
                    ),
                )
            return otp
        except AuthError:
            raise
        except sqlite3.Error as exc:
            raise AuthError("Pendaftaran gagal disimpan.") from exc

    def resend_otp(self, email: str) -> str:
        email = normalize_email(email)
        now = datetime.now(timezone.utc)
        try:
            with self._connect() as connection:
                user = connection.execute(
                    "SELECT * FROM users WHERE email = ? COLLATE NOCASE",
                    (email,),
                ).fetchone()
                if not user or user["is_verified"]:
                    raise AuthError("Pendaftaran yang menunggu verifikasi tidak ditemukan.")

                last_sent = datetime.fromisoformat(user["otp_last_sent_at"])
                elapsed = (now - last_sent).total_seconds()
                if elapsed < OTP_RESEND_SECONDS:
                    wait = int(OTP_RESEND_SECONDS - elapsed) + 1
                    raise AuthError(f"Tunggu {wait} detik sebelum mengirim ulang OTP.")

                otp = generate_otp()
                otp_salt, otp_hash = _otp_parts(otp)
                expires_at = now + timedelta(minutes=OTP_LIFETIME_MINUTES)
                connection.execute(
                    """
                    UPDATE users SET otp_salt = ?, otp_hash = ?, otp_expires_at = ?,
                        otp_last_sent_at = ?, otp_attempts = 0
                    WHERE id = ?
                    """,
                    (otp_salt, otp_hash, expires_at.isoformat(), now.isoformat(), user["id"]),
                )
            return otp
        except AuthError:
            raise
        except (TypeError, ValueError, sqlite3.Error) as exc:
            raise AuthError("OTP gagal dibuat ulang.") from exc

    def verify_otp(self, email: str, otp: str) -> str:
        email = normalize_email(email)
        otp = otp.strip()
        try:
            invalid_otp = False
            with self._connect() as connection:
                user = connection.execute(
                    "SELECT * FROM users WHERE email = ? COLLATE NOCASE",
                    (email,),
                ).fetchone()
                if not user:
                    raise AuthError("Pendaftaran tidak ditemukan.")
                if user["is_verified"]:
                    return str(user["username"])
                if user["otp_attempts"] >= MAX_OTP_ATTEMPTS:
                    raise AuthError("Terlalu banyak percobaan. Kirim ulang OTP.")

                expires_at = datetime.fromisoformat(user["otp_expires_at"])
                if datetime.now(timezone.utc) > expires_at:
                    raise AuthError("OTP sudah kedaluwarsa. Kirim ulang OTP.")

                expected = _derive_hash(otp, user["otp_salt"], 50_000)
                if not hmac.compare_digest(expected, user["otp_hash"]):
                    connection.execute(
                        "UPDATE users SET otp_attempts = otp_attempts + 1 WHERE id = ?",
                        (user["id"],),
                    )
                    invalid_otp = True
                else:
                    connection.execute(
                        """
                        UPDATE users SET is_verified = 1, otp_salt = NULL, otp_hash = NULL,
                            otp_expires_at = NULL, otp_attempts = 0 WHERE id = ?
                        """,
                        (user["id"],),
                    )
            if invalid_otp:
                raise AuthError("Kode OTP salah.")
            return str(user["username"])
        except AuthError:
            raise
        except (TypeError, ValueError, sqlite3.Error) as exc:
            raise AuthError("Verifikasi OTP gagal.") from exc

    def authenticate(self, identifier: str, password: str) -> dict:
        identifier = identifier.strip()
        try:
            with self._connect() as connection:
                user = connection.execute(
                    """
                    SELECT * FROM users
                    WHERE username = ? COLLATE NOCASE OR email = ? COLLATE NOCASE
                    """,
                    (identifier, normalize_email(identifier)),
                ).fetchone()
            if not user or not user["is_verified"]:
                raise AuthError("Username/email atau password salah.")

            actual = _derive_hash(password, user["password_salt"], 310_000)
            if not hmac.compare_digest(actual, user["password_hash"]):
                raise AuthError("Username/email atau password salah.")
            return {"username": user["username"], "email": user["email"]}
        except AuthError:
            raise
        except sqlite3.Error as exc:
            raise AuthError("Login gagal diproses.") from exc
