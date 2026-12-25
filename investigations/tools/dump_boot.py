#!/usr/bin/env python3
"""Dump boot partition via U-Boot imgread through USB burn mode."""
import sys
import time
import os
from pyamlboot import pyamlboot

VID, PID = 0x1b8e, 0xc003
OUTDIR = "/home/lukas/luna-unlock/dumps"
LOADADDR = 0x01080000
CHUNK = 64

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

def rd(soc, addr, size=64):
    try:
        return bytes(soc.readSimpleMemory(addr, size))
    except:
        return None

def dump_dram(soc, start, size, label):
    log("  Dumpe %s: 0x%08x, %d KB..." % (label, start, size // 1024))
    buf = bytearray()
    t0 = time.time()
    addr = start
    end = start + size
    while addr < end:
        data = rd(soc, addr, CHUNK)
        if data is None:
            buf += b"\x00" * CHUNK
        else:
            buf += data
        if (addr - start) % 0x40000 == 0 and addr > start:
            pct = (addr - start) * 100 // size
            speed = len(buf) / (time.time() - t0) / 1024
            log("    %d%% (%d KB, %.0f KB/s)" % (pct, len(buf) // 1024, speed))
        addr += CHUNK
    elapsed = time.time() - t0
    fname = os.path.join(OUTDIR, "%s.bin" % label)
    with open(fname, "wb") as f:
        f.write(buf)
    log("  -> %s (%d KB in %.1fs, %.0f KB/s)" % (fname, len(buf) // 1024, elapsed, len(buf) / elapsed / 1024))
    return buf

log("=== BOOT PARTITION DUMP ===")
log("Strom ab/an stecken (USB burn mode, nicht Fastboot!)...")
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

for i in range(5):
    r = cmd(soc, "version", wait=0.5)
    if b"success" in r:
        log("warm-up OK")
        break
    time.sleep(0.3)

# Init storage
log("")
log("=== STORAGE INIT ===")
cmd(soc, "store init 1", wait=3)
cmd(soc, "store disprotect", wait=2)

# Try imgread for each important partition
log("")
log("=== PARTITION DUMPS ===")

for part_name, max_size in [
    ("boot", 0x200000),        # 2 MB first (boot image header + kernel start)
    ("recovery", 0x200000),    # 2 MB
    ("misc", 0x10000),         # 64 KB (boot control block)
]:
    log("")
    log("--- %s ---" % part_name)

    # Try imgread first (understands Amlogic partition table)
    r = cmd(soc, "imgread kernel %s 0x%x" % (part_name, LOADADDR), wait=4)
    log("  imgread kernel %s: %s" % (part_name, r))

    if b"success" in r:
        # Read first 64 bytes to check header
        header = rd(soc, LOADADDR, 64)
        if header:
            log("  Header: %s" % header[:16].hex())
            # Android boot image magic
            if header[:8] == b"ANDROID!":
                log("  >>> ANDROID BOOT IMAGE GEFUNDEN!")
                # Parse header
                import struct
                kernel_size = struct.unpack_from('<I', header, 8)[0]
                kernel_addr = struct.unpack_from('<I', header, 12)[0]
                ramdisk_size = struct.unpack_from('<I', header, 16)[0]
                ramdisk_addr = struct.unpack_from('<I', header, 20)[0]
                page_size = struct.unpack_from('<I', header, 36)[0]
                log("  Kernel: %d bytes @ 0x%x" % (kernel_size, kernel_addr))
                log("  Ramdisk: %d bytes @ 0x%x" % (ramdisk_size, ramdisk_addr))
                log("  Page size: %d" % page_size)
                # Total image size
                total = page_size + kernel_size + ramdisk_size + page_size * 2
                total = ((total + page_size - 1) // page_size) * page_size
                log("  Total image: ~%d KB" % (total // 1024))
                max_size = min(total + page_size, 32 * 1024 * 1024)  # Cap at 32 MB
            elif header[:4] == b"\xd9\xb4\x00\x20":
                log("  >>> Amlogic BL2 Header")

        buf = dump_dram(soc, LOADADDR, max_size, part_name)

        # Quick string scan
        strings_found = 0
        current = bytearray()
        for i, b in enumerate(buf[:min(len(buf), 0x10000)]):
            if 32 <= b < 127:
                current.append(b)
            else:
                if len(current) >= 8:
                    if strings_found < 20:
                        log("    0x%06x: %s" % (i - len(current), bytes(current).decode('ascii', errors='replace')))
                    strings_found += 1
                current = bytearray()
        log("  Strings in erstem 64 KB: %d" % strings_found)
        continue

    # Fallback: try store read
    r = cmd(soc, "store read 0x%x %s 0 0x%x" % (LOADADDR, part_name, max_size), wait=4)
    log("  store read %s: %s" % (part_name, r))

    if b"success" in r:
        buf = dump_dram(soc, LOADADDR, max_size, part_name)
        continue

    log("  -> %s konnte nicht gelesen werden" % part_name)

# Also try to read the partition table
log("")
log("=== PARTITION TABLE ===")
r = cmd(soc, "store part", wait=2)
log("  store part: %s" % r)

# Try mtdparts for partition info
r = cmd(soc, "mtdparts default", wait=2)
log("  mtdparts default: %s" % r)

log("")
log("=== FERTIG ===")
log("Boot-Image in /home/lukas/luna-unlock/dumps/ pruefen!")
