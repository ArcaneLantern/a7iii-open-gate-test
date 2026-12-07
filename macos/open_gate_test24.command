#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-only. Copyright (C) 2026 Arcane Lantern <https://github.com/ArcaneLantern>
# A7 III (firmware 4.04) kit 2 m3kit2_v17, step test24: TEST 24 (v17): the full-frame open gate squeezed into 3840 x 2160 (the same bytes as test 21; the dump names test 21). It also sets no-restart and the front-end log itself. Is the picture taller, and does it keep moving?
# Changes the camera's RAM until a restart, a battery pull or open_gate_putback.command. Stretch the clip vertically by 1.185 to see it right.
# Camera: USB Connection = Mass Storage, dial on a stills mode (P/A/S/M), connected. See K2_TEST.md.
cd "$(dirname "$0")" || exit 1
printf '\033]0;A7 III open gate kit 2 m3kit2_v17 - test 24\007'
echo "============================================================"
echo "A7 III open gate kit 2 (m3kit2_v17), step test24"
echo "============================================================"
echo "A7 III open gate test kit m3kit2_v17 (build eb7f5dfdf52400132f1dfae7bf3b5713) - Copyright (C) 2026 Arcane Lantern, https://github.com/ArcaneLantern"
echo "GPL-3.0-only with additional terms (see NOTICE). No warranty: patching a camera is at your own risk."
read -r -p "Firmware version shown in the camera's menu (Setup, Version), e.g. 4.04: " FWV
echo "The results go to windows/camera_private (newest M3K2 folder ending in _test24). Zip that folder and send it back."
M3_SCRIPT=K2_open_gate/m3og.py exec /bin/bash "$PWD/run.sh" test24 --go --firmware-shown "$FWV" "$@"
