"""Antarmuka web untuk aplikasi chat dan transfer file sederhana."""

from __future__ import annotations

import logging
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import streamlit as st

from auth import AuthError, AuthRepository, send_otp_email
from database import ChatRepository, ChatStorageError


APP_NAME = "RuangKirim"
MAX_FILE_SIZE = 10 * 1024 * 1024  # 10 MB
MESSAGE_LIMIT = 50
WIB = ZoneInfo("Asia/Jakarta")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)
logger = logging.getLogger(__name__)

st.set_page_config(
    page_title=APP_NAME,
    page_icon="💬",
    layout="centered",
)

st.markdown(
    """
    <style>
        .stApp { background: #f6f7fb; }
        .block-container { max-width: 860px; padding-top: 2rem; }
        [data-testid="stChatMessage"] {
            background: white;
            border: 1px solid #e6e8ef;
            border-radius: 16px;
            padding: 0.35rem 0.8rem;
            margin-bottom: 0.65rem;
        }
        [data-testid="stSidebar"] { background: #ffffff; }
        .app-subtitle { color: #667085; margin-top: -0.7rem; }
    </style>
    """,
    unsafe_allow_html=True,
)


def clean_username(value: str) -> str:
    """Rapikan nama dan batasi panjangnya agar aman ditampilkan."""

    return " ".join(value.strip().split())[:30]


def format_size(size: int | None) -> str:
    """Ubah ukuran byte menjadi teks yang mudah dibaca."""

    value = float(size or 0)
    for unit in ("B", "KB", "MB"):
        if value < 1024 or unit == "MB":
            return f"{value:.0f} {unit}" if unit == "B" else f"{value:.1f} {unit}"
        value /= 1024
    return f"{value:.1f} MB"


def format_time(value: str) -> str:
    """Tampilkan waktu database UTC sebagai waktu Indonesia Barat."""

    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return parsed.astimezone(WIB).strftime("%d/%m/%Y %H:%M WIB")
    except (TypeError, ValueError):
        return value


def render_attachment(repository: ChatRepository, message: dict) -> None:
    """Tampilkan informasi, preview media, dan tombol unduh."""

    file_name = message.get("file_name") or "file"
    mime_type = message.get("mime_type") or "application/octet-stream"
    st.write(f"📎 **{file_name}** · {format_size(message.get('file_size'))}")

    try:
        file_path = repository.get_file_path(message.get("stored_name") or "")
        if not file_path.is_file():
            st.warning("File tidak ditemukan di server.")
            return

        if mime_type.startswith("image/"):
            st.image(str(file_path), caption=file_name)
        elif mime_type.startswith("video/"):
            st.video(str(file_path))
        elif mime_type.startswith("audio/"):
            st.audio(str(file_path))

        # Streamlit memerlukan data file saat membuat tombol unduh.
        file_data = file_path.read_bytes()
        st.download_button(
            label="Unduh file",
            data=file_data,
            file_name=file_name,
            mime=mime_type,
            key=f"download-{message['id']}",
        )
    except (OSError, ChatStorageError) as exc:
        logger.exception("Gagal membaca lampiran: %s", exc)
        st.error("File tidak dapat dibaca. Silakan coba lagi.")


def render_message(repository: ChatRepository, message: dict, username: str) -> None:
    """Tampilkan satu gelembung pesan."""

    is_mine = message["sender"] == username
    avatar = "🙂" if is_mine else "👤"
    role = "user" if is_mine else "assistant"

    with st.chat_message(role, avatar=avatar):
        st.caption(f"{message['sender']} · {format_time(message['created_at'])}")
        if message["message_type"] == "text":
            st.write(message.get("content") or "")
        else:
            render_attachment(repository, message)


repository = ChatRepository()
auth_repository = AuthRepository()
try:
    repository.initialize()
    auth_repository.initialize()
except (ChatStorageError, AuthError) as exc:
    logger.exception("Penyimpanan gagal disiapkan: %s", exc)
    st.error("Server gagal menyiapkan penyimpanan. Periksa izin folder aplikasi.")
    st.stop()

if "auth_user" not in st.session_state:
    st.session_state.auth_user = None
if "pending_email" not in st.session_state:
    st.session_state.pending_email = ""
if "upload_key" not in st.session_state:
    st.session_state.upload_key = 0

st.title("💬 RuangKirim")
st.markdown(
    '<p class="app-subtitle">Chat dan berbagi file sederhana antarperangkat.</p>',
    unsafe_allow_html=True,
)

def gmail_credentials() -> tuple[str, str]:
    """Ambil rahasia Gmail tanpa menaruhnya di source code."""

    try:
        gmail = st.secrets["gmail"]
        return str(gmail["sender_email"]), str(gmail["app_password"])
    except (FileNotFoundError, KeyError, TypeError):
        return "", ""


