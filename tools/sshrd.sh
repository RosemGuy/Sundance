#!/bin/bash
# tools/sshrd.sh: builds the installer's boot files (boot/ssh/) from Apple's iOS 12.0 for the 5s. No phone needed.
# These are the steps Legacy iOS Kit does for its SSH ramdisk, with the kit's own tools, so that nobody has to go through its menus.
set -euo pipefail; P=$(cd "$(dirname "$0")/.." && pwd); cd "$P"; K=${KIT:-$HOME/Legacy-iOS-Kit}; B=$K/bin/linux/x86_64; M=$K/resources/sshrd/IM4M7; D=$P/work/sshrd; mkdir -p "$D" boot/ssh
URL=https://updates.cdn-apple.com/2018FallFCS/fullrestores/091-63009/116F8BD8-AC8E-11E8-A3AF-9B7076D145D8/iPhone_4.0_64bit_12.0_16A366_Restore.ipsw
R=048-08497-242.dmg; TAR=https://raw.githubusercontent.com/LukeZGD/sshtars/eed9dcb6aa7562c185eb8b3b66c6035c0b026d47/ssh.tar.gz
venv/bin/python -I - "$URL" "$D" Firmware/dfu/iBSS.iphone6.RELEASE.im4p Firmware/dfu/iBEC.iphone6.RELEASE.im4p Firmware/all_flash/DeviceTree.n51ap.im4p Firmware/all_flash/DeviceTree.n53ap.im4p Firmware/$R.trustcache kernelcache.release.iphone6 $R <<'P'
import os, shutil, sys
from remotezip import RemoteZip
url, out, *names = sys.argv[1:]; todo = [n for n in names if not os.path.exists(f"{out}/{os.path.basename(n)}")]
if todo:
    with RemoteZip(url, support_suffix_range=False) as z:
        for n in todo:
            p = f"{out}/{os.path.basename(n)}"; print("downloading", os.path.basename(n), z.getinfo(n).file_size, flush=True)
            with z.open(n) as s, open(p + ".part", "wb") as d: shutil.copyfileobj(s, d, 1 << 20)
            os.replace(p + ".part", p)
P
ok() { echo "61975423c096d5f21fd9f8a48042fffd3828708b  $D/ssh.tar.gz" | sha1sum -c --status 2>/dev/null; }
ok || curl -fL --retry 3 -sS -o "$D/ssh.tar.gz" $TAR; ok || { echo "ssh.tar.gz is damaged"; exit 1; }
key() { python3 -I tools/fwkeys.py 16A366 "$1" | cut -d' ' -f2; }
img4() { "$B/img4" "$@" >/dev/null; }
for c in iBSS iBEC; do k=$(key $c); img4 -i "$D/$c.iphone6.RELEASE.im4p" -o "$D/$c.dec" -k "$k"; done
"$B/iBoot64Patcher" "$D/iBSS.dec" "$D/iBSS.pat" >/dev/null; img4 -i "$D/iBSS.pat" -o "$D/iBSS.im4p" -M "$M" -T ibss -A
img4 -i "$D/kernelcache.release.iphone6" -o "$D/k.raw"; "$B/KPlooshFinder" "$D/k.raw" "$D/k.pat" >/dev/null; (cd "$D"; "$B/kerneldiff" k.raw k.pat k.bpatch >/dev/null)
img4 -i "$D/kernelcache.release.iphone6" -o "$D/Kernelcache.img4" -M "$M" -T rkrn -P "$D/k.bpatch"
img4 -i "$D/DeviceTree.n51ap.im4p" -o "$D/DeviceTree.img4" -M "$M" -T rdtr
img4 -i "$D/DeviceTree.n53ap.im4p" -o "$D/DeviceTree.n53.img4" -M "$M" -T rdtr
img4 -i "$D/$R.trustcache" -o "$D/Trustcache.img4" -M "$M" -T rtsc
img4 -i "$D/$R" -o "$D/rd.dmg"; gzip -dc "$D/ssh.tar.gz" > "$D/ssh.tar"
"$B/hfsplus" "$D/rd.dmg" grow 140000000 >/dev/null; for t in "$D/ssh.tar" "$K/resources/sshrd/sbplist.tar"; do "$B/hfsplus" "$D/rd.dmg" untar "$t" >/dev/null; done
img4 -i "$D/rd.dmg" -o "$D/RestoreRamdisk.img4" -M "$M" -T rdsk -A
rm -f "$D"/{rd.dmg,ssh.tar,k.raw,k.pat}; ./prepare.sh ssh "$D"
