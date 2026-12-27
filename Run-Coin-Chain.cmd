@echo off
cd /d "%~dp0"
echo NTE Dungeon Test - start at the stage entrance - repeat normal rewards at 40 each until below 40, no refills. F8 stops.
python -I tests\live_daily.py --chain-normal
if errorlevel 1 pause
