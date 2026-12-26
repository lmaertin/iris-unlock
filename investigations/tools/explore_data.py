#!/usr/bin/env python3
"""Explore data partition and dump overlay config files for adbd injection.
Uses same proven USB protocol pattern as dump_configs.py."""

import sys, time, os
sys.path.insert(0, '/home/lukas/luna-unlock')
from pyamlboot import pyamlboot

VID, PID = 0x1b8e, 0xc003
LOADADDR = 0x01080000
OUTDIR = "/home/lukas/luna-unlock/dumps/rootfs"

def log(msg):
    print("[%s] %s" % (time.strftime("%H:%M:%S"), msg), flush=True)

def cmd(soc, c, wait=2):
    """Send command using proven pattern from dump_configs.py."""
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
            if "disconnected" in str(e).lower() or "timed out" in str(e).lower():
                log("  VERBINDUNG VERLOREN bei: %s" % c)
                return b"DISCONNECTED"
            time.sleep(0.3)
    return b"(send-failed)"

def rd(soc, addr, size=64):
    try:
        return bytes(soc.readSimpleMemory(addr, size))
    except:
        return None

def dump_file(soc, ubifs_path, max_size=8192):
    """Load a text file from UBIFS into DRAM and return content."""
    r = cmd(soc, "ubifsload 0x%x %s" % (LOADADDR, ubifs_path), wait=2)
    if b"success" not in r:
        log("  %s: %s" % (ubifs_path, r.decode('utf-8', errors='replace')))
        return None

    buf = bytearray()
    for off in range(0, max_size, 64):
        chunk = rd(soc, LOADADDR + off, 64)
        if not chunk:
            break
        buf += chunk
        if b"\x00" * 32 in chunk and off > 0:
            idx = buf.index(b"\x00")
            buf = buf[:idx]
            break

    try:
        text = buf.decode('utf-8', errors='replace')
    except:
        text = buf.decode('latin-1', errors='replace')

    log("  %s: %d bytes gelesen" % (ubifs_path, len(buf)))
    return text

log("=== EXPLORE DATA PARTITION ===")
log("Strom ab/an am Gerät (USB burn mode)...")

while True:
    try:
        soc = pyamlboot.AmlogicSoC(VID, PID)
        soc.identify()
        log(">>> GERÄT GEFUNDEN <<<")
        break
    except KeyboardInterrupt:
        sys.exit(0)
    except:
        time.sleep(0.02)

# Verify connection
for i in range(5):
    r = cmd(soc, "version", wait=0.5)
    if b"success" in r:
        log("U-Boot antwortet!")
        break
    time.sleep(0.3)

# Initialize store and mount system
log("\n=== PHASE 1: System mounten ===")
r = cmd(soc, "store init 1", wait=3)
log("store init: %s" % r)
r = cmd(soc, "ubi part system", wait=3)
log("ubi part system: %s" % r)
r = cmd(soc, "ubifsmount ubi0:rootfs", wait=3)
log("ubifsmount: %s" % r)

# Dump datamount and overlaymount
log("\n=== PHASE 2: Overlay-Config dumpen ===")
os.makedirs(OUTDIR + "/etc", exist_ok=True)

for path, local in [
    ("/etc/datamount", "etc/datamount"),
    ("/etc/overlaymount", "etc/overlaymount"),
    ("/etc/init.d/S02overlayfs", "etc/init.d/S02overlayfs"),
]:
    text = dump_file(soc, path)
    if text:
        local_path = os.path.join(OUTDIR, local)
        os.makedirs(os.path.dirname(local_path), exist_ok=True)
        with open(local_path, 'w') as f:
            f.write(text)
        log("--- %s ---" % path)
        for line in text.split('\n')[:40]:
            print("  " + line)
        print()

# Check ubifsls on key dirs
log("\n=== PHASE 3: Verzeichnisse auflisten ===")
for d in ["/etc/init.d", "/usr/bin", "/sbin"]:
    r = cmd(soc, "ubifsls %s" % d, wait=2)
    log("ls %s: %s" % (d, r.decode('utf-8', errors='replace')[:200]))

# Now explore data partition
log("\n=== PHASE 4: Data-Partition ===")
r = cmd(soc, "ubi part data", wait=3)
log("ubi part data: %s" % r)

# Try to list UBI info
r = cmd(soc, "ubi info l", wait=2)
log("ubi info l: %s" % r)

# Try mount various volume names
mounted = False
for vol in ['data', 'userdata', 'UDISK', 'cache']:
    r = cmd(soc, "ubifsmount ubi0:%s" % vol, wait=2)
    rstr = r.decode('utf-8', errors='replace')
    log("ubifsmount ubi0:%s: %s" % (vol, rstr))
    if b"success" in r:
        log(">>> Volume '%s' gemountet! <<<" % vol)
        mounted = True

        # List root
        r = cmd(soc, "ubifsls /", wait=2)
        log("Root: %s" % r.decode('utf-8', errors='replace'))

        # Check overlay
        for d in ["/overlay", "/overlay/etc", "/overlay/etc/init.d",
                  "/property", "/misc"]:
            r = cmd(soc, "ubifsls %s" % d, wait=1)
            log("ls %s: %s" % (d, r.decode('utf-8', errors='replace')[:200]))
        break

if not mounted:
    log("Kein UBI-Volume auf data gefunden, versuche cache...")
    r = cmd(soc, "ubi part cache", wait=3)
    log("ubi part cache: %s" % r)

# Check U-Boot write capabilities
log("\n=== PHASE 5: Schreibfähigkeiten ===")
for c in ["help ubi", "help ubifs", "help nand"]:
    r = cmd(soc, c, wait=1)
    rstr = r.decode('utf-8', errors='replace')
    if len(rstr) > 20:
        log("%s:\n%s" % (c, rstr[:500]))

# Print boot variables
log("\n=== PHASE 6: Boot-Variablen ===")
for var in ['initargs', 'bootargs', 'bootcmd', 'preboot', 'storeargs',
            'bootdelay', 'firstboot', 'EnableSelinux', 'jtag']:
    r = cmd(soc, "printenv %s" % var, wait=0.5)
    log("%s = %s" % (var, r.decode('utf-8', errors='replace').strip()))

log("\n=== FERTIG ===")
