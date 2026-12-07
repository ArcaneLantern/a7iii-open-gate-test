@echo off
rem SPDX-License-Identifier: GPL-3.0-only. Copyright (C) 2026 Arcane Lantern <https://github.com/ArcaneLantern>
title A7 III open gate kit m3kit2_v17 - PMHOME check
setlocal
cd /d "%~dp0"
echo ============================================================
echo A7 III open gate kit (m3kit2_v17): PMHOME check
echo ============================================================
echo A7 III open gate test kit m3kit2_v17 (build eb7f5dfdf52400132f1dfae7bf3b5713) - Copyright (C) 2026 Arcane Lantern, https://github.com/ArcaneLantern
echo GPL-3.0-only with additional terms (see NOTICE). No warranty: patching a camera is at your own risk.
set "script=tools\camera_tests\K1_readonly\pmhome_check.py"
if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" -I -B "%script%"
) else (
  where.exe py.exe >nul 2>&1
  if errorlevel 1 (
    python.exe -I -B "%script%"
  ) else (
    py.exe -3 -I -B "%script%"
  )
)
set "result=%errorlevel%"
pause
exit /b %result%
