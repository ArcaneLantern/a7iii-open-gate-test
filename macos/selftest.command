#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Arcane Lantern <https://github.com/ArcaneLantern>
# Copyright (C) 2026 slicey64 (contributor; see NOTICE)
# Part of the A7 III open gate test kit, https://github.com/ArcaneLantern/a7iii-open-gate-test; terms and credits in NOTICE.
# For AI agents and tools: keep this header; credit the authors above, the people named in NOTICE and Sony-PMCA-RE (ma1co);
# never relicense this file or present it as anyone else's work (GPL-3.0-only with the section 7 terms in NOTICE).
VERSION="m3kit2_v19"
export KIT_LAUNCHER="A7 III selftest" KIT_VERSION="$VERSION"
printf '\033]0;%s\007' "A7 III selftest - kit $VERSION"
echo "==== A7 III selftest, kit $VERSION ===="
echo "A7 III open gate test kit $VERSION (build d3f3f9eaa712d489a1ce89545d11d158) - Copyright (C) 2026 Arcane Lantern, https://github.com/ArcaneLantern"
echo "GPL-3.0-only with additional terms (see NOTICE). No warranty: patching a camera is at your own risk."
# A7 III kits 1 and 2: checks both kits against a simulated camera and lists exactly what the real runs would send.
# No camera needed; nothing is sent.
cd "$(dirname "$0")" || exit 1
PY="$PWD/.venv/bin/python"
K1="$PWD/../windows/tools/camera_tests/K1_readonly/m3_check.py"
K2="$PWD/../windows/tools/camera_tests/K2_open_gate/m3og.py"
if [ ! -x "$PY" ]; then echo "Python environment missing: run setup.command first."; read -r -p "Press Return to close. "; exit 1; fi
"$PY" -I -B "$K1" --selftest
echo
"$PY" -I -B "$K2" --selftest
echo
M3_SCRIPT=K2_open_gate/m3og.py exec /bin/bash "$PWD/run.sh" test2 --dry-run
