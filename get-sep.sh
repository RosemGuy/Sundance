#!/bin/bash
# ./get-sep.sh ECID [SEPNONCE] (iPhone6,2: BOARD=n53 ./get-sep.sh ...): makes boot/sep-firmware.img4 (normal) and boot/sep-restore.img4 (restore mode) for Touch ID experiments.
# SENDS THE ECID (the chip's unique number) TO APPLE's signing server: the secure coprocessor only starts firmware signed for this very chip.
# iOS 10.3.3 (14G60) OTA is the version Apple still signs for the 5s. SEPNONCE: the SEP's current nonce in hex, needed for restore mode.
set -euo pipefail; cd "$(dirname "$0")"; K=${KIT:-$HOME/Legacy-iOS-Kit}; B=$K/bin/linux/x86_64; N=${BOARD:-n51}; case $N in n51) D6=iPhone6,1;; n53) D6=iPhone6,2;; *) echo "BOARD is n51 or n53"; exit 1;; esac; F=$K/saved/$D6; [ $# -ge 1 ] || { sed -n 2,4p "$0"; exit 1; }
[ -s "$F/14G60.plist" ] && [ -s "$F/sep-firmware.$N.RELEASE-14G60.im4p" ] || { echo "Legacy iOS Kit has not downloaded the 10.3.3 files for $D6 yet"; exit 1; }
D=$(mktemp -d); trap 'rm -rf "$D"' EXIT; umask 077
"$B/tsschecker" -d $D6 -B ${N}ap -e "$1" ${2:+-9 "$2"} -m "$F/14G60.plist" -o -b -s -E --save-path "$D" > "$D/log" || { tail -5 "$D/log"; exit 1; }
"$B/img4tool" -e -s "$D"/*.shsh* -m "$D/im4m" >/dev/null
cp "$F/sep-firmware.$N.RELEASE-14G60.im4p" "$D/sepi"; "$B/img4tool" -n rsep -o "$D/rsep" "$D/sepi" >/dev/null
"$B/img4tool" -c boot/sep-firmware.img4 -m "$D/im4m" -p "$D/sepi" >/dev/null; "$B/img4tool" -c boot/sep-restore.img4 -m "$D/im4m" -p "$D/rsep" >/dev/null
"$B/img4tool" -a boot/sep-restore.img4 | grep -E '^(type|snon):'; ls -la boot/sep-*.img4
