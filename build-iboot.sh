#!/bin/bash
# Patch iBSS/iBEC (decrypted in boot/) and set the kernel boot-args. iPhone6,1 (n51) goes to boot/, iPhone6,2 (n53) to boot/n53/.
#   radar_20804515=0 -use_hwpagesize : 32-bit programs get 4K pages like on real iOS 6 hardware. By default 10.2.1 on a
#   1 GB device runs a 4K kernel but forces 16K on them, and dyld fails: "mmap() error 22 ... segment=__LINKEDIT".
#   No serial=3: it moves the console off the screen.
set -euo pipefail; cd "$(cd "$(dirname "$0")" && pwd)"; K=${KIT:-$HOME/Legacy-iOS-Kit}; B=$K/bin/linux/x86_64; M=$K/resources/sshrd/IM4M7
ARGS=${ARGS:-"rd=md0 -v debug=0x14e wdt=-1 radar_20804515=0 -use_hwpagesize cs_enforcement_disable=1 amfi_get_out_of_my_way=1"}
for m in n51 n53; do O=boot; [ $m = n51 ] || O=boot/$m; mkdir -p $O
"$B/iBoot64Patcher" boot/iBSS.$m.dec $O/iBSS.patched >/dev/null; "$B/iBoot64Patcher" boot/iBEC.$m.dec $O/iBEC.patched -b "$ARGS" >/dev/null
for t in iBSS iBEC; do "$B/img4" -i $O/$t.patched -o $O/$t.img4 -M "$M" -T ${t,,} -A >/dev/null; done
python3 - "$ARGS" $m $O <<'PY'
import sys
a=sys.argv[1].encode(); d=open(sys.argv[3]+"/iBEC.patched","rb").read(); o=open(f"boot/iBEC.{sys.argv[2]}.dec","rb").read(); p=d.find(a+b"\0"); assert p>0, "boot-args not found in iBEC"
print(sys.argv[2], "boot-args at", hex(p), "length", len(a), "\n  replaced stock bytes:", o[p:p+len(a)+1]); print("  words changed:", sum(d[i:i+4]!=o[i:i+4] for i in range(0,len(o),4)))
PY
# iBEC.full: same arguments, root on flash
"$B/iBoot64Patcher" boot/iBEC.$m.dec $O/iBEC.patched.full -b "${ARGS/rd=md0/rd=disk0s2}" >/dev/null; "$B/img4" -i $O/iBEC.patched.full -o $O/iBEC.full.img4 -M "$M" -T ibec -A >/dev/null; strings -a $O/iBEC.full.img4 | grep 'rd=disk0s2'; done
