@echo off
rem Installs the locked packages into .venv and puts a shortcut on the desktop.
cd /d "%~dp0"
where uv >nul 2>nul || (echo Chybi program uv: https://docs.astral.sh/uv/ & pause & exit /b 1)
uv sync --frozen || (pause & exit /b 1)
powershell -NoProfile -Command "$d=(Get-Location).Path; $s=(New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path ([Environment]::GetFolderPath('Desktop')) 'Book Catalog.lnk')); $s.TargetPath=Join-Path $d '.venv\Scripts\pythonw.exe'; $s.Arguments='book-catalog.pyw'; $s.WorkingDirectory=$d; $s.IconLocation=Join-Path $d 'assets\icon.ico'; $s.Save()" || (pause & exit /b 1)
echo Hotovo. Na plose je zastupce Book Catalog.
