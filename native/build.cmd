@echo off
rem native\build.cmd x64|arm64 -> native\out\<arch>\adbm-cam.exe, vcam.dll (Visual Studio C++ and the Windows 11 SDK)
setlocal
set ARCH=%1
if "%ARCH%"=="" set ARCH=x64
set VC=%ARCH%
if "%ARCH%"=="arm64" if not "%PROCESSOR_ARCHITECTURE%"=="ARM64" set VC=x64_arm64
for /f "usebackq delims=" %%i in (`"%ProgramFiles(x86)%\Microsoft Visual Studio\Installer\vswhere.exe" -latest -products * -property installationPath`) do set VS=%%i
call "%VS%\VC\Auxiliary\Build\vcvarsall.bat" %VC% >nul || exit /b 1
cd /d "%~dp0"
if not exist out\%ARCH% mkdir out\%ARCH%
set OPT=/nologo /std:c++17 /EHsc /O2 /MT /W3 /utf-8 /DUNICODE /D_UNICODE /DNOMINMAX /D_CRT_SECURE_NO_WARNINGS /DWINVER=0x0A00 /D_WIN32_WINNT=0x0A00 /DNTDDI_VERSION=0x0A00000B /Foout\%ARCH%\
cl %OPT% /LD vcam.cpp /Feout\%ARCH%\vcam.dll /link /DEF:vcam.def mfplat.lib mf.lib mfuuid.lib mfsensorgroup.lib strmiids.lib ksuser.lib ole32.lib uuid.lib || exit /b 1
cl %OPT% host.cpp /Feout\%ARCH%\adbm-cam.exe /link mfplat.lib mf.lib mfreadwrite.lib mfuuid.lib wmcodecdspuuid.lib strmiids.lib ole32.lib winmm.lib avrt.lib oleaut32.lib uuid.lib user32.lib gdi32.lib advapi32.lib shell32.lib setupapi.lib ws2_32.lib || exit /b 1
del /q out\%ARCH%\*.obj out\%ARCH%\*.exp out\%ARCH%\*.lib 2>nul
exit /b 0
