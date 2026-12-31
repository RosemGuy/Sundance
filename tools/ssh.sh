# sourced: R CMD... runs CMD on the phone's SSH ramdisk, also when other iPhones are connected.
K=${KIT:-$HOME/Legacy-iOS-Kit}; B=$K/bin/linux/x86_64; USBSYS=${USBSYS:-/sys/bus/usb/devices}
# The ramdisk gives itself the USB serial number "SSHRD_Script <date>", on every model. (bcdDevice is 0601 on iPhone6,1 and 0602 on iPhone6,2.)
ramdisk_serial() { local d s; for d in "$USBSYS"/*; do [ "$(cat "$d/idVendor" 2>/dev/null)" = 05ac ] || continue; s=$(cat "$d/serial" 2>/dev/null) || continue; case $s in SSHRD_Script*) printf '%s\n' "$s"; return 0;; esac; done; return 1; }
tunnel_pids() { pgrep -f '^iproxy -s 127\.0\.0\.1 -u .* 2242:22$'; }
tunnel_stop() { local p; p=$(tunnel_pids) || return 0; kill $p 2>/dev/null || true; sleep 0.5; }
R() {
  local u; u=$(ramdisk_serial) || return 1
  if ! pgrep -af '^iproxy ' | grep -qF -- "-u $u 2242:22"; then
    tunnel_stop; setsid iproxy -s 127.0.0.1 -u "$u" 2242:22 >/dev/null 2>&1 </dev/null & sleep 1
  fi
  SSHPASS=alpine "$B/sshpass" -e ssh -F /dev/null -p 2242 -o ConnectTimeout=5 -o ServerAliveInterval=15 -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o LogLevel=ERROR \
    -o IdentitiesOnly=yes -o PreferredAuthentications=password -o HostKeyAlgorithms=+ssh-rsa root@127.0.0.1 "$@"
}
why_no_ssh() { # says what is wrong instead of only "SSH did not come up"
  local d u; echo "Apple devices on USB:"; for d in "$USBSYS"/*; do [ "$(cat "$d/idVendor" 2>/dev/null)" = 05ac ] && echo "  $(cat "$d/idProduct" "$d/bcdDevice" 2>/dev/null | tr '\n' ' ')$(cat "$d/serial" 2>/dev/null | grep -o '^SSHRD_Script' || echo 'not the ramdisk')"; done
  if ! u=$(ramdisk_serial); then echo "The ramdisk is not on USB: the phone did not finish starting it, or the cable lost it. Look at the text on the phone's screen."; return 0; fi
  pgrep -af 'usbmuxd' | grep -q -- '--no-preflight' || { echo "The system's usbmuxd is running again and hides the ramdisk: run ./usb-ssh.sh"; return 0; }
  pgrep -af '^iproxy ' | grep -qF -- "-u $u 2242:22" || { echo "iproxy is not running; is another program using port 2242?"; ss -ltnp 2>/dev/null | grep ':2242 ' || true; return 0; }
  echo "The ramdisk is on USB, but SSH does not answer. ssh says:"; R 'echo ok' 2>&1 | tail -n 3 || true
}
