#!/usr/bin/env python3
"""Set bootcmd=fastboot so device boots into fastboot mode.
Reversible: catch in USB burn mode and setenv bootcmd 'run storeboot'."""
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

log("=== FASTBOOT MODUS SETZEN ===")
log("Device bootet nach Reboot in Fastboot statt Linux.")
log("Rueckgaengig: USB burn mode -> setenv bootcmd 'run storeboot' -> saveenv")
log("")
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

# Set bootcmd to fastboot
log("")
log("--- Setze bootcmd=fastboot ---")
r = cmd(soc, "setenv bootcmd fastboot", wait=1)
log("  setenv bootcmd fastboot: %s" % r)

if b"success" not in r:
    log("FEHLER: setenv fehlgeschlagen, breche ab!")
    sys.exit(1)

# Save
log("")
log("--- Speichere ---")
r = cmd(soc, "saveenv", wait=3)
log("  saveenv: %s" % r)

if b"success" not in r:
    log("WARNUNG: saveenv nicht success!")

# Verify in DRAM
log("")
log("--- Verifikation ---")
for addr in range(0x1eca5f00, 0x1eca6100, 64):
    try:
        data = bytes(soc.readSimpleMemory(addr, 64))
        if b"bootcmd" in data:
            idx = data.index(b"bootcmd")
            log("  bootcmd @ 0x%08x: %s" % (addr + idx, repr(data[idx:idx+32])))
        if b"fastboot" in data:
            idx = data.index(b"fastboot")
            log("  fastboot @ 0x%08x: %s" % (addr + idx, repr(data[idx:idx+32])))
    except:
        pass

log("")
log("=== FERTIG ===")
log("Jetzt Strom ab/an stecken.")
log("Device sollte als Fastboot-Device erscheinen (VID 1b8e oder 18d1).")
log("Pruefen mit: lsusb | grep -iE 'fastboot|Google|18d1|1b8e'")
log("")
log("RUECKGAENGIG: Im USB burn mode (Strom an/aus schnell):")
log("  sudo python3 -c \"")
log("  from pyamlboot import pyamlboot; import time")
log("  soc = pyamlboot.AmlogicSoC(0x1b8e, 0xc003)")
log("  soc.identify()")
log("  soc.bulkCmd('setenv bootcmd run storeboot', read_status=False)")
log("  time.sleep(1); soc.bulkCmdStat(timeout=2000)")
log("  soc.bulkCmd('saveenv', read_status=False)")
log("  time.sleep(2); print(soc.bulkCmdStat(timeout=2000))")
log("  \"")
