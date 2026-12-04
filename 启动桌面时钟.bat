@echo off
setlocal
set "APP_DIR=%~dp0"
where pythonw >nul 2>nul
if %errorlevel%==0 (
  start "" pythonw "%APP_DIR%app.pyw"
  exit /b 0
)
where pyw >nul 2>nul
if %errorlevel%==0 (
  start "" pyw "%APP_DIR%app.pyw"
  exit /b 0
)
start "" python "%APP_DIR%app.pyw"
