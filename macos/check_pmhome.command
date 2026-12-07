#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-only. Copyright (C) 2026 Arcane Lantern <https://github.com/ArcaneLantern>
cd "$(dirname "$0")" || exit 1
printf '\033]0;A7 III open gate kit m3kit2_v17 - PMHOME check\007'
echo "============================================================"
echo "A7 III open gate kit (m3kit2_v17): PMHOME check"
echo "============================================================"
echo "A7 III open gate test kit m3kit2_v17 (build eb7f5dfdf52400132f1dfae7bf3b5713) - Copyright (C) 2026 Arcane Lantern, https://github.com/ArcaneLantern"
echo "GPL-3.0-only with additional terms (see NOTICE). No warranty: patching a camera is at your own risk."
py=python3
if [ -x ".venv/bin/python" ]; then py=".venv/bin/python"; fi
"$py" -I -B "../windows/tools/camera_tests/K1_readonly/pmhome_check.py"
result=$?
if [ -t 0 ]; then read -r -p "Press Return to close. "; fi
exit "$result"
