#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-only. Copyright (C) 2026 Arcane Lantern <https://github.com/ArcaneLantern>
# A7 III (firmware 4.04) kit 2 m3kit2_v18, step test23: TEST 23 (v17): the 1.185x crop open gate recorded at 3456 x 2304 (exact 3:2, no squeeze). Also the encoder's output size and the recorder library's size checks, in RAM. Does it record, and what size is the file?
# Changes the camera's RAM until a restart, a battery pull or open_gate_putback.command. The file should play at the right shape as it is (3456 x 2304).
# Camera: USB Connection = Mass Storage, dial on a stills mode (P/A/S/M), connected. See K2_TEST.md.
cd "$(dirname "$0")" || exit 1
printf '\033]0;A7 III open gate kit 2 m3kit2_v18 - test 23\007'
echo "============================================================"
echo "A7 III open gate kit 2 (m3kit2_v18), step test23"
echo "============================================================"
echo "A7 III open gate test kit m3kit2_v18 (build 28beb75e7edeff1be1a59a990e81b16c) - Copyright (C) 2026 Arcane Lantern, https://github.com/ArcaneLantern"
echo "GPL-3.0-only with additional terms (see NOTICE). No warranty: patching a camera is at your own risk."
read -r -p "Firmware version shown in the camera's menu (Setup, Version), e.g. 4.04: " FWV
echo "The results go to windows/camera_private (newest M3K2 folder ending in _test23). Zip that folder and send it back."
M3_SCRIPT=K2_open_gate/m3og.py exec /bin/bash "$PWD/run.sh" test23 --go --firmware-shown "$FWV" "$@"
