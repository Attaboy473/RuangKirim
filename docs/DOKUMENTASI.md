# Draft Dokumentasi RuangKirim

## 1. Judul dan Deskripsi

**Judul:** RuangKirim — Aplikasi Chat dan Transfer File Berbasis Client-Server

RuangKirim adalah aplikasi web sederhana yang memungkinkan beberapa pengguna bertukar pesan dan file melalui jaringan. Pengguna membuka aplikasi melalui browser sebagai client. Server Streamlit menerima permintaan, mengolah pesan atau file, menyimpan data, lalu mengirimkan hasilnya kembali kepada semua client.

## 2. Arsitektur Sistem

```text
Browser Client A ─┐
                  ├─ HTTPS ─> Cloudflare Tunnel ─> HTTP/WebSocket ─> Streamlit Server
Browser Client B ─┘                                              ├─ SQLite (pesan)
                                                                 └─ uploads (file)
```

- **Client:** browser pada laptop atau ponsel pengguna.
- **Server:** aplikasi Python dengan framework Streamlit pada port 8501.
- **Penyimpanan:** SQLite untuk pesan dan metadata; folder `uploads` untuk isi file.
- **Penghubung internet:** Cloudflare Quick Tunnel meneruskan URL publik ke server lokal.

## 3. Alur Komunikasi

```mermaid
sequenceDiagram
    participant A as Client A
    participant T as Cloudflare Tunnel
    participant S as Streamlit Server
    participant D as SQLite dan Uploads
    participant B as Client B

    A->>T: Buka URL dan kirim pesan/file (HTTPS)
    T->>S: Teruskan permintaan ke localhost:8501
    S->>D: Validasi dan simpan data
    D-->>S: Penyimpanan berhasil
    S-->>T: Kirim tampilan terbaru
    T-->>A: Tampilkan status berhasil
    B->>T: Meminta pembaruan pesan
    T->>S: Teruskan permintaan
    S->>D: Ambil riwayat terbaru
    D-->>S: Data pesan/file
    S-->>T: Kirim riwayat terbaru
    T-->>B: Tampilkan pesan/file dari A
```

## 4. Penjelasan Implementasi

- `app.py` menangani antarmuka, identitas pengguna, pengiriman pesan, upload, preview, download, dan tampilan kesalahan.
- `database.py` menangani tabel SQLite, operasi baca/tulis, nama file unik, dan perlindungan path file.
- Riwayat pesan diperbarui dengan polling setiap 2 detik menggunakan fragment Streamlit.
- Setiap operasi database membuka koneksi singkat dengan timeout 10 detik. Mode WAL digunakan agar akses dari beberapa client lebih stabil.
- File dibatasi 10 MB. Nama asli hanya disimpan sebagai metadata, sedangkan file fisik memakai nama acak agar tidak saling menimpa.

## 5. Rencana dan Hasil Pengujian

Isi kolom hasil setelah pengujian dilakukan.

| No. | Skenario | Hasil yang diharapkan | Hasil aktual | Status |
|---:|---|---|---|---|
| 1 | Client A mengirim pesan | Pesan tersimpan dan muncul di A | Belum diuji | - |
| 2 | Client B membuka URL yang sama | Riwayat pesan A terlihat di B | Belum diuji | - |
| 3 | Client B membalas pesan | Balasan muncul pada kedua client | Belum diuji | - |
| 4 | Client A mengunggah file kecil | File tampil dan dapat diunduh B | Belum diuji | - |
| 5 | Client mengunggah gambar/video | Media dapat dipreview setelah upload | Belum diuji | - |
| 6 | Client mengunggah file >10 MB | Aplikasi menolak dan menampilkan kesalahan | Belum diuji | - |
| 7 | Server/tunnel dihentikan | Client tidak dapat terhubung ke server | Belum diuji | - |

## 6. Jawaban Pertanyaan

### Protokol jaringan apa yang digunakan? Mengapa?

Aplikasi menggunakan HTTP/HTTPS yang berjalan di atas TCP. HTTPS digunakan antara browser dan alamat publik Cloudflare karena cocok untuk aplikasi web serta melindungi data selama perjalanan antara client dan Cloudflare. Cloudflare Tunnel meneruskan komunikasi ke server Streamlit lokal. Streamlit juga memakai koneksi WebSocket untuk menjaga komunikasi interaktif dengan browser.

### Bagaimana mekanisme komunikasi client dan server?

Client membuka halaman melalui browser, lalu mengirim input pesan atau file ke server Streamlit. Server memvalidasi data. Pesan dan metadata disimpan ke SQLite, sedangkan isi file disimpan di folder `uploads`. Client mengambil pembaruan secara berkala setiap 2 detik, kemudian server membaca riwayat terbaru dan menampilkannya. File yang diminta client dibaca dari server dan dikirim kembali sebagai data download atau preview.

### Bagaimana aplikasi menangani kesalahan?

Aplikasi memeriksa nama pengguna, menolak pesan kosong atau terlalu panjang, menolak file kosong atau lebih dari 10 MB, dan menampilkan pesan ramah jika database atau file gagal dibaca/ditulis. Koneksi SQLite memiliki timeout dan mode WAL untuk mengurangi kegagalan saat beberapa client mengakses data bersamaan. Kesalahan teknis juga dicatat pada terminal server untuk membantu pemeriksaan.

### Apa kelebihan dan kekurangannya?

Kelebihannya adalah struktur sederhana, mudah dijalankan, dapat digunakan dari beberapa perangkat, memiliki penyimpanan bersama, dan mendukung berbagai jenis file. Kekurangannya adalah belum memiliki akun dan autentikasi, semua pengguna berada pada satu ruang chat, penyimpanan masih berada di satu laptop, Quick Tunnel bersifat sementara, serta preview video bukan live streaming.

### Bagaimana pengembangan agar lebih aman, cepat, dan andal?

Keamanan dapat ditingkatkan dengan autentikasi, pembatasan jenis file, pemindaian malware, enkripsi data tersimpan, serta Cloudflare Access. Kecepatan dapat ditingkatkan dengan pagination pesan, penyimpanan objek khusus file, dan kompresi media. Keandalan dapat ditingkatkan dengan database server seperti PostgreSQL, backup otomatis, penyimpanan cloud, monitoring, rate limiting, dan deployment pada server yang selalu aktif.

## 7. Kesimpulan

RuangKirim menunjukkan konsep client-server melalui komunikasi beberapa browser dengan satu server Streamlit. Aplikasi berhasil dirancang untuk mengirim dan menerima pesan serta file melalui HTTP/HTTPS, menyimpan data bersama, dan menangani beberapa kondisi kesalahan. Cloudflare Tunnel memungkinkan server lokal diuji dari perangkat lain melalui internet.

## 8. Checklist Screenshot

- Tampilan Client A dan Client B dengan nama berbeda.
- Pesan dari A serta balasan B muncul pada kedua layar.
- File dikirim A, terlihat dan dapat diunduh B.
- Preview gambar atau video kecil.
- Pesan kesalahan untuk file melebihi 10 MB.
- Terminal server yang menampilkan log aktivitas.
- Terminal Cloudflare Tunnel yang menampilkan URL publik.