if not st.session_state.auth_user:
    st.info("Silakan login. Pengguna baru harus mendaftar dan memverifikasi email.")
    login_tab, register_tab, otp_tab = st.tabs(["Login", "Register", "Verifikasi OTP"])

    with login_tab:
        with st.form("login_form"):
            login_identifier = st.text_input("Username atau email")
            login_password = st.text_input("Password", type="password")
            login_submit = st.form_submit_button("Login", use_container_width=True)
        if login_submit:
            try:
                user = auth_repository.authenticate(login_identifier, login_password)
                st.session_state.auth_user = user
                logger.info("Login berhasil | pengguna=%s", user["username"])
                st.rerun()
            except AuthError as exc:
                st.error(str(exc))

    with register_tab:
        with st.form("register_form"):
            register_username = st.text_input("Username", max_chars=30)
            register_email = st.text_input("Email")
            register_password = st.text_input("Password", type="password")
            register_confirm = st.text_input("Ulangi password", type="password")
            register_submit = st.form_submit_button("Daftar & kirim OTP", use_container_width=True)
        if register_submit:
            if register_password != register_confirm:
                st.error("Konfirmasi password tidak sama.")
            else:
                sender_email, app_password = gmail_credentials()
                if not sender_email or not app_password:
                    st.error("Konfigurasi Gmail server belum diisi di .streamlit/secrets.toml.")
                else:
                    try:
                        otp = auth_repository.begin_registration(
                            register_username, register_email, register_password
                        )
                        send_otp_email(sender_email, app_password, register_email, otp)
                        st.session_state.pending_email = register_email.strip().lower()
                        st.success("OTP sudah dikirim. Buka tab Verifikasi OTP.")
                    except AuthError as exc:
                        logger.warning("Registrasi/OTP gagal: %s", exc)
                        st.error(str(exc))

    with otp_tab:
        with st.form("otp_form"):
            otp_email = st.text_input("Email pendaftaran", value=st.session_state.pending_email)
            otp_code = st.text_input("Kode OTP 6 digit", max_chars=6)
            otp_submit = st.form_submit_button("Verifikasi email", use_container_width=True)
        if otp_submit:
            try:
                verified_username = auth_repository.verify_otp(otp_email, otp_code)
                st.success(f"Email terverifikasi. Silakan login sebagai {verified_username}.")
            except AuthError as exc:
                st.error(str(exc))

        if st.button("Kirim ulang OTP", use_container_width=True):
            sender_email, app_password = gmail_credentials()
            if not sender_email or not app_password:
                st.error("Konfigurasi Gmail server belum diisi.")
            else:
                try:
                    otp = auth_repository.resend_otp(otp_email)
                    send_otp_email(sender_email, app_password, otp_email, otp)
                    st.success("OTP baru sudah dikirim.")
                except AuthError as exc:
                    st.error(str(exc))

    st.stop()

username = st.session_state.auth_user["username"]

with st.sidebar:
    st.header("Akun")
    st.write(f"**{username}**")
    st.caption(st.session_state.auth_user["email"])
    if st.button("Logout", use_container_width=True):
        st.session_state.auth_user = None
        st.rerun()

    st.divider()
    st.caption("Pesan diperbarui otomatis setiap 2 detik.")
    st.caption("Batas file: 10 MB. Jangan kirim data pribadi melalui URL publik.")

st.success(f"Terhubung sebagai **{username}**", icon="✅")


@st.fragment(run_every="2s")
def message_feed() -> None:
    """Ambil ulang riwayat chat tanpa memuat ulang seluruh halaman."""

    try:
        messages = repository.list_messages(limit=MESSAGE_LIMIT)
    except ChatStorageError as exc:
        logger.exception("Gagal mengambil pesan: %s", exc)
        st.error("Pesan gagal dimuat. Coba beberapa saat lagi.")
        return

    if not messages:
        st.info("Belum ada pesan. Jadilah orang pertama yang mengirim pesan.")
        return

    for message in messages:
        render_message(repository, message, username)


message_feed()

with st.expander("📎 Kirim file"):
    uploaded_file = st.file_uploader(
        "Pilih gambar, video, dokumen, atau file lain",
        key=f"upload-{st.session_state.upload_key}",
        help="Ukuran maksimum 10 MB.",
    )
    send_file = st.button(
        "Kirim file",
        disabled=uploaded_file is None,
        use_container_width=True,
    )

    if send_file and uploaded_file is not None:
        if uploaded_file.size <= 0:
            st.error("File kosong tidak dapat dikirim.")
        elif uploaded_file.size > MAX_FILE_SIZE:
            st.error("File terlalu besar. Ukuran maksimum adalah 10 MB.")
        else:
            try:
                repository.add_file_message(
                    sender=username,
                    file_name=uploaded_file.name,
                    mime_type=uploaded_file.type or "application/octet-stream",
                    file_data=uploaded_file.getvalue(),
                )
                logger.info(
                    "Upload berhasil | pengguna=%s | nama=%s | ukuran=%s",
                    username,
                    Path(uploaded_file.name).name,
                    uploaded_file.size,
                )
                st.session_state.upload_key += 1
                st.rerun()
            except ChatStorageError as exc:
                logger.exception("Upload gagal: %s", exc)
                st.error("File gagal dikirim. Periksa koneksi lalu coba lagi.")

text = st.chat_input("Tulis pesan...")
if text is not None:
    message_text = text.strip()
    if not message_text:
        st.warning("Pesan kosong tidak dapat dikirim.")
    elif len(message_text) > 1000:
        st.warning("Pesan terlalu panjang. Maksimum 1.000 karakter.")
    else:
        try:
            repository.add_text_message(username, message_text)
            logger.info("Pesan diterima | pengguna=%s", username)
            st.rerun()
        except ChatStorageError as exc:
            logger.exception("Pesan gagal disimpan: %s", exc)
            st.error("Pesan gagal dikirim. Periksa koneksi lalu coba lagi.")
