# RuangKirim

RuangKirim adalah aplikasi pemrograman jaringan sederhana untuk chat dan transfer file antarperangkat. Browser bertindak sebagai **client**, sedangkan aplikasi Streamlit bertindak sebagai **server**. Pesan disimpan di SQLite dan file disimpan pada folder `uploads` di server.

## Fitur

- Dua atau lebih pengguna dapat berkirim pesan melalui browser berbeda.
- Riwayat pesan bersama diperbarui otomatis setiap 2 detik.
- Upload dan download file dengan batas 10 MB.
- Preview otomatis untuk gambar, audio, dan video yang telah diunggah.
- Penyimpanan pesan dan metadata file menggunakan SQLite.
- Validasi nama, pesan kosong, ukuran file, serta penanganan kesalahan penyimpanan.
- Log aktivitas di terminal untuk membantu dokumentasi pengujian.

> Preview video bukan live streaming. Video diunggah ke server terlebih dahulu, lalu diputar oleh client.

## Struktur

```text
chat-file-transfer/
├── app.py                    # Server dan tampilan Streamlit
├── database.py               # Penyimpanan SQLite dan file
├── requirements.txt          # Dependensi Python
├── data/                     # Database dibuat otomatis
├── uploads/                  # File kiriman pengguna
├── screenshots/              # Tempat menyimpan bukti pengujian
├── tests/test_database.py    # Tes otomatis penyimpanan
└── docs/DOKUMENTASI.md       # Draft isi laporan tugas
```

## Menjalankan di Windows

Karena dependensi sudah dipasang pada folder kerja ini, cara termudah adalah klik dua kali `mulai-aplikasi.bat`. Biarkan jendela terminal tetap terbuka.

Jika proyek dipindahkan ke komputer lain, buka PowerShell pada folder proyek, lalu jalankan:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Jika perintah `py` tidak tersedia, ganti dengan `python`.

Buka alamat lokal yang tampil, biasanya `http://localhost:8501`.

## Membuka akses internet dengan Cloudflare Tunnel

Pastikan `cloudflared` sudah terpasang. Biarkan Streamlit tetap berjalan, lalu klik dua kali `mulai-tunnel.bat`. Alternatifnya, buka jendela PowerShell kedua dan jalankan:

```powershell
cloudflared tunnel --url http://localhost:8501
```

Salin URL acak dengan akhiran `trycloudflare.com`, lalu buka melalui dua perangkat atau browser berbeda. URL Quick Tunnel berubah setiap kali tunnel dijalankan ulang dan hanya ditujukan untuk pengujian.

## Pengujian otomatis

Dari folder proyek:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

## Pengujian tugas

1. Jalankan Streamlit dan Cloudflare Tunnel.
2. Buka URL publik di perangkat A, masuk dengan nama `Pengguna A`.
3. Buka URL yang sama di perangkat B, masuk dengan nama `Pengguna B`.
4. Kirim pesan A ke B, lalu kirim balasan dari B.
5. Unggah file dari A dan unduh file tersebut dari B.
6. Unggah gambar atau video kecil untuk menunjukkan preview media.
7. Coba unggah file lebih dari 10 MB untuk menunjukkan error handling.
8. Ambil screenshot kedua client, terminal Streamlit, dan terminal Cloudflare Tunnel.

Jangan gunakan data pribadi atau rahasia karena alamat Quick Tunnel dapat diakses publik selama server dan tunnel masih berjalan.
