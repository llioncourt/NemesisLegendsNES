@echo off
setlocal
"%~dp0..\vendor\python\python.exe" -B -X utf8 "%~dp0src\build.py"
exit /b %errorlevel%
