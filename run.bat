@echo off
REM Lance le serveur Smart Cold Chain (Windows)
if not exist .venv ( python -m venv .venv )
call .venv\Scripts\activate
pip install -q -r requirements.txt
echo.
echo  Ouvre http://localhost:8000  puis, dans un 2e terminal :  python simulate.py
echo.
uvicorn backend.main:app --host 0.0.0.0 --port 8000
