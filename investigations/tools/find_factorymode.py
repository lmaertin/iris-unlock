#!/usr/bin/env python3
"""Targeted scan: find 'factory_mode' anywhere in the env DRAM region."""
import sys
import time
from pyamlboot import pyamlboot

VID, PID = 0x1b8e, 0xc003
CHUNK = 64

def log(msg):
    print("[%s] %s" % (time.strftime("%H:%M:%S"), msg), flush=True)

def rd(soc, addr, size=64):
    for _ in range(2):
        try:
            return bytes(soc.readSimpleMemory(addr, size))
        except Exception as e:
            if "disconnected" in str(e).lower():
                raise
            time.sleep(0.03)
    return None

log("=== FACTORY_MODE FINDER ===")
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
    try:
        soc.bulkCmd("version", read_status=False)
        time.sleep(0.5)
        r = bytes(soc.bulkCmdStat(timeout=500)).split(b"\x00")[0]
        if b"success" in r:
            log("warm-up OK")
            break
    except:
        time.sleep(0.3)

# FULL read of 0x1ec90000-0x1ecb0000 (128KB around the known hit at 0x1eca6000)
# This reads EVERY 64 bytes, no sampling
LO = 0x1ec90000
HI = 0x1ecb0000
SIZE = HI - LO

log("Lese komplett 0x%x - 0x%x (%d KB)..." % (LO, HI, SIZE // 1024))

buf = bytearray()
reads = 0
t0 = time.time()

try:
    addr = LO
    while addr < HI:
        data = rd(soc, addr, CHUNK)
        if data is None:
            buf += b"\x00" * CHUNK
        else:
            buf += data
        reads += 1
        if reads % 512 == 0:
            log("  0x%08x (%d%%)" % (addr, (addr - LO) * 100 // SIZE))
        addr += CHUNK
except Exception as e:
    log("FEHLER bei 0x%08x: %s" % (addr, e))

elapsed = time.time() - t0
log("Gelesen: %d Bytes in %.1fs (%d reads)" % (len(buf), elapsed, reads))

# Search for factory_mode
log("")
log("=== SUCHE: factory_mode ===")
needle = b"factory_mode"
pos = 0
found = 0
while True:
    idx = buf.find(needle, pos)
    if idx == -1:
        break
    found += 1
    abs_addr = LO + idx
    # Show context: 32 bytes before and 64 bytes after
    ctx_start = max(0, idx - 32)
    ctx_end = min(len(buf), idx + 64)
    context = buf[ctx_start:ctx_end]
    log("  HIT #%d @ 0x%08x" % (found, abs_addr))
    log("    Raw: %s" % context.hex())
    # Extract null-terminated string starting at the hit
    end = buf.find(b"\x00", idx)
    if end == -1:
        end = idx + 64
    s = buf[idx:end]
    log("    String: %s" % repr(s))
    # Check for value
    if b"=" in s:
        log("    >>> WERT: %s" % s.decode('latin-1', errors='replace'))
    pos = idx + 1

if found == 0:
    log("  factory_mode NICHT gefunden in 0x%x-0x%x" % (LO, HI))
    log("")
    log("=== Erweitere Suche auf 0x1e800000-0x1f000000 ===")

    # Wider scan with 256-byte steps
    LO2, HI2 = 0x1e800000, 0x1f000000
    log("Sampling 0x%x-0x%x (step 256)..." % (LO2, HI2))
    try:
        addr = LO2
        while addr < HI2:
            data = rd(soc, addr, CHUNK)
            if data and needle in data:
                abs_addr = addr + data.index(needle)
                end = data.find(b"\x00", data.index(needle))
                s = data[data.index(needle):end if end != -1 else len(data)]
                log("  HIT @ 0x%08x: %s" % (abs_addr, repr(s)))
                found += 1
            addr += 256
    except Exception as e:
        log("  FEHLER: %s" % e)

log("")
log("=== ALLE STRINGS im Bereich 0x1eca0000-0x1ecb0000 ===")
# Dump all readable strings from the env area
scan_lo = 0x1eca0000 - LO
scan_hi = min(0x1ecb0000 - LO, len(buf))
current = bytearray()
strings = []
for i in range(scan_lo, scan_hi):
    if i >= len(buf):
        break
    b = buf[i]
    if 32 <= b < 127:
        current.append(b)
    else:
        if len(current) >= 4:
            strings.append((LO + i - len(current), bytes(current)))
        current = bytearray()

log("Gefundene Strings (%d):" % len(strings))
for addr, s in strings:
    log("  0x%08x: %s" % (addr, s.decode('ascii', errors='replace')))

log("")
log("Fertig! factory_mode %s" % ("GEFUNDEN (%dx)" % found if found else "NICHT GEFUNDEN"))
