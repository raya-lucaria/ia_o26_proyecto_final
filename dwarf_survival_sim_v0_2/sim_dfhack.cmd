@echo off
setlocal
REM Convenience adapter to the Python simulator, NOT the actual DFHack executable.
REM Runs Python 3.13 using the Windows launcher; edit if your team uses another version.
py -3.13 "%~dp0dfhack_run.py" %*
exit /b %ERRORLEVEL%
