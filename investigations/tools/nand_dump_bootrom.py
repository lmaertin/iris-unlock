#!/usr/bin/env python3
"""NAND dump via Boot ROM native readMedia — no U-Boot needed."""
import sys
import time
import os
from pyamlboot import pyamlboot

VID, PID = 0x1b8e, 0xc003
OUTDIR = "/home/lukas/luna-unlock/nand_dumps"
CHUNK = 0x2000       # 8KB per read (Boot ROM limit)
TARGET = 0x400000    # 4MB — covers BL2 + FIP + first partitions
POLL_MS = 0.02

def log(msg):
    print("[%s] %s" % (time.strftime("%H:%M:%S"), msg), flush=True)

os.makedirs(OUTDIR, exist_ok=True)

log("=== NAND DUMP via Boot ROM ===")
log("Pollt USB alle 20ms. Strom an/aus stecken.")
log("Liest %d MB NAND in %d KB Chunks." % (TARGET // (1024*1024), CHUNK // 1024))
log("")

# Park
log("Warte auf Device...")
while True:
    try:
        soc = pyamlboot.AmlogicSoC(VID, PID)
        soc.identify()
        log(">>> DEVICE GEFUNDEN <<<")
        break
    except KeyboardInterrupt:
        sys.exit(0)
    except:
        time.sleep(POLL_MS)

# Try readMedia in a loop — read as much as possible before disconnect
dump = bytearray()
offset = 0
errors = 0
t0 = time.time()

log("Starte NAND-Dump ab Offset 0...")
while offset < TARGET:
    try:
        data = bytes(soc.readMedia(offset, CHUNK))
        if len(data) == 0:
            log("  readMedia returned 0 bytes at 0x%x" % offset)
            errors += 1
            if errors > 10:
                break
            time.sleep(0.1)
            continue
        dump += data
        errors = 0

        if offset == 0:
            log("  Erste 32 Bytes: %s" % data[:32].hex())
            if data[:4] == b"\x00\x00\x00\x00":
                log("  WARNUNG: Nur Nullen — readMedia liefert evtl. keine echten Daten")

        if offset % 0x40000 == 0:  # Progress every 256KB
            elapsed = time.time() - t0
            speed = len(dump) / elapsed / 1024 if elapsed > 0 else 0
            log("  0x%08x (%d KB gelesen, %.1f KB/s)" % (offset, len(dump)//1024, speed))

        offset += CHUNK

    except Exception as e:
        elapsed = time.time() - t0
        log("  FEHLER bei 0x%08x nach %.1fs: %s" % (offset, elapsed, e))
        if "disconnected" in str(e).lower() or "no such device" in str(e).lower():
            log("  Device getrennt!")
            break
        errors += 1
        if errors > 10:
            log("  Zu viele Fehler, stoppe.")
            break
        time.sleep(0.1)

elapsed = time.time() - t0
log("")
log("=== DUMP ERGEBNIS ===")
log("%d Bytes (%d KB) in %.1f Sekunden gelesen" % (len(dump), len(dump)//1024, elapsed))

if len(dump) == 0:
    log("Keine Daten — readMedia funktioniert nicht im Boot-ROM dieses Geraets.")
    sys.exit(1)

# Save
outfile = os.path.join(OUTDIR, "nand_%dK.bin" % (len(dump)//1024))
with open(outfile, "wb") as f:
    f.write(dump)
log("Gespeichert: %s" % outfile)

# Analyze
log("")
log("=== ANALYSE ===")

# Check if all zeros
if dump == bytearray(len(dump)):
    log("WARNUNG: Dump besteht nur aus Nullen!")
    sys.exit(1)

# Magic bytes
magic = dump[:4]
if magic == b"@AML":
    log("@AML Header — Amlogic Bootloader Image")
elif magic == b"AMLC":
    log("AMLC Header — Amlogic verschluesseltes Image")
elif magic == b"\xd9\xb4\x00\x20" or magic == b"\xd9\xb4\x00\x10":
    log("Amlogic BL2 Header erkannt!")
elif magic == b"UBI!":
    log("UBI Volume Header")
elif magic == b"UBI#":
    log("UBI Erase Counter Header")
elif magic[:2] == b"\x55\xaa":
    log("MBR/Boot Sektor")
else:
    log("Magic Bytes: %s (hex: %s)" % (repr(magic), magic.hex()))

# nand_page0 structure check (Amlogic NAND boot config)
# nand_setup at offset 0: id, cfg, id2, reserved, page_list_size, ...
if len(dump) >= 32:
    log("nand_page0 Kandidat:")
    log("  Bytes 0-7:   %s" % dump[:8].hex())
    log("  Bytes 8-15:  %s" % dump[8:16].hex())
    log("  Bytes 16-23: %s" % dump[16:24].hex())
    log("  Bytes 24-31: %s" % dump[24:32].hex())

# Hex dump first 512 bytes
log("")
log("Hex-Dump erste 512 Bytes:")
for i in range(0, min(512, len(dump)), 16):
    h = " ".join("%02x" % dump[i+j] for j in range(min(16, len(dump)-i)))
    a = "".join(chr(dump[i+j]) if 32 <= dump[i+j] < 127 else "." for j in range(min(16, len(dump)-i)))
    log("  %06x: %-48s %s" % (i, h, a))

# Scan for strings in entire dump
log("")
log("String-Scan im gesamten Dump:")
current = bytearray()
strings_found = 0
for i, b in enumerate(dump):
    if 32 <= b < 127:
        current.append(b)
    else:
        if len(current) >= 8:
            s = bytes(current).decode('ascii', errors='replace')
            log("  0x%06x: %s" % (i - len(current), s))
            strings_found += 1
            if strings_found >= 100:
                log("  ... (>100 Strings, gestoppt)")
                break
        current = bytearray()

log("")
log("Fertig! %d Strings gefunden." % strings_found)
