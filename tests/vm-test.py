#!/usr/bin/env python3
"""Boot the XoRlOS ISO in QEMU, install it to a blank disk, boot the result.

usage: vm-test.py ISO OUTDIR [bios|uefi]

Everything runs over the serial console. Logs, diagnostics and screenshots
are written to OUTDIR. Exit status is non-zero if any check failed.
"""
import json
import os
import socket
import sys
import time

import pexpect

ISO = os.path.abspath(sys.argv[1])
OUT = os.path.abspath(sys.argv[2])
MODE = sys.argv[3] if len(sys.argv) > 3 else "bios"
OVMF = "/usr/share/ovmf/OVMF.fd"
DISK = os.path.join(OUT, "disk.qcow2")
BOOT_TIMEOUT = int(os.environ.get("BOOT_TIMEOUT", "600"))
INSTALL_TIMEOUT = int(os.environ.get("INSTALL_TIMEOUT", "2400"))

os.makedirs(OUT, exist_ok=True)
failures = []
results = {}


def check(name, ok, detail=""):
    results[name] = {"ok": bool(ok), "detail": detail}
    print(f"[{'PASS' if ok else 'FAIL'}] {name} {detail}", flush=True)
    if not ok:
        failures.append(name)


class Vm:
    def __init__(self, tag, cdrom):
        self.tag = tag
        self.sock = os.path.join(OUT, f"qmp-{tag}.sock")
        cmd = ["qemu-system-x86_64", "-m", "2048", "-smp", "2",
               "-display", "none", "-vga", "std",
               "-serial", "stdio", "-monitor", "none", "-no-reboot",
               "-qmp", f"unix:{self.sock},server=on,wait=off",
               "-drive", f"file={DISK},if=virtio,format=qcow2",
               "-nic", "user,model=virtio-net-pci"]
        if os.access("/dev/kvm", os.W_OK):
            cmd += ["-enable-kvm", "-cpu", "host"]
        else:
            cmd += ["-cpu", "max"]
        cmd += ["-cdrom", ISO, "-boot", "d"] if cdrom else ["-boot", "c"]
        if MODE == "uefi":
            cmd += ["-bios", OVMF]
        print("+", " ".join(cmd), flush=True)
        self.log = open(os.path.join(OUT, f"serial-{tag}.log"), "w")
        self.p = pexpect.spawn(cmd[0], cmd[1:], timeout=60, encoding="utf-8",
                               codec_errors="replace", logfile=self.log)

    def login(self, user, password, timeout):
        self.p.expect(r"login: ", timeout=timeout)
        self.p.sendline(user)
        # An account with an empty password logs in without a prompt.
        i = self.p.expect([r"[Pp]assword: ", r"[#$] "], timeout=30)
        if i == 0:
            self.p.sendline(password)
            self.p.expect(r"[#$] ", timeout=60)
        self.sh("stty -echo; true", 30)

    def sh(self, cmd, timeout=60):
        self.p.sendline(f'{cmd} ; echo __X""DONE__$?')
        self.p.expect(r"__XDONE__(\d+)", timeout=timeout)
        code = int(self.p.match.group(1))
        out = self.p.before
        return code, out

    def screenshot(self, name):
        ppm = os.path.join(OUT, f"shot-{self.tag}-{name}.ppm")
        try:
            s = socket.socket(socket.AF_UNIX)
            s.settimeout(10)
            s.connect(self.sock)
            s.recv(4096)
            s.sendall(b'{"execute":"qmp_capabilities"}\n')
            s.recv(4096)
            req = {"execute": "screendump", "arguments": {"filename": ppm}}
            s.sendall(json.dumps(req).encode() + b"\n")
            time.sleep(2)
            s.close()
            from PIL import Image
            Image.open(ppm).save(ppm[:-4] + ".png")
            os.remove(ppm)
        except Exception as e:  # screenshots are best effort
            print("screenshot failed:", e, flush=True)

    def diag(self, name):
        cmds = [
            "uname -a", "free -m", "df -h /", "rc-status -a",
            "ps aux", "ls -l /dev/dri /dev/fb0", "lsmod",
            "cat /var/log/sddm.log", "ls -la /var/log /var/lib/sddm",
            "ls -la /home/live /home/live/.local/share/sddm",
            "cat /home/live/.xsession-errors /home/live/.local/share/sddm/*.log",
            "ls -la /home/tester",
            "cat /var/lib/sddm/xorg.log", "cat /var/log/Xorg.0.log",
            "dmesg | tail -80", "tail -60 /var/log/messages",
            "cat /etc/fstab /etc/hostname", "ls -la /boot",
        ]
        with open(os.path.join(OUT, f"diag-{self.tag}-{name}.txt"), "w") as f:
            for c in cmds:
                try:
                    code, out = self.sh(c, 60)
                    f.write(f"$ {c}   (exit {code})\n{out}\n")
                except Exception as e:
                    f.write(f"$ {c}   (failed: {e})\n")
                    break

    def wait_for(self, cmd, timeout, interval=10):
        end = time.time() + timeout
        while time.time() < end:
            code, _ = self.sh(cmd, 30)
            if code == 0:
                return True
            time.sleep(interval)
        return False

    def stop(self):
        try:
            self.sh("poweroff", 10)
        except Exception:
            pass
        try:
            self.p.expect(pexpect.EOF, timeout=180)
        except Exception:
            self.p.terminate(force=True)
        self.log.close()


