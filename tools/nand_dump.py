#!/usr/bin/env python3
"""Read NAND via bulkCmd 'nand read' into DRAM, then readSimpleMemory to host."""
import sys
import time
from pyamlboot import pyamlboot

VID, PID = 0x1b8e, 0xc003
DRAM_BUF = 0x1ec00000  # known-good DRAM address (luna-unlock reads here)

def log(msg):
    print("[%s] %s" % (time.strftime("%H:%M:%S"), msg), flush=True)

def park(wait_s=300):
    t0 = time.time()
    while time.time() - t0 < wait_s:
        try:
            c = pyamlboot.AmlogicSoC(VID, PID)
            c.identify()
            return c
        except Exception:
            time.sleep(0.05)
    return None

def cmd(soc, c, wait=1.5):
    for att in range(3):
        try:
            soc.bulkCmd(c, read_status=False)
            time.sleep(wait)
            try:
                r = bytes(soc.bulkCmdStat(timeout=1500)).split(b"\x00")[0]
            except:
                r = b"(no reply)"
            if b"success" in r or b"failed" in r or att == 2:
                return r
            time.sleep(0.3)
        except Exception as e:
            if "disconnected" in str(e).lower() or "No such device" in str(e):
                return b"DISCONNECTED"
            time.sleep(0.3)
    return b"(send-failed)"

def rd(soc, addr, size):
    try:
        return bytes(soc.readSimpleMemory(addr, size))
    except Exception as e:
        return None

log("waiting for burn mode (plug power now)...")
soc = park()
if not soc:
    sys.exit("Timeout")
log("parked!")

# Warm-up
for i in range(5):
    r = cmd(soc, "version")
    if b"success" in r:
        log("warm-up ok (try %d)" % (i + 1))
        break
    time.sleep(0.5)

# Init storage
log("initializing storage...")
r = cmd(soc, "disk_initial 0", wait=2)
log("  disk_initial: %s" % r)

r = cmd(soc, "nand info", wait=2)
log("  nand info: %s" % r)

# Step 1: Read NAND offset 0 (bootloader area) into DRAM
NAND_OFFSET = 0
READ_SIZE = 0x10000  # 64KB
log("reading NAND offset 0x%x (%d bytes) to DRAM 0x%x..." % (NAND_OFFSET, READ_SIZE, DRAM_BUF))

r = cmd(soc, "nand read 0x%x 0x%x 0x%x" % (DRAM_BUF, NAND_OFFSET, READ_SIZE), wait=3)
log("  nand read result: %s" % r)

if b"DISCONNECTED" in r:
    log("Device disconnected during nand read")
    sys.exit(1)

# Step 2: Read back from DRAM
log("reading DRAM buffer back to host...")
dump = bytearray()
chunk_size = 64
errors = 0

for offset in range(0, min(READ_SIZE, 0x4000), chunk_size):  # Read first 16KB
    data = rd(soc, DRAM_BUF + offset, chunk_size)
    if data is None:
        errors += 1
        if errors > 5:
            log("too many read errors at offset 0x%x, stopping" % offset)
            break
        dump += b"\x00" * chunk_size
        continue
    dump += data
    if offset == 0:
        log("  first 64 bytes: %s" % data.hex())

log("read %d bytes from DRAM" % len(dump))

# Save to file
outfile = "nand_dump_0x%x.bin" % NAND_OFFSET
with open(outfile, "wb") as f:
    f.write(dump)
log("saved to %s" % outfile)

# Analyze
log("--- Analysis ---")
# Look for magic bytes
if dump[:4] == b"@AML":
    log("  Found @AML header — Amlogic bootloader image!")
elif dump[:4] == b"AMLC":
    log("  Found AMLC header — Amlogic encrypted image!")
elif dump[:2] == b"\x55\xaa":
    log("  Found 0x55AA — MBR/boot sector!")
elif dump[:4] == b"UBI!":
    log("  Found UBI! — UBI volume header!")
elif dump[:4] == b"UBI#":
    log("  Found UBI# — UBI erase counter header!")
elif dump[:4] == b"\xd9\xb4\x00\x20":
    log("  Found Amlogic BL2 header!")
else:
    log("  Magic bytes: %s (hex: %s)" % (repr(dump[:8]), dump[:8].hex()))

# Look for strings
printable_runs = []
current = bytearray()
for i, b in enumerate(dump[:4096]):
    if 32 <= b < 127:
        current.append(b)
    else:
        if len(current) >= 8:
            printable_runs.append((i - len(current), bytes(current)))
        current = bytearray()

if printable_runs:
    log("  Printable strings found:")
    for off, s in printable_runs[:20]:
        log("    0x%04x: %s" % (off, s.decode('ascii', errors='replace')))
else:
    log("  No printable strings in first 4KB")

# Hex dump of first 256 bytes
log("  First 256 bytes hex dump:")
for i in range(0, min(256, len(dump)), 16):
    hexpart = " ".join("%02x" % dump[i+j] for j in range(min(16, len(dump)-i)))
    ascpart = "".join(chr(dump[i+j]) if 32 <= dump[i+j] < 127 else "." for j in range(min(16, len(dump)-i)))
    log("    %04x: %-48s  %s" % (i, hexpart, ascpart))

log("done!")
