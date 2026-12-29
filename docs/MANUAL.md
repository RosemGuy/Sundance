# Step by step, without `./ios6`

`./ios6` runs exactly these scripts. Use them directly when you change something or want to see every message.

`KIT=` and `THEOS=` say where Legacy iOS Kit and Theos (compiler and SDK) are, if not in `~/Legacy-iOS-Kit` and `~/theos`. `./ios6 setup` puts its own copies into `third_party/`; then `export KIT=$PWD/third_party/Legacy-iOS-Kit THEOS=$PWD/third_party/theos`.

## Build

```sh
git clone https://github.com/KiwiOnGit/Skeuse third_party/Skeuse
git -C third_party/Skeuse checkout d1459a9
python3 -m venv venv && venv/bin/pip install pyimg4 remotezip numpy capstone unicorn zstandard
python3 tools/fwkeys.py 14D27 iBSS iBEC iBSS.n53 iBEC.n53 > boot/keys.txt   # mkdir boot first
```

Put `iPhone5,1_6.1.4_10B350.ipsw`, `iPhone6,1_10.2.1_14D27.ipsw` and `iPhone8,4_10.2.1_14D27.ipsw` into `ipsw/`, then:

| Script | Makes |
| --- | --- |
| `./prepare.sh` | downloads the kernels, boot files and Skeuse's release files |
| `./build-iboot.sh` | `boot/` (iPhone6,1) and `boot/n53/` (iPhone6,2): patched iBSS and iBEC |
| `./build-kernel.sh` | `boot/kernel.stage*.img4` |
| `./tools/sshrd.sh` | `boot/ssh/`: the iOS 12.0 SSH ramdisk the installer runs in |
| `./build-rootfs.sh` | `work/rootfs/image/`: the iOS 6 system for the 5s |

## Install (erases the phone)

Each step starts from DFU: hold Power+Home for 10 s, release Power, keep Home about 10 s more.

```sh
./boot-ssh.sh check && ./disk-check.sh        # read-only
```

The report must show a known partition table and "primary and backup agree". Only then accept it:

```sh
echo "checked" > work/flash/CHECK_OK
./boot-ssh.sh install && ./flash-ios6.sh      # new partition table, reboots
./boot-ssh.sh install && ./flash-ios6.sh      # DFU again: formats and writes iOS 6
./usb-ssh.sh undo                             # the normal usbmuxd again
```

`./flash-ios6.sh --yes` skips the ERASE questions, for your own scripts.

## Boot

```sh
./boot-ios6.sh full
```

`./boot-ios6.sh screen` runs a display test from RAM and leaves the flash alone. Its ramdisk (`build-ramdisk.sh`) needs the decrypted iOS 6.1.4 restore ramdisk, a bash from an SSH ramdisk and `arm-none-eabi-gcc`; `./ios6 setup` does not prepare these.