def main():
    os.system(f"qemu-img create -f qcow2 {DISK} 8G >/dev/null")

    # ---- phase 1: live ISO ------------------------------------------------
    vm = Vm("live", cdrom=True)
    try:
        vm.login("root", "", BOOT_TIMEOUT)
        check("live: root login with empty password", True)
    except Exception as e:
        check("live: root login with empty password", False, repr(e))
        vm.p.terminate(force=True)
        return
    ok = vm.wait_for("pgrep -x lxqt-session", 150)
    time.sleep(15)
    vm.screenshot("desktop")
    vm.diag("desktop")
    check("live: LXQt session started (autologin)", ok)
    check("live: installer launcher present",
          vm.sh("test -f /home/live/Desktop/xorlos-install.desktop")[0] == 0)

    disk_dev = "/dev/vda"
    env = (f"XORLOS_DISK={disk_dev} XORLOS_YES=1 XORLOS_USER=tester "
           "XORLOS_PASSWORD=testpass XORLOS_ROOT_PASSWORD=rootpass "
           "XORLOS_HOSTNAME=xorlos-test")
    try:
        code, out = vm.sh(f"{env} xorlos-install 2>&1", INSTALL_TIMEOUT)
        with open(os.path.join(OUT, "install.log"), "w") as f:
            f.write(out)
        check("install: xorlos-install exits 0", code == 0, f"exit {code}")
    except Exception as e:
        check("install: xorlos-install exits 0", False, repr(e))
        vm.p.terminate(force=True)
        return
    vm.stop()

    # ---- phase 2: boot the installed disk --------------------------------
    vm = Vm("disk", cdrom=False)
    try:
        vm.login("tester", "testpass", BOOT_TIMEOUT)
        check("disk: installed system boots, user can log in", True)
    except Exception as e:
        check("disk: installed system boots, user can log in", False, repr(e))
        vm.screenshot("boot-failed")
        vm.p.terminate(force=True)
        return
    check("disk: hostname set", vm.sh("test \"$(hostname)\" = xorlos-test")[0] == 0)
    check("disk: live user removed", vm.sh("! id live")[0] == 0)
    vm.p.sendline("exit")
    try:
        vm.login("root", "rootpass", 120)
        check("disk: can log in as root with the root password", True)
    except Exception as e:
        check("disk: can log in as root with the root password", False, repr(e))
        vm.p.terminate(force=True)
        return
    ok = vm.wait_for("pgrep -f sddm-greeter", 150)
    time.sleep(15)
    vm.screenshot("login-screen")
    vm.diag("login-screen")
    check("disk: SDDM greeter is running", ok)
    vm.stop()


try:
    main()
finally:
    with open(os.path.join(OUT, "result.json"), "w") as f:
        json.dump({"mode": MODE, "results": results}, f, indent=2)
    print("\nSUMMARY:", "FAILED: " + ", ".join(failures) if failures else "all checks passed")
sys.exit(1 if failures else 0)
