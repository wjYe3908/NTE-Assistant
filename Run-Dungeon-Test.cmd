@echo off
cd /d "%~dp0"
echo NTE Dungeon Test - start at the stage entrance - one normal reward, max 40 points. F8 stops.
python -I tests\live_daily.py --dungeon-only
if errorlevel 1 pause
