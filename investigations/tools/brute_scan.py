#!/usr/bin/env python3
"""Brute-force DRAM scanner — finds factory_mode and any U-Boot env strings."""
import sys
import time
from pyamlboot import pyamlboot

VID, PID = 0x1b8e, 0xc003

def log(msg):
    print("[%s] %s" % (time.strftime("%H:%M:%S"), msg), flush=True)

def rd(soc, addr, size=64):
    for _ in range(3):
        try:
            return bytes(soc.readSimpleMemory(addr, size))
        except Exception as e:
            if "disconnected" in str(e).lower() or "no such device" in str(e).lower():
                raise
            time.sleep(0.05)
    return b""

log("=== BRUTE-FORCE DRAM SCANNER ===")
log("Wartet auf USB burn mode (1b8e:c003)...")
log("Strom an/aus stecken bis Device erkannt wird.")
log("")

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
    try:
        soc.bulkCmd("version", read_status=False)
        time.sleep(0.5)
        r = bytes(soc.bulkCmdStat(timeout=500)).split(b"\x00")[0]
        if b"success" in r:
            log("warm-up OK")
            break
    except:
        time.sleep(0.3)

# Scan ranges — from narrow (likely) to wide (full DRAM)
# luna-unlock hot zone: 0x1ec00000-0x1ed00000
# luna-unlock full zone: 0x1e800000-0x1f000000
# Extended: 0x01000000-0x20000000 (all of lower 512MB DRAM)
NEEDLES = [
    b"factory_mode",
    b"bootcmd",
    b"bootargs",
    b"bootdelay",
    b"preboot",
    b"upgrade_step",
    b"baudrate",
    b"ethaddr",
    b"firstboot",
]

RANGES = [
    ("Hot zone",     0x1ec00000, 0x1ed00000, 0x1000),   # 1MB, 4KB steps
    ("Erweitert",    0x1e800000, 0x1f000000, 0x1000),   # 8MB, 4KB steps
    ("Unteres DRAM", 0x01000000, 0x04000000, 0x4000),   # 48MB, 16KB steps
    ("Mittleres DRAM", 0x04000000, 0x10000000, 0x8000), # 192MB, 32KB steps
    ("Oberes DRAM",  0x10000000, 0x1e800000, 0x8000),   # 232MB, 32KB steps
]

found_addrs = {}
total_reads = 0

for zone_name, lo, hi, step in RANGES:
    zone_size = (hi - lo) // 1024
    log("Scanne %s: 0x%08x - 0x%08x (%d KB, step %d)..." % (zone_name, lo, hi, zone_size, step))
    zone_hits = 0
    a = lo
    try:
        while a < hi:
            chunk = rd(soc, a, 64)
            total_reads += 1
            if not chunk:
                a += step
                continue

            for needle in NEEDLES:
                if needle in chunk:
                    if a not in found_addrs:
                        found_addrs[a] = chunk
                        zone_hits += 1
                        printable = chunk.split(b"\x00")[0] if chunk[0] != 0 else chunk.lstrip(b"\x00").split(b"\x00")[0]
                        log("  >>> HIT @ 0x%08x: %s" % (a, repr(chunk[:64])))

                        # Dense read around hit: 64KB in 64B chunks
                        log("  >>> Dense scan around 0x%08x..." % a)
                        for off in range(-0x2000, 0x2000, 64):
                            try:
                                d = rd(soc, a + off, 64)
                                total_reads += 1
                                if d and sum(32 <= c < 127 for c in d) > 20:
                                    text = d.split(b"\x00")
                                    readable = [t.decode('latin-1') for t in text if len(t) > 3]
                                    if readable:
                                        log("      0x%08x: %s" % (a + off, " | ".join(readable)))
                            except:
                                break

            if total_reads % 500 == 0:
                pct = (a - lo) * 100 // (hi - lo)
                log("  ... %d%% (%d reads, %d hits)" % (pct, total_reads, len(found_addrs)))

            a += step
    except Exception as e:
        log("  FEHLER bei 0x%08x: %s" % (a, e))
        if "disconnected" in str(e).lower():
            log("  Device getrennt! %d Reads, %d Hits total." % (total_reads, len(found_addrs)))
            break

    log("  %s fertig: %d Hits" % (zone_name, zone_hits))
    if zone_hits > 0 and zone_name == "Hot zone":
        log("  Factory mode in Hot zone gefunden! Ueberspringe Rest.")
        break

log("")
log("=== ERGEBNIS ===")
log("Total: %d Memory-Reads, %d Adressen mit U-Boot Env Strings" % (total_reads, len(found_addrs)))
if found_addrs:
    log("Hit-Adressen:")
    for addr in sorted(found_addrs.keys()):
        log("  0x%08x: %s" % (addr, repr(found_addrs[addr][:48])))
else:
    log("KEINE U-Boot Env Strings gefunden im gesamten DRAM.")
    log("Das bedeutet: Device ist wahrscheinlich in reinem Boot-ROM Modus,")
    log("nicht in U-Boot. factory_mode Methode funktioniert hier nicht.")
