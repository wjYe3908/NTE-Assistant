@echo off
cd /d "%~dp0"
echo NTE Daily Test - one normal reward, max 40 points. F8 stops.
python -I tests\live_daily.py --one-normal
if errorlevel 1 pause
