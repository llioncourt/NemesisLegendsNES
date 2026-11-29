@echo off
setlocal
"%~dp0vendor\python\python.exe" -X utf8 "%~dp0tools\pipeline.py" %*
exit /b %ERRORLEVEL%
