@echo off
cd /d %~dp0
where python >nul 2>nul
if %errorlevel%==0 (
    python fix_edge_privacy.py --close-edge
) else (
    py -3 fix_edge_privacy.py --close-edge
)
pause
