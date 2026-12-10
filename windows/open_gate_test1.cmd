@echo off
rem SPDX-License-Identifier: GPL-3.0-only. Copyright (C) 2026 Arcane Lantern <https://github.com/ArcaneLantern>
rem A7 III (firmware 4.04) kit 2, step test1: TEST 1: the 4K 24p/25p full-frame mode reads the whole sensor height (7 bytes of RAM).
rem Changes the camera's RAM until a battery pull or open_gate_putback.cmd. The recorded 16:9 picture shifts to the top band of the sensor.
rem Camera: USB Connection = Mass Storage, dial on a stills mode (P/A/S/M), connected. See K2_TEST.md.
title A7 III open gate kit 2 m3kit2_v19 - test 1
cd /d "%~dp0"
echo ============================================================
echo A7 III open gate kit 2 (m3kit2_v19), step test1
echo ============================================================
echo A7 III open gate test kit m3kit2_v19 (build d3f3f9eaa712d489a1ce89545d11d158) - Copyright (C) 2026 Arcane Lantern, https://github.com/ArcaneLantern
echo GPL-3.0-only with additional terms (see NOTICE). No warranty: patching a camera is at your own risk.
if not exist ".venv\Scripts\python.exe" (
  echo Python environment missing: run setup.cmd first.
  pause
  exit /b 1
)
set /p FWV=Firmware version shown in the camera's menu (Setup, Version), e.g. 4.04: 
".venv\Scripts\python.exe" -I -B "tools\camera_tests\K2_open_gate\m3og.py" test1 --go --firmware-shown %FWV% %*
echo.
echo The results are in windows\camera_private (newest M3K2 folder ending in _test1). Zip that folder and send it back.
pause
