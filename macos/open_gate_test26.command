#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-only. Copyright (C) 2026 Arcane Lantern <https://github.com/ArcaneLantern>
# A7 III (firmware 4.04) kit 2 m3kit2_v17, step test26: TEST 26 (v17): the 1.185x crop open gate recorded at 3840 x 2560. Also the camera core's post-scaler, the output size, the recorder library and the memory manager's frame table (kernel RAM). Battery out first, power on, dial on a stills mode, run this BEFORE switching to movie.
# Changes the camera's RAM until a restart, a battery pull or open_gate_putback.command. The file should play at the right shape as it is (3840 x 2560).
# Camera: USB Connection = Mass Storage, dial on a stills mode (P/A/S/M), connected. See K2_TEST.md.
cd "$(dirname "$0")" || exit 1
printf '\033]0;A7 III open gate kit 2 m3kit2_v17 - test 26\007'
echo "============================================================"
echo "A7 III open gate kit 2 (m3kit2_v17), step test26"
echo "============================================================"
echo "A7 III open gate test kit m3kit2_v17 (build eb7f5dfdf52400132f1dfae7bf3b5713) - Copyright (C) 2026 Arcane Lantern, https://github.com/ArcaneLantern"
echo "GPL-3.0-only with additional terms (see NOTICE). No warranty: patching a camera is at your own risk."
echo "Before this step: battery out for ten seconds, battery in, power on, dial on a stills mode."
echo "Do not switch to movie before this step. It writes the memory manager table in kernel RAM too."
echo
read -r -p "Firmware version shown in the camera's menu (Setup, Version), e.g. 4.04: " FWV
echo "The results go to windows/camera_private (newest M3K2 folder ending in _test26). Zip that folder and send it back."
M3_SCRIPT=K2_open_gate/m3og.py exec /bin/bash "$PWD/run.sh" test26 --go --firmware-shown "$FWV" "$@"
