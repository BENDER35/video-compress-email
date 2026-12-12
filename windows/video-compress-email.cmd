@echo off
rem Lanzador Windows para Ver proveedores y límites (delega en el .ps1 de esta carpeta)
setlocal
powershell -ExecutionPolicy Bypass -File "%~dp0video-compress-email.ps1" %*
exit /b %ERRORLEVEL%
