#!/usr/bin/env python3
"""Change the lock env variable to unlock fastboot partitions.
lock=10101000 -> lock=10001000 (unlock bit 2)
Also try lock=00000000 (fully unlocked)."""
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

log("=== LOCK VARIABLE AENDERN ===")
log("Wartet auf Device (Strom ab/an)...")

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

# Check current lock value in DRAM
log("")
log("--- Aktuelle lock-Variable ---")
for addr in range(0x1eca6800, 0x1eca6a00, 64):
    try:
        data = bytes(soc.readSimpleMemory(addr, 64))
        if b"lock" in data and b"clock" not in data:
            idx = data.index(b"lock")
            log("  lock @ 0x%08x: %s" % (addr + idx, repr(data[idx:idx+32])))
    except:
        pass

# Set lock to fully unlocked
log("")
log("--- Setze lock=10001000 ---")
r = cmd(soc, "setenv lock 10001000", wait=1)
log("  setenv lock 10001000: %s" % r)

# Also keep bootcmd=fastboot
r = cmd(soc, "setenv bootcmd fastboot", wait=1)
log("  setenv bootcmd fastboot: %s" % r)

# Save
r = cmd(soc, "saveenv", wait=3)
log("  saveenv: %s" % r)

# Verify
log("")
log("--- Verifikation ---")
for addr in range(0x1eca6800, 0x1eca6a00, 64):
    try:
        data = bytes(soc.readSimpleMemory(addr, 64))
        if b"lock" in data and b"clock" not in data:
            idx = data.index(b"lock")
            log("  lock @ 0x%08x: %s" % (addr + idx, repr(data[idx:idx+32])))
    except:
        pass

# Reset device to boot into fastboot with new lock value
log("")
log("--- Reset ---")
r = cmd(soc, "reset", wait=1)
log("  reset: %s" % r)

log("")
log("Device sollte jetzt in Fastboot starten mit lock=10001000")
log("Pruefen: sudo fastboot getvar unlocked")
