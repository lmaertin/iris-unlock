#!/usr/bin/env python3
"""Full unlock attempt: store init, modify bootcmd, enable adbd via init args."""
import sys
import time
from pyamlboot import pyamlboot

VID, PID = 0x1b8e, 0xc003

def log(msg):
    print("[%s] %s" % (time.strftime("%H:%M:%S"), msg), flush=True)

def cmd(soc, c, wait=1.5):
    for att in range(3):
        try:
            soc.bulkCmd(c, read_status=False)
            time.sleep(wait)
            try:
                r = bytes(soc.bulkCmdStat(timeout=2000)).split(b"\x00")[0]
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

log("=== FULL UNLOCK ATTEMPT ===")
log("Wartet auf Device...")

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

# 1. Initialize storage
log("")
log("=== STORE INIT ===")
r = cmd(soc, "store init 1", wait=3)
log("  store init 1: %s" % r)

r = cmd(soc, "store disprotect", wait=2)
log("  store disprotect: %s" % r)

r = cmd(soc, "disk_initial 0", wait=2)
log("  disk_initial 0: %s" % r)

# 2. Try NAND info
log("")
log("=== NAND INFO ===")
r = cmd(soc, "nand info", wait=2)
log("  nand info: %s" % r)

# 3. Try amlnf commands (Amlogic NAND driver)
r = cmd(soc, "amlnf info", wait=2)
log("  amlnf info: %s" % r)

# 4. Set env variables
log("")
log("=== SETENV ===")
env_changes = [
    ("jtag", "enable"),
    ("factory_mode", "1"),
    ("EnableSelinux", "permissive"),
    # Try to add ADB to init by modifying initargs
    ("initargs", "init=/init ramoops.pstore_en=1 ramoops.record_size=0x8000 ramoops.console_size=0x4000 rootfstype=ramfs ro.debuggable=1 ro.adb.secure=0"),
]

for var, val in env_changes:
    r = cmd(soc, "setenv %s %s" % (var, val), wait=1)
    log("  setenv %s: %s" % (var, r))

# 5. saveenv with store init done
log("")
log("=== SAVEENV ===")
r = cmd(soc, "saveenv", wait=3)
log("  saveenv: %s" % r)

# 6. Try to list partitions
log("")
log("=== PARTITION INFO ===")
r = cmd(soc, "store list", wait=2)
log("  store list: %s" % r)

r = cmd(soc, "mtdparts", wait=2)
log("  mtdparts: %s" % r)

r = cmd(soc, "printenv", wait=2)
log("  printenv: %s" % r)

# 7. Try to trigger USB gadget mode directly
log("")
log("=== USB GADGET ===")
r = cmd(soc, "setenv bootargs ${initargs} androidboot.hardware=amlogic androidboot.selinux=permissive", wait=1)
log("  set bootargs: %s" % r)

# Try update command (enters USB burning mode properly)
log("")
log("=== TRY UPDATE MODE ===")
r = cmd(soc, "update", wait=3)
log("  update: %s" % r)

log("")
log("=== FERTIG ===")
log("Checke jetzt lsusb ob ein neues Device auftaucht!")
