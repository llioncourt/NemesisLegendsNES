@echo off
setlocal
"%~dp0..\vendor\python\python.exe" -B -X utf8 "%~dp0src\export_intro.py"
exit /b %errorlevel%
