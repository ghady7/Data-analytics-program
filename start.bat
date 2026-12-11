@echo off
cd /d "%~dp0"
echo Starting DataCraft 7-Day Data Analytics Bootcamp...
start "" "http://127.0.0.1:8000"
python run.py
pause
