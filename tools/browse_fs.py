#!/usr/bin/env python3
"""Browse the UBIFS filesystem via U-Boot commands through USB burn mode.
Tries ubi/ubifs commands to mount and list the system partition."""
import sys
import time
from pyamlboot import pyamlboot

VID, PID = 0x1b8e, 0xc003
LOADADDR = 0x01080000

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

def read_dram_string(soc, addr, maxlen=4096):
    """Read a null-terminated string from DRAM."""
    buf = bytearray()
    for off in range(0, maxlen, 64):
        chunk = rd(soc, addr + off, 64)
        if not chunk:
            break
        for b in chunk:
            if b == 0:
                return buf.decode('ascii', errors='replace')
            if 32 <= b < 127 or b in (10, 13, 9):
                buf.append(b)
            else:
                buf.append(ord('.'))
    return buf.decode('ascii', errors='replace')

log("=== UBIFS FILESYSTEM BROWSER ===")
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
        log("warm-up OK")
        break
    time.sleep(0.3)

# Init storage
log("\n=== STORAGE INIT ===")
r = cmd(soc, "store init 1", wait=3)
log("store init: %s" % r)

# Try UBI commands
log("\n=== UBI ATTACH ===")

# First try: ubi part on the system partition
for part in ["system", "boot", "data"]:
    r = cmd(soc, "ubi part %s" % part, wait=3)
    log("ubi part %s: %s" % (part, r))
    if b"success" in r:
        # Try to list volumes
        r = cmd(soc, "ubi info l", wait=2)
        log("ubi info l: %s" % r)

        # Try ubifsmount
        for vol in ["system", "rootfs", "0"]:
            r = cmd(soc, "ubifsmount ubi0:%s" % vol, wait=3)
            log("ubifsmount ubi0:%s: %s" % (vol, r))
            if b"success" in r:
                # List root directory
                r = cmd(soc, "ubifsls /", wait=3)
                log("ubifsls /: %s" % r)

                # Read output from DRAM (U-Boot prints to console,
                # but we might not see it. Try loading files directly)
                for f in [
                    "/sbin/init", "/init", "/etc/init.d/rcS",
                    "/etc/inittab", "/etc/fstab",
                    "/etc/passwd", "/bin/sh", "/bin/busybox",
                    "/etc/init.d/S50telnet", "/usr/bin/adbd",
                    "/etc/network/interfaces", "/etc/wifi_config",
                    "/property/build.prop", "/default.prop",
                    "/system/build.prop"
                ]:
                    r = cmd(soc, "ubifsload 0x%x %s" % (LOADADDR, f), wait=2)
                    status = r.decode('ascii', errors='replace')
                    if b"success" in r:
                        # Read file size from U-Boot (stored in filesize var)
                        # Read first 512 bytes
                        data = rd(soc, LOADADDR, 64)
                        if data:
                            preview = ""
                            for b in data[:64]:
                                if 32 <= b < 127:
                                    preview += chr(b)
                                else:
                                    preview += "."
                            log("  FOUND: %s -> %s" % (f, preview[:60]))
                    else:
                        pass  # file doesn't exist, skip

                # Try listing key directories
                for d in ["/", "/sbin", "/bin", "/etc", "/etc/init.d",
                          "/usr/bin", "/system", "/property"]:
                    r = cmd(soc, "ubifsls %s" % d, wait=2)
                    log("ubifsls %s: %s" % (d, r))

                break  # mounted successfully
        break  # found working partition

# Also try ext4 approach in case system is ext4
log("\n=== EXT4 VERSUCH ===")
r = cmd(soc, "store read 0x%x system 0 0x1000" % LOADADDR, wait=3)
log("store read system: %s" % r)
if b"success" in r:
    # Check for ext4 superblock at offset 0x400
    sb = rd(soc, LOADADDR + 0x400, 64)
    if sb:
        magic = sb[56:58]
        log("ext4 magic: %s (expected: 53ef)" % magic.hex())
        if magic == bytes([0x53, 0xef]):
            log(">>> EXT4 FILESYSTEM GEFUNDEN!")

# Try nand-based UBI
log("\n=== NAND UBI DIREKT ===")
r = cmd(soc, "nand device", wait=2)
log("nand device: %s" % r)

# Try mtd/ubi commands
r = cmd(soc, "mtdparts", wait=2)
log("mtdparts: %s" % r)

r = cmd(soc, "ubi info", wait=2)
log("ubi info: %s" % r)

log("\n=== FERTIG ===")
