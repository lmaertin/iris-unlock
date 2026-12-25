#!/usr/bin/env python3
"""Verify if env changes persisted after reboot."""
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

log("=== ENV VERIFY nach Reboot ===")
log("Strom ab/an stecken...")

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

# Scan env area for our new variables
log("")
log("--- Suche nach gesetzten Variablen ---")
needles = [b"jtag", b"factory_mode", b"EnableSelinux"]

for addr in range(0x1eca4000, 0x1ecb0000, 64):
    try:
        data = bytes(soc.readSimpleMemory(addr, 64))
        for n in needles:
            if n in data:
                idx = data.index(n)
                # read more context
                end = data.find(b"\x00", idx)
                s = data[idx:end if end != -1 else idx+32]
                log("  0x%08x: %s" % (addr + idx, repr(s)))
    except:
        break

# Also try getenv for each
log("")
log("--- getenv Abfragen ---")
for var in ["jtag", "factory_mode", "EnableSelinux", "bootcmd", "lock"]:
    r = cmd(soc, "getenv %s" % var, wait=1)
    log("  %s = %s" % (var, r))

log("")
log("Fertig!")
