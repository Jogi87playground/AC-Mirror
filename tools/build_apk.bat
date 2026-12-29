@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0.."
if not defined JAVA_HOME (
    for /d %%D in ("%ProgramFiles%\Eclipse Adoptium\jdk-17*" "%ProgramFiles%\Eclipse Adoptium\jdk-21*") do (
        if exist "%%~fD\bin\java.exe" set "JAVA_HOME=%%~fD"
    )
)
if defined JAVA_HOME set "PATH=%JAVA_HOME%\bin;%PATH%"
call gradlew.bat assembleDebug --console=plain
if errorlevel 1 exit /b 1
for %%F in ("app\build\outputs\apk\debug\AC_Mirror_v.*.apk") do echo Gotowe: %%F
endlocal
