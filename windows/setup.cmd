@echo off
rem SPDX-License-Identifier: GPL-3.0-only. Copyright (C) 2026 Arcane Lantern <https://github.com/ArcaneLantern>
rem Creates windows\.venv with the two packages the launchers need (pyusb, pycryptodomex). Needs Python 3.10 or later (py launcher).
title A7 III open gate kit m3kit2_v18 - setup
cd /d "%~dp0"
echo ============================================================
echo A7 III open gate kit (m3kit2_v18): setup
echo ============================================================
echo A7 III open gate test kit m3kit2_v18 (build 28beb75e7edeff1be1a59a990e81b16c) - Copyright (C) 2026 Arcane Lantern, https://github.com/ArcaneLantern
echo GPL-3.0-only with additional terms (see NOTICE). No warranty: patching a camera is at your own risk.
py -3 -m venv .venv || (echo Python 3 not found: install it from python.org, with the py launcher. & pause & exit /b 1)
".venv\Scripts\python.exe" -m pip install --upgrade pip
".venv\Scripts\python.exe" -m pip install -r requirements.txt
echo.
echo Done. Also needed once: the libusb-win32 driver for the camera (Zadig), see README.md.
pause
