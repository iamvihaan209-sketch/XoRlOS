#!/bin/sh
# Stage 4: hostname, default user, and session defaults.
set -eu

echo "xorlos" > "$ROOTFS/etc/hostname"

chroot "$ROOTFS" /bin/sh -eu <<'EOF'
# Live-only account: no password, autologin. xorlos-install removes it and
# creates the real user on the installed system.
adduser -D -s /bin/sh -G wheel live
# adduser -D locks the password; an empty one allows login without a password.
passwd -d live
passwd -d root
mkdir -p /etc/sddm.conf.d
cat > /etc/sddm.conf.d/00-xorlos.conf <<CONF
[General]
DisplayServer=x11

[X11]
ServerPath=/usr/bin/X
CONF
# Live-only autologin; xorlos-install removes this file.
cat > /etc/sddm.conf.d/10-live-autologin.conf <<CONF
[Autologin]
User=live
Session=lxqt.desktop
CONF
# Members of wheel can run commands as root with doas (root is locked on
# installed systems, so this is the way to administer them).
mkdir -p /etc/doas.d
echo "permit persist :wheel" > /etc/doas.d/doas.conf
chmod 600 /etc/doas.d/doas.conf
mkdir -p /etc/xdg/lxqt
cat > /etc/xdg/lxqt/session.conf <<CONF
[General]
window_manager=openbox
CONF

# Live desktop launcher for the installer.
mkdir -p /usr/share/applications /home/live/Desktop
cat > /usr/share/applications/xorlos-install.desktop <<DESK
[Desktop Entry]
Type=Application
Name=Install XoRlOS
Comment=Install XoRlOS to a disk
Exec=qterminal -e sh -c "su -c xorlos-install; echo; read -p 'Press Enter to close' x"
Icon=system-software-install
Terminal=false
Categories=System;
DESK
cp /usr/share/applications/xorlos-install.desktop /home/live/Desktop/
chown -R live:wheel /home/live/Desktop
chmod 755 /home/live/Desktop/xorlos-install.desktop

# Live system: empty fstab (root is an overlay), and a serial console login
# so headless boots (CI / QEMU) have somewhere to land.
touch /etc/fstab
grep -q '^ttyS0' /etc/inittab ||
    echo 'ttyS0::respawn:/sbin/getty -L 115200 ttyS0 vt100' >> /etc/inittab
EOF


echo "System configured. Live user: live (no password, autologin)."
