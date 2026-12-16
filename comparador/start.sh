#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
test -s media/reference.mp4
test -s data/targets.json || python3 -B app/prepare.py
unit=engrenagens-review.service
if systemctl --user is-active --quiet "$unit"; then
    systemctl --user restart "$unit"
else
    systemd-run --user --unit="$unit" --collect --quiet --property=Restart=on-failure \
        --working-directory="$PWD" /usr/bin/python3 -B app/server.py --host 192.168.15.12 --port 8794
fi
