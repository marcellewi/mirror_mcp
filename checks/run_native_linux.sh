#!/bin/sh
# Run only on a dedicated Linux test runner with its normal Chromium sandbox.
set -eu
cd "$(dirname "$0")/.."
exec xvfb-run -a dbus-run-session -- env MIRROR_ISOLATED_DISPLAY=1 ACCESSIBILITY_ENABLED=1 \
    "${MIRROR_CHECK_PYTHON:-python3}" checks/browser_flow.py --automated-native-menu
