#!/usr/bin/env python3
"""Mega dump: DRAM env, printenv, NAND bootloader, partition table."""
import sys
import time
import os
from pyamlboot import pyamlboot

VID, PID = 0x1b8e, 0xc003
OUTDIR = "/home/lukas/luna-unlock/dumps"
os.makedirs(OUTDIR, exist_ok=True)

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

def dump_range(soc, start, end, label, chunk=64):
    """Dump a DRAM range to file and return the data."""
    size = end - start
    log("  Dump %s: 0x%08x-0x%08x (%d KB)..." % (label, start, end, size // 1024))
    buf = bytearray()
    addr = start
    t0 = time.time()
    while addr < end:
        data = rd(soc, addr, chunk)
        if data is None:
            buf += b"\x00" * chunk
        else:
            buf += data
        if (addr - start) % 0x10000 == 0 and addr > start:
            log("    0x%08x (%d%%)" % (addr, (addr - start) * 100 // size))
        addr += chunk
    elapsed = time.time() - t0
    fname = os.path.join(OUTDIR, "%s.bin" % label)
    with open(fname, "wb") as f:
        f.write(buf)
    log("  -> %s (%d KB in %.1fs)" % (fname, len(buf) // 1024, elapsed))
    return buf

log("=== MEGA DUMP ===")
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

# Init storage
log("")
log("=== STORAGE INIT ===")
cmd(soc, "store init 1", wait=3)
cmd(soc, "store disprotect", wait=2)
log("  done")

# ============================================================
# 1. DRAM ENV DUMP — full env hash table area
# ============================================================
log("")
log("=== 1. DRAM ENV AREA ===")
env_data = dump_range(soc, 0x1ec90000, 0x1ecf0000, "dram_env_384k")

# Extract all strings
log("  Strings im Env-Bereich:")
strings = []
current = bytearray()
for i, b in enumerate(env_data):
    if 32 <= b < 127:
        current.append(b)
    else:
        if len(current) >= 3:
            addr = 0x1ec90000 + i - len(current)
            s = bytes(current).decode('ascii', errors='replace')
            strings.append((addr, s))
        current = bytearray()

with open(os.path.join(OUTDIR, "env_strings.txt"), "w") as f:
    for addr, s in strings:
        f.write("0x%08x: %s\n" % (addr, s))
        if len(s) > 3:
            log("    0x%08x: %s" % (addr, s))
log("  -> %d Strings gespeichert" % len(strings))

# ============================================================
# 2. PRINTENV via DRAM capture
# ============================================================
log("")
log("=== 2. PRINTENV DRAM CAPTURE ===")
# Read a DRAM snapshot before printenv
pre = rd(soc, 0x01080000, 64)
# Run printenv — output goes to console buffer in DRAM
cmd(soc, "printenv", wait=2)
# Scan DRAM for printenv output (U-Boot console buffer)
# Common locations: loadaddr area (0x01080000), or stdout buffer
for base_name, base_addr, size in [
    ("printenv_loadaddr", 0x01080000, 0x20000),
    ("printenv_low", 0x00100000, 0x20000),
    ("printenv_text", 0x01000000, 0x40000),
]:
    buf = dump_range(soc, base_addr, base_addr + size, base_name, chunk=64)
    # Check if it contains env-like strings
    if b"bootcmd=" in buf or b"baudrate=" in buf or b"bootdelay=" in buf:
        log("  >>> PRINTENV OUTPUT GEFUNDEN in %s!" % base_name)

# ============================================================
# 3. NAND DUMP via nand read -> DRAM -> host
# ============================================================
log("")
log("=== 3. NAND DUMP (via nand read) ===")
DRAM_BUF = 0x01080000
NAND_SIZE = 0x800000  # 8 MB — covers bootloader, env, kernel start

for offset_name, nand_off, read_size in [
    ("nand_page0", 0x000000, 0x20000),       # 128K — NAND config + BL2 start
    ("nand_bl2", 0x020000, 0x80000),          # 512K — BL2 area
    ("nand_fip", 0x0A0000, 0x100000),         # 1MB — FIP area
    ("nand_env", 0x1A0000, 0x40000),          # 256K — env partition (typical)
    ("nand_bootloader", 0x000000, 0x400000),  # 4MB — full bootloader area
]:
    log("  %s: NAND 0x%x, %d KB" % (offset_name, nand_off, read_size // 1024))
    r = cmd(soc, "nand read 0x%x 0x%x 0x%x" % (DRAM_BUF, nand_off, read_size), wait=4)
    log("    nand read: %s" % r)
    if b"success" in r:
        buf = dump_range(soc, DRAM_BUF, DRAM_BUF + read_size, offset_name)
        # Quick analysis
        magic = buf[:4]
        if magic == b"@AML":
            log("    -> @AML Amlogic Image!")
        elif magic == b"\xd9\xb4\x00\x20":
            log("    -> Amlogic BL2 Header!")
        elif magic == b"UBI#":
            log("    -> UBI Erase Counter!")
        elif magic == b"UBI!":
            log("    -> UBI Volume Header!")
        elif buf[:8] != b"\x00" * 8:
            log("    -> Magic: %s" % magic.hex())
    elif b"DISCONNECTED" in r:
        log("    DISCONNECTED — stoppe NAND dump")
        break
    else:
        log("    -> fehlgeschlagen, versuche readMedia...")
        try:
            media = bytes(soc.readMedia(nand_off, min(read_size, 0x2000)))
            if len(media) > 0:
                fname = os.path.join(OUTDIR, "%s_media.bin" % offset_name)
                with open(fname, "wb") as f:
                    f.write(media)
                log("    -> readMedia: %d Bytes -> %s" % (len(media), fname))
        except Exception as e:
            log("    -> readMedia auch fehlgeschlagen: %s" % e)

# ============================================================
# 4. NAND DUMP via readMedia (native Boot ROM)
# ============================================================
log("")
log("=== 4. NAND via readMedia (Boot ROM native) ===")
MEDIA_CHUNK = 0x2000  # 8KB
MEDIA_TARGET = 0x200000  # 2MB
media_buf = bytearray()
t0 = time.time()
offset = 0
try:
    while offset < MEDIA_TARGET:
        data = bytes(soc.readMedia(offset, MEDIA_CHUNK))
        if len(data) == 0:
            log("  readMedia returned 0 at 0x%x" % offset)
            break
        media_buf += data
        if offset % 0x40000 == 0:
            log("  readMedia 0x%08x (%d KB)" % (offset, len(media_buf) // 1024))
        offset += MEDIA_CHUNK
except Exception as e:
    log("  readMedia error at 0x%x: %s" % (offset, e))

if len(media_buf) > 0:
    fname = os.path.join(OUTDIR, "nand_readmedia_%dK.bin" % (len(media_buf) // 1024))
    with open(fname, "wb") as f:
        f.write(media_buf)
    log("  -> %s (%d KB in %.1fs)" % (fname, len(media_buf) // 1024, time.time() - t0))
else:
    log("  -> readMedia liefert keine Daten")

# ============================================================
# 5. DRAM full bootloader area
# ============================================================
log("")
log("=== 5. DRAM BOOTLOADER AREA ===")
dump_range(soc, 0x01000000, 0x01200000, "dram_bootloader_2M")

# ============================================================
# 6. Key DRAM areas
# ============================================================
log("")
log("=== 6. WEITERE DRAM BEREICHE ===")
for name, start, end in [
    ("dram_dtb", 0x01000000, 0x01040000),         # DTB area (dtb_mem_addr)
    ("dram_fdt_high", 0x20000000, 0x20040000),     # fdt_high area
    ("sram_bl2", 0xFFFA0000, 0xFFFB0000),          # SRAM BL2 area (if accessible)
    ("sram_low", 0x00010000, 0x00020000),           # Low SRAM
]:
    buf = dump_range(soc, start, end, name)
    if buf and buf != bytearray(len(buf)):
        log("    -> hat Daten!")
    else:
        log("    -> leer/null")

# ============================================================
# Summary
# ============================================================
log("")
log("=== ZUSAMMENFASSUNG ===")
log("Dumps gespeichert in: %s" % OUTDIR)
for f in sorted(os.listdir(OUTDIR)):
    fpath = os.path.join(OUTDIR, f)
    log("  %s (%d KB)" % (f, os.path.getsize(fpath) // 1024))

log("")
log("=== FERTIG ===")
