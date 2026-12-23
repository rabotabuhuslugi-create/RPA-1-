@echo off
setlocal
cd /d "%~dp0"
echo Build AktSverkiPostavshikov.erf
echo Close the 1C Designer for this infobase before you continue.
echo.
set "V8="
for /f "delims=" %%D in ('dir /b /ad /o-n "%ProgramFiles%\1cv8\8.3.*" 2^>nul') do if not defined V8 if exist "%ProgramFiles%\1cv8\%%D\bin\1cv8.exe" set "V8=%ProgramFiles%\1cv8\%%D\bin\1cv8.exe"
if not defined V8 set /p "V8=Full path to 1cv8.exe (no quotes): "
echo Platform: %V8%
echo.
set /p "KIND=Infobase type: 1 = folder (file base), 2 = server: "
if "%KIND%"=="2" (
    set "SW=/S"
    set /p "BASE=Server\base, for example srv01\ka: "
) else (
    set "SW=/F"
    set /p "BASE=Infobase folder (no quotes): "
)
set /p "USR=1C user name: "
set /p "PWD1C=1C password (will be visible): "
"%V8%" DESIGNER %SW% "%BASE%" /N "%USR%" /P "%PWD1C%" /DisableStartupDialogs /DisableStartupMessages /LoadExternalDataProcessorOrReportFromFiles "%~dp0src\AktSverkiPostavshikov.xml" "%~dp0AktSverkiPostavshikov.erf" /Out "%~dp0build.log"
if errorlevel 1 goto fail
if not exist "%~dp0AktSverkiPostavshikov.erf" goto fail
echo.
echo DONE: %~dp0AktSverkiPostavshikov.erf
pause
exit /b 0
:fail
echo.
echo FAILED. See build.log
type "%~dp0build.log"
pause
exit /b 1
