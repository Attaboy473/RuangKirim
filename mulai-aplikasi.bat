@echo off
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo Virtual environment belum tersedia.
    echo Jalankan: py -m venv .venv
    echo Lalu: .venv\Scripts\python.exe -m pip install -r requirements.txt
    pause
    exit /b 1
)

echo Menjalankan RuangKirim di http://localhost:8501
echo Biarkan jendela ini tetap terbuka.
".venv\Scripts\python.exe" -m streamlit run app.py
pause
