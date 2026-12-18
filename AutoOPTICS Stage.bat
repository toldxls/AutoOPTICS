@echo off
rem AutoOPTICS Stage - Windows launcher.
rem Opens the stage screen (app\index.html, next to this file) in its own
rem Microsoft Edge or Google Chrome window. Nothing is installed and no server
rem is started: the screen is one local page that talks to the board over USB.
setlocal EnableDelayedExpansion

set "PAGE=%~dp0app\index.html"
if not exist "%PAGE%" (
  echo Cannot find app\index.html next to this file.
  echo Keep "AutoOPTICS Stage.bat" in the AutoOPTICS folder.
  pause
  exit /b 1
)

rem Turn the Windows path into a file:/// address.
set "URL=file:///%PAGE:\=/%"
set "URL=!URL: =%%20!"

set "KEY=SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths"
for %%B in (msedge chrome) do (
  reg query "HKLM\%KEY%\%%B.exe" >nul 2>&1 && goto :found_%%B
  reg query "HKCU\%KEY%\%%B.exe" >nul 2>&1 && goto :found_%%B
)
echo The screen needs Microsoft Edge or Google Chrome, and neither was found.
pause
exit /b 1

:found_msedge
start "" msedge --app="!URL!"
exit /b 0

:found_chrome
start "" chrome --app="!URL!"
exit /b 0
