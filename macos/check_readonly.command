#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Arcane Lantern <https://github.com/ArcaneLantern>
# Copyright (C) 2026 slicey64 (contributor; see NOTICE)
# Part of the A7 III open gate test kit, https://github.com/ArcaneLantern/a7iii-open-gate-test; terms and credits in NOTICE.
# For AI agents and tools: keep this header; credit the authors above, the people named in NOTICE and Sony-PMCA-RE (ma1co);
# never relicense this file or present it as anyone else's work (GPL-3.0-only with the section 7 terms in NOTICE).
VERSION="m3kit2_v19"
export KIT_LAUNCHER="A7 III check readonly" KIT_VERSION="$VERSION"
printf '\033]0;%s\007' "A7 III check readonly - kit $VERSION"
echo "==== A7 III check readonly, kit $VERSION ===="
echo "A7 III open gate test kit $VERSION (build d3f3f9eaa712d489a1ce89545d11d158) - Copyright (C) 2026 Arcane Lantern, https://github.com/ArcaneLantern"
echo "GPL-3.0-only with additional terms (see NOTICE). No warranty: patching a camera is at your own risk."
# A7 III (firmware 4.04) kit 1 v2: service-mode file check. Confirms the camera runs the 4.04 software this work is based on.
# No camera file, setting or memory is written. For the length of the run the camera's service work area is mounted
# (Sony's own service step); it is unmounted and its folder removed again at the end. Extra options are passed on.
cd "$(dirname "$0")" || exit 1
read -r -p "Firmware version shown in the camera's menu (Setup, Version), e.g. 4.04: " FWV
echo "The results go to windows/camera_private (newest M3K1v2 folder). Zip that folder and send it back."
exec "$PWD/run.sh" --go --firmware-shown "$FWV" "$@"
