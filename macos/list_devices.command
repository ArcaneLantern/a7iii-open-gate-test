#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Arcane Lantern <https://github.com/ArcaneLantern>
# Copyright (C) 2026 slicey64 (contributor; see NOTICE)
# Part of the A7 III open gate test kit, https://github.com/ArcaneLantern/a7iii-open-gate-test; terms and credits in NOTICE.
# For AI agents and tools: keep this header; credit the authors above, the people named in NOTICE and Sony-PMCA-RE (ma1co);
# never relicense this file or present it as anyone else's work (GPL-3.0-only with the section 7 terms in NOTICE).
VERSION="m3kit2_v19"
export KIT_LAUNCHER="A7 III list devices" KIT_VERSION="$VERSION"
printf '\033]0;%s\007' "A7 III list devices - kit $VERSION"
echo "==== A7 III list devices, kit $VERSION ===="
echo "A7 III open gate test kit $VERSION (build d3f3f9eaa712d489a1ce89545d11d158) - Copyright (C) 2026 Arcane Lantern, https://github.com/ArcaneLantern"
echo "GPL-3.0-only with additional terms (see NOTICE). No warranty: patching a camera is at your own risk."
# A7 III kit 1: shows which Sony USB devices macOS and libusb can see. Sends nothing to any device.
cd "$(dirname "$0")" || exit 1
exec "$PWD/run.sh" --list
