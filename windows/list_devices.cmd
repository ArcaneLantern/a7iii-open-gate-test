@echo off
rem SPDX-License-Identifier: GPL-3.0-only. Copyright (C) 2026 Arcane Lantern <https://github.com/ArcaneLantern>
rem A7 III kit 1: shows which Sony USB devices Windows and libusb can see (to check the Zadig step). Sends nothing to any device.
title A7 III open gate kit m3kit2_v17 - list devices
cd /d "%~dp0"
echo ============================================================
echo A7 III open gate kit (m3kit2_v17): list devices
echo ============================================================
echo A7 III open gate test kit m3kit2_v17 (build eb7f5dfdf52400132f1dfae7bf3b5713) - Copyright (C) 2026 Arcane Lantern, https://github.com/ArcaneLantern
echo GPL-3.0-only with additional terms (see NOTICE). No warranty: patching a camera is at your own risk.
if not exist ".venv\Scripts\python.exe" (
  echo Python environment missing: run setup.cmd first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -I -B "tools\camera_tests\K1_readonly\m3_check.py" --list
pause
