#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-only. Copyright (C) 2026 Arcane Lantern <https://github.com/ArcaneLantern>
# A7 III (firmware 4.04) kit 2 m3kit2_v19, step test22: TEST 22 (v17): the 1.185x crop open gate squeezed into 3840 x 2160. Test 20's sensor and front end, the camera core from the crop composite. It also sets no-restart and the front-end log itself. Does the picture keep moving, and is it narrower?
# Changes the camera's RAM until a restart, a battery pull or open_gate_putback.command. Stretch the clip vertically by 1.185 to see it right (3840 x 2560 = 3:2).
# Camera: USB Connection = Mass Storage, dial on a stills mode (P/A/S/M), connected. See K2_TEST.md.
cd "$(dirname "$0")" || exit 1
printf '\033]0;A7 III open gate kit 2 m3kit2_v19 - test 22\007'
echo "============================================================"
echo "A7 III open gate kit 2 (m3kit2_v19), step test22"
echo "============================================================"
echo "A7 III open gate test kit m3kit2_v19 (build d3f3f9eaa712d489a1ce89545d11d158) - Copyright (C) 2026 Arcane Lantern, https://github.com/ArcaneLantern"
echo "GPL-3.0-only with additional terms (see NOTICE). No warranty: patching a camera is at your own risk."
read -r -p "Firmware version shown in the camera's menu (Setup, Version), e.g. 4.04: " FWV
echo "The results go to windows/camera_private (newest M3K2 folder ending in _test22). Zip that folder and send it back."
M3_SCRIPT=K2_open_gate/m3og.py exec /bin/bash "$PWD/run.sh" test22 --go --firmware-shown "$FWV" "$@"
