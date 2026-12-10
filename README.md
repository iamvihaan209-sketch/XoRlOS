# XoRlOS

A lightweight, general-purpose Linux distribution built on Alpine Linux.

## Specs

| Component        | Choice                                   |
|------------------|------------------------------------------|
| Base             | Alpine Linux                             |
| Kernel           | Linux 6.x                                |
| Display server   | X11 (chosen over Wayland for stability)  |
| Window manager   | Openbox                                  |
| Desktop          | LXQt                                     |
| Init system      | OpenRC                                   |
| RAM              | 1 GB minimum, 3 GB sweet spot            |

## Layout

```
scripts/
  build.sh              # runs the full pipeline
  01-fetch-alpine.sh    # download Alpine minirootfs
  02-setup-chroot.sh    # mount and enter the chroot
  03-install-packages.sh# X11, Openbox, LXQt, OpenRC services
  04-configure-system.sh# live user, session defaults
  05-install-tools.sh   # copy the installer into the rootfs
  06-build-iso.sh       # assemble the bootable ISO
installer/
  xorlos-install        # install to disk from the live system
bootloader/grub.cfg
config/kernel.config
```

## Building

Run as root on a Linux host with `curl`, `tar`, `xorriso`, `grub` and `mtools` installed:

```sh
sudo ./scripts/build.sh
```

The ISO is written to `build/xorlos.iso`. Boot it, log in as `live`, and run
`sudo xorlos-install` to install to a disk. The installer erases the chosen
disk and asks for a hostname, username, and password.

## Status

Early scaffolding. The scripts define the pipeline; package lists and kernel
options still need tuning and testing in a VM.
