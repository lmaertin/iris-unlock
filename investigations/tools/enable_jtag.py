#!/usr/bin/env python3
"""Enable JTAG via U-Boot setenv/saveenv over USB burn mode."""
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

log("=== JTAG AKTIVIEREN ===")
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

# Warm-up
for i in range(5):
    r = cmd(soc, "version", wait=0.5)
    log("  version: %s" % r)
    if b"success" in r:
        log("warm-up OK")
        break
    time.sleep(0.3)

# 1. Read current jtag value
log("")
log("--- Aktueller Status ---")
r = cmd(soc, "getenv jtag", wait=1)
log("  getenv jtag: %s" % r)

# 2. Set jtag=enable
log("")
log("--- Setze jtag=enable ---")
r = cmd(soc, "setenv jtag enable", wait=1)
log("  setenv jtag enable: %s" % r)

# 3. Verify
r = cmd(soc, "getenv jtag", wait=1)
log("  getenv jtag (verify): %s" % r)

# 4. Save to NAND
log("")
log("--- Speichere Environment ---")
r = cmd(soc, "saveenv", wait=3)
log("  saveenv: %s" % r)

# 5. Also try enabling ADB while we're at it
log("")
log("--- Bonus: weitere nuetzliche Variablen ---")

for var, val in [
    ("factory_mode", "1"),
    ("EnableSelinux", "permissive"),
]:
    r = cmd(soc, "setenv %s %s" % (var, val), wait=1)
    log("  setenv %s %s: %s" % (var, val, r))

# Save again
r = cmd(soc, "saveenv", wait=3)
log("  saveenv (final): %s" % r)

# 6. Final verification — read env area in DRAM
log("")
log("--- Verification: DRAM check ---")
try:
    data = bytes(soc.readSimpleMemory(0x1eca5f40, 64))
    if b"jtag" in data:
        idx = data.index(b"jtag")
        log("  jtag in DRAM: %s" % repr(data[idx:idx+32]))
except Exception as e:
    log("  DRAM read error: %s" % e)

# Check if jtag changed
try:
    for addr in range(0x1eca5500, 0x1eca6600, 64):
        data = bytes(soc.readSimpleMemory(addr, 64))
        if b"jtag" in data:
            idx = data.index(b"jtag")
            log("  JTAG @ 0x%08x: %s" % (addr + idx, repr(data[idx:idx+32])))
        if b"factory_mode" in data:
            idx = data.index(b"factory_mode")
            log("  FACTORY_MODE @ 0x%08x: %s" % (addr + idx, repr(data[idx:idx+32])))
except Exception as e:
    log("  scan error: %s" % e)

log("")
log("=== FERTIG ===")
log("Wenn saveenv 'success' war: Strom ab/an und JTAG sollte aktiv sein.")
log("Wenn nicht: U-Boot akzeptiert evtl. keine setenv Befehle in diesem Modus.")
