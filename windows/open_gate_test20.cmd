@echo off
rem A7 III (firmware 4.04) kit 2, step test20: TEST 20 (v16): the 1.185x crop: the camera's own 1.2x crop mode's widths on the full-frame heights. It also sets no-restart and the front-end log itself. Is the picture narrower, and does it keep moving?
rem Changes the camera's RAM until a restart, a battery pull or open_gate_putback.cmd. Test 20: stretch the clip vertically by 1.187 or squeeze it horizontally to see it right. Test 21: stretch vertically by 1.185.
rem Camera: USB Connection = Mass Storage, dial on a stills mode (P/A/S/M), connected. See K2_TEST.md.
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Python environment missing: run setup.cmd first.
  pause
  exit /b 1
)
set /p FWV=Firmware version shown in the camera's menu (Setup, Version), e.g. 4.04: 
".venv\Scripts\python.exe" -I -B "tools\camera_tests\K2_open_gate\m3og.py" test20 --go --firmware-shown %FWV% %*
echo.
echo The results are in windows\camera_private (newest M3K2 folder ending in _test20). Zip that folder and send it back.
pause
