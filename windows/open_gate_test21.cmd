@echo off
rem SPDX-License-Identifier: GPL-3.0-only. Copyright (C) 2026 Arcane Lantern <https://github.com/ArcaneLantern>
rem A7 III (firmware 4.04) kit 2, step test21: TEST 21 (v16): the full height (4036 sensor rows, squeezed 1.185) with every front-end table raised. It also sets no-restart and the front-end log itself. Is the picture taller, and does it keep moving?
rem Changes the camera's RAM until a restart, a battery pull or open_gate_putback.cmd. Test 20: stretch the clip vertically by 1.187 or squeeze it horizontally to see it right. Test 21: stretch vertically by 1.185.
rem Camera: USB Connection = Mass Storage, dial on a stills mode (P/A/S/M), connected. See K2_TEST.md.
title A7 III open gate kit 2 m3kit2_v17 - test 21
cd /d "%~dp0"
echo ============================================================
echo A7 III open gate kit 2 (m3kit2_v17), step test21
echo ============================================================
echo A7 III open gate test kit m3kit2_v17 (build eb7f5dfdf52400132f1dfae7bf3b5713) - Copyright (C) 2026 Arcane Lantern, https://github.com/ArcaneLantern
echo GPL-3.0-only with additional terms (see NOTICE). No warranty: patching a camera is at your own risk.
if not exist ".venv\Scripts\python.exe" (
  echo Python environment missing: run setup.cmd first.
  pause
  exit /b 1
)
set /p FWV=Firmware version shown in the camera's menu (Setup, Version), e.g. 4.04: 
".venv\Scripts\python.exe" -I -B "tools\camera_tests\K2_open_gate\m3og.py" test21 --go --firmware-shown %FWV% %*
echo.
echo The results are in windows\camera_private (newest M3K2 folder ending in _test21). Zip that folder and send it back.
pause
