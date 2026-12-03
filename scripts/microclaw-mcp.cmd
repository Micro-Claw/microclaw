@echo off
setlocal EnableExtensions DisableDelayedExpansion
cd /d "%~dp0" 2>nul || goto :bad_home

rem Count physical lines without expanding any selector contents as commands.
set "MC_LINES=0"
for /f "tokens=1 delims=:" %%I in ('findstr /n /r "^" active-slot.txt 2^>nul') do set /a MC_LINES+=1 >nul
if not "%MC_LINES%"=="1" goto :bad_slot
findstr /x /l /c:"a" active-slot.txt >nul 2>&1 && goto :slot_a
findstr /x /l /c:"b" active-slot.txt >nul 2>&1 || goto :bad_slot
set "MC_SLOT=b"
goto :launch

:slot_a
set "MC_SLOT=a"

:launch
if not exist "env-%MC_SLOT%\Scripts\microclaw.exe" goto :missing_exe
"env-%MC_SLOT%\Scripts\microclaw.exe" mcp
exit /b %ERRORLEVEL%

:bad_home
echo MicroClaw MCP could not open its installation folder. 1>&2
exit /b 1

:bad_slot
echo MicroClaw MCP could not read a valid a or b from active-slot.txt. 1>&2
exit /b 1

:missing_exe
echo MicroClaw MCP could not find env-%MC_SLOT%\Scripts\microclaw.exe. 1>&2
exit /b 1
