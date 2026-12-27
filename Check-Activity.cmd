@echo off
cd /d "%~dp0"
echo NTE Assistant - live activity check only. Press F8 to stop.
python -I tests\live_activity.py --check-activity
if errorlevel 1 pause
