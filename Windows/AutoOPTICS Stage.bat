@echo off
rem AutoOPTICS Stage - Windows launcher.
rem Opens the stage screen (app\index.html, next to this file in a download,
rem one folder up in a copy of the repository) in its own
rem Microsoft Edge or Google Chrome window. Nothing is installed and no server
rem is started: the screen is one local page that talks to the board over USB.

rem The path is read while "!" is still an ordinary character, so a folder
rem with an exclamation mark in its name works.
setlocal DisableDelayedExpansion
set "PAGE=%~dp0app\index.html"
if not exist "%PAGE%" for %%I in ("%~dp0..\app\index.html") do set "PAGE=%%~fI"
if not exist "%PAGE%" goto :no_page

rem Turn the Windows path into a file:/// address. From here on values are
rem read with !NAME!, which leaves their contents alone. Percent signs are
rem encoded first, so the codes added after them are not encoded twice.
setlocal EnableDelayedExpansion
set "URL=!PAGE:\=/!"
set "URL=!URL:%%=%%25!"
set "URL=!URL:#=%%23!"
set "URL=!URL: =%%20!"
set "URL=file:///!URL!"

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

:no_page
echo Cannot find the screen: the "app" folder that belongs next to this file.
echo.
echo The usual cause is opening this file from inside the downloaded zip.
echo Right-click the zip, choose "Extract All", then open the extracted
echo "AutoOPTICS Stage" folder and start this file from its "Windows" folder.
echo.
echo Otherwise, keep "AutoOPTICS Stage.bat" in the same folder as "app".
pause
exit /b 1
