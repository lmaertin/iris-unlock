#!/usr/bin/env python3
"""Brute-force USB poller — polls every 20ms, auto-connects, runs all probes."""
import sys
import time
from pyamlboot import pyamlboot

VID, PID = 0x1b8e, 0xc003
POLL_MS = 0.02  # 20ms = 50 polls/sec

def log(msg):
    print("[%s] %s" % (time.strftime("%H:%M:%S"), msg), flush=True)

def cmd(soc, c, wait=1.0):
    for att in range(3):
        try:
            soc.bulkCmd(c, read_status=False)
            time.sleep(wait)
            try:
                r = bytes(soc.bulkCmdStat(timeout=500)).split(b"\x00")[0]
            except:
                r = b"(no reply)"
            if b"success" in r or b"failed" in r or att == 2:
                return r
            time.sleep(0.2)
        except Exception as e:
            if "disconnected" in str(e).lower() or "no such device" in str(e).lower():
                return b"DISCONNECTED"
            time.sleep(0.2)
    return b"(send-failed)"

attempt = 0
log("=== BRUTE-FORCE USB POLLER ===")
log("Pollt alle 20ms. Einfach Strom ab/an stecken, beliebig oft.")
log("Ctrl-C zum Beenden.")
log("")

while True:
    try:
        soc = pyamlboot.AmlogicSoC(VID, PID)
        soc.identify()
        attempt += 1
        log(">>> DEVICE GEFUNDEN (Versuch #%d) <<<" % attempt)

        # Warm-up
        ok = False
        for i in range(5):
            r = cmd(soc, "version")
            if b"success" in r:
                log("  warm-up OK (try %d)" % (i+1))
                ok = True
                break
            if b"DISCONNECTED" in r:
                log("  DISCONNECTED bei warm-up")
                break
            time.sleep(0.3)

        if not ok:
            log("  warm-up fehlgeschlagen, warte auf naechsten Boot...")
            time.sleep(2)
            continue

        # Probe commands
        for var in ("factory_mode", "bootcmd", "upgrade_step", "bootargs"):
            r = cmd(soc, "getenv %s" % var, wait=0.5)
            log("  getenv %s: %s" % (var, r.decode('latin-1', errors='replace').strip()))
            if b"DISCONNECTED" in r:
                break

        # disk_initial
        r = cmd(soc, "disk_initial 0", wait=1.5)
        log("  disk_initial 0: %s" % r.decode('latin-1', errors='replace').strip())

        # nand info
        if b"DISCONNECTED" not in r:
            r = cmd(soc, "nand info", wait=1.5)
            log("  nand info: %s" % r.decode('latin-1', errors='replace').strip())

        # Try readMedia
        try:
            data = soc.readMedia(0, 512)
            raw = bytes(data)
            log("  readMedia(0,512): %d bytes, hex: %s" % (len(raw), raw[:32].hex()))
        except Exception as e:
            log("  readMedia: %s" % e)

        # Try SRAM reads
        for addr, desc in [(0xd9000000, "SRAM_A"), (0xd9040000, "SRAM_B")]:
            try:
                data = bytes(soc.readSimpleMemory(addr, 32))
                log("  %s: %s" % (desc, data.hex()))
            except Exception as e:
                log("  %s: %s" % (desc, e))
                if "disconnected" in str(e).lower():
                    break

        log("  --- Versuch #%d fertig, warte auf naechsten Boot... ---" % attempt)
        log("")
        time.sleep(3)

    except KeyboardInterrupt:
        log("Beendet nach %d Verbindungen." % attempt)
        sys.exit(0)
    except Exception:
        time.sleep(POLL_MS)
