#!/bin/sh
# Stage 3: install the base system, X11, Openbox and LXQt inside the chroot.
#
# Optional applications are chosen with APPS, a space-separated list.
# Valid names: firefox pcmanfm-qt qterminal obconf-qt
#
# Default is "pcmanfm-qt qterminal", which is recommended: it is the LXQt file manager
# and provides desktop icons and file associations. To skip it:
#
#   APPS="" sudo ./scripts/build.sh
#   APPS="firefox qterminal" sudo ./scripts/build.sh
#
# If firefox is not selected, falkon is installed as the browser instead.
set -eu

# ${APPS-...} (no colon) keeps an explicitly empty APPS="" as "none".
APPS="${APPS-pcmanfm-qt qterminal}"

has_app() {
    for a in $APPS; do
        [ "$a" = "$1" ] && return 0
    done
    return 1
}

OPTIONAL=""
for app in firefox pcmanfm-qt qterminal obconf-qt; do
    has_app "$app" || continue
    case "$app" in
        firefox) OPTIONAL="$OPTIONAL firefox-esr" ;;
        *)       OPTIONAL="$OPTIONAL $app" ;;
    esac
done

if ! has_app firefox; then
    OPTIONAL="$OPTIONAL falkon"
fi

chroot "$ROOTFS" /bin/sh -eu -s -- "$OPTIONAL" <<'CHROOT_SCRIPT'
optional="$1"

apk update
apk add \
    alpine-base openrc linux-lts linux-firmware-none \
    eudev udev-init-scripts dbus elogind polkit-elogind \
    xorg-server xf86-input-libinput xf86-video-vesa mesa-dri-gallium \
    openbox pm-utils xdg-utils \
    lxqt-session lxqt-panel lxqt-config lxqt-runner lxqt-about \
    lxqt-notificationd lxqt-policykit lxqt-powermanagement \
    lxqt-globalkeys lxqt-themes \
    sddm \
    networkmanager networkmanager-wifi \
    zram-init \
    gptfdisk e2fsprogs dosfstools squashfs-tools util-linux \
    grub grub-bios grub-efi efibootmgr \
    font-dejavu

# Word splitting of $optional is intentional: it is a list of package names.
# shellcheck disable=SC2086
[ -n "$optional" ] && apk add $optional

rc-update add devfs sysinit
rc-update add udev sysinit
rc-update add dbus default
rc-update add elogind default
rc-update add networkmanager default
rc-update add sddm default
rc-update add zram-init boot
CHROOT_SCRIPT
