#!/usr/bin/env python3
"""Dump key config files from UBIFS to analyze boot process and find how to enable adbd."""
import sys
import time
import os
from pyamlboot import pyamlboot

VID, PID = 0x1b8e, 0xc003
LOADADDR = 0x01080000
OUTDIR = "/home/lukas/luna-unlock/dumps/rootfs"

def log(msg):
    print("[%s] %s" % (time.strftime("%H:%M:%S"), msg), flush=True)

def cmd(soc, c, wait=2):
    for att in range(3):
        try:
            soc.bulkCmd(c, read_status=False)
            time.sleep(wait)
            try:
                r = bytes(soc.bulkCmdStat(timeout=3000)).split(b"\x00")[0]
            except:
                r = b"(no reply)"
            if b"success" in r or b"failed" in r or att == 2:
                return r
            time.sleep(0.3)
        except Exception as e:
            if "disconnected" in str(e).lower():
                return b"DISCONNECTED"
            time.sleep(0.3)
    return b"(send-failed)"

def rd(soc, addr, size=64):
    try:
        return bytes(soc.readSimpleMemory(addr, size))
    except:
        return None

def dump_file(soc, ubifs_path, local_name, max_size=65536):
    """Load a file from UBIFS into DRAM and dump it."""
    r = cmd(soc, "ubifsload 0x%x %s" % (LOADADDR, ubifs_path), wait=2)
    if b"success" not in r:
        return None

    # Read file from DRAM
    buf = bytearray()
    for off in range(0, max_size, 64):
        chunk = rd(soc, LOADADDR + off, 64)
        if not chunk:
            break
        buf += chunk
        # Stop at first large null block (end of text file)
        if b"\x00" * 32 in chunk and off > 0:
            # Trim at first null
            idx = buf.index(b"\x00")
            buf = buf[:idx]
            break

    # Save to file
    local_path = os.path.join(OUTDIR, local_name)
    os.makedirs(os.path.dirname(local_path), exist_ok=True)
    with open(local_path, "wb") as f:
        f.write(buf)

    # Print text content
    try:
        text = buf.decode('utf-8', errors='replace')
        log("--- %s (%d bytes) ---" % (ubifs_path, len(buf)))
        for line in text.split('\n')[:80]:
            print("  " + line)
        if text.count('\n') > 80:
            print("  ... (%d more lines)" % (text.count('\n') - 80))
    except:
        log("--- %s (%d bytes, binary) ---" % (ubifs_path, len(buf)))

    return buf

log("=== CONFIG DUMP ===")
log("Strom ab/an (USB burn mode)...")

while True:
    try:
        soc = pyamlboot.AmlogicSoC(VID, PID)
        soc.identify()
        log(">>> DEVICE GEFUNDEN <<<")
        break
    except KeyboardInterrupt:
        sys.exit(0)
    except:
        time.sleep(0.02)

for i in range(5):
    r = cmd(soc, "version", wait=0.5)
    if b"success" in r:
        break
    time.sleep(0.3)

cmd(soc, "store init 1", wait=3)
cmd(soc, "ubi part system", wait=3)
cmd(soc, "ubifsmount ubi0:rootfs", wait=3)
log("UBIFS mounted!")

os.makedirs(OUTDIR, exist_ok=True)

# Key files to dump
files = [
    ("/etc/inittab", "etc/inittab"),
    ("/etc/init.d/rcS", "etc/init.d/rcS"),
    ("/etc/fstab", "etc/fstab"),
    ("/etc/passwd", "etc/passwd"),
    ("/etc/shadow", "etc/shadow"),
    ("/etc/group", "etc/group"),
    ("/etc/profile", "etc/profile"),
    ("/etc/init.d/S01logging", "etc/init.d/S01logging"),
    ("/etc/init.d/S02overlayfs", "etc/init.d/S02overlayfs"),
    ("/etc/init.d/S10udev", "etc/init.d/S10udev"),
    ("/etc/init.d/S20urandom", "etc/init.d/S20urandom"),
    ("/etc/init.d/S30wifi", "etc/init.d/S30wifi"),
    ("/etc/init.d/S40network", "etc/init.d/S40network"),
    ("/etc/init.d/S50adbd", "etc/init.d/S50adbd"),
    ("/etc/init.d/S50telnet", "etc/init.d/S50telnet"),
    ("/etc/init.d/S50sshd", "etc/init.d/S50sshd"),
    ("/etc/init.d/S90start", "etc/init.d/S90start"),
    ("/etc/init.d/S99done", "etc/init.d/S99done"),
    ("/default.prop", "default.prop"),
    ("/build.prop", "build.prop"),
    ("/etc/wifi_config", "etc/wifi_config"),
    ("/etc/network/interfaces", "etc/network/interfaces"),
    ("/etc/resolv.conf", "etc/resolv.conf"),
    ("/usr/bin/adbd", "usr/bin/adbd"),  # binary but check size
]

# Also scan for all init.d scripts
log("\n=== LISTING /etc/init.d/ ===")
r = cmd(soc, "ubifsls /etc/init.d", wait=2)
log("ubifsls /etc/init.d: %s" % r)

log("\n=== LISTING / ===")
r = cmd(soc, "ubifsls /", wait=2)

log("\n=== LISTING /etc ===")
r = cmd(soc, "ubifsls /etc", wait=2)

log("\n=== LISTING /usr/bin ===")
r = cmd(soc, "ubifsls /usr/bin", wait=2)

log("\n=== LISTING /sbin ===")
r = cmd(soc, "ubifsls /sbin", wait=2)

log("\n=== DUMPING FILES ===")
for ubifs_path, local_name in files:
    log("")
    data = dump_file(soc, ubifs_path, local_name)
    if data is None:
        log("  %s: NOT FOUND" % ubifs_path)

# Try additional init scripts by number
log("\n=== SCANNING ALL S* INIT SCRIPTS ===")
for num in range(0, 100):
    for prefix in ["S%02d" % num]:
        # Try common suffixes
        for suffix in ["", "logging", "overlayfs", "udev", "urandom",
                       "wifi", "network", "adbd", "telnet", "sshd",
                       "bluetooth", "alexa", "avs", "audio", "display",
                       "start", "done", "firewall", "iptables", "ntp",
                       "syslog", "dbus", "connman", "wpa_supplicant",
                       "adb", "debuggerd", "dropbear", "httpd"]:
            path = "/etc/init.d/%s%s" % (prefix, suffix)
            r = cmd(soc, "ubifsload 0x%x %s" % (LOADADDR, path), wait=1)
            if b"success" in r:
                log("  FOUND: %s" % path)
                dump_file(soc, path, "etc/init.d/%s%s" % (prefix, suffix))

log("\n=== FERTIG ===")
log("Configs in %s" % OUTDIR)
