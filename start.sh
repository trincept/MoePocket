#!/bin/sh
set -eu
cd "$(dirname "$0")"
python3 moe.py --check
if systemctl --user is-active --quiet APPLaunch.service; then
    trap 'systemctl --user start APPLaunch.service' EXIT
    systemctl --user stop APPLaunch.service
fi
python3 moe.py "$@"
