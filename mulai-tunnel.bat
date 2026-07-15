@echo off
cd /d "%~dp0"

if exist "tools\cloudflared.exe" (
    set "CLOUDFLARED=tools\cloudflared.exe"
) else (
    where cloudflared >nul 2>nul
    if errorlevel 1 (
        echo cloudflared belum ditemukan.
        echo Pasang cloudflared dari halaman resmi Cloudflare, lalu coba lagi.
        pause
        exit /b 1
    )
    set "CLOUDFLARED=cloudflared"
)

echo Membuat URL publik untuk RuangKirim...
echo Biarkan jendela ini tetap terbuka dan salin URL trycloudflare.com.
"%CLOUDFLARED%" tunnel --url http://localhost:8501
pause
