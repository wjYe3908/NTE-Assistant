@echo off
cd /d "%~dp0"
echo NTE Dungeon Test - exit settlement only - no payments. F8 stops.
python -I tests\live_daily.py --exit-only
if errorlevel 1 pause
