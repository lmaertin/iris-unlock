#!/usr/bin/env python3
"""Probe NAND after disk_initial — try to read partition table and dump info."""
import sys
import time
from pyamlboot import pyamlboot

VID, PID = 0x1b8e, 0xc003

def cmd(soc, c, wait=1.5, timeout=1500):
    try:
        soc.bulkCmd(c, read_status=False)
        time.sleep(wait)
        r = bytes(soc.bulkCmdStat(timeout=timeout))
        return r.split(b"\x00")[0]
    except Exception as e:
        return ("FAILED: %s" % e).encode()

def cmd_long(soc, c, wait=3, timeout=5000):
    """For commands that may return longer output."""
    try:
        soc.bulkCmd(c, read_status=False)
        time.sleep(wait)
        chunks = []
        for _ in range(10):
            try:
                r = bytes(soc.bulkCmdStat(timeout=timeout))
                chunks.append(r.split(b"\x00")[0])
                if b"success" in r or b"failed" in r:
                    break
            except:
                break
            time.sleep(0.3)
        return b" | ".join(chunks)
    except Exception as e:
        return ("FAILED: %s" % e).encode()

print("Waiting for burn mode device (plug power now)...")
t0 = time.time()
soc = None
while time.time() - t0 < 300:
    try:
        soc = pyamlboot.AmlogicSoC(VID, PID)
        break
    except Exception:
        time.sleep(0.1)

if not soc:
    sys.exit("Timeout")

print("Connected!")

# Warmup
for i in range(5):
    r = cmd(soc, "version")
    if b"success" in r:
        print("warm-up ok")
        break
    time.sleep(0.5)

# Init storage
r = cmd(soc, "disk_initial 0")
print("disk_initial 0:", r)

# Probe NAND commands
nand_cmds = [
    "nand info",
    "nand device",
    "nand device 0",
    "nand bad",
    "nand dump 0",
    "nand read.raw 0x1000000 0 0x800",
    "amlnf info",
    "amlnf device",
    "amlnf chipinfo",
    "amlnf readboot 0 0x1000000 0 0x200000",
    "store read_partition bootloader 0x1000000 0 0x200000",
    "store read bootloader 0x1000000 0 0x200000",
    "store dtb read 0x1000000",
    "mtdparts",
    "mtdparts default",
    "mtd list",
]

print("\n--- NAND probing ---")
for c in nand_cmds:
    r = cmd(soc, c, wait=2)
    decoded = r.decode('latin-1', errors='replace').strip()
    print("  %-50s -> %s" % (c, decoded[:300]))

# Try to use pyamlboot's native methods
print("\n--- pyamlboot native methods ---")
for attr in dir(soc):
    if not attr.startswith('_') and attr not in ('identify', 'bulkCmd', 'bulkCmdStat', 'readSimpleMemory', 'writeSimpleMemory'):
        print("  method:", attr)

# Try reading first 256 bytes of NAND at DRAM address after nand read
print("\n--- Attempting NAND read to DRAM ---")
r = cmd(soc, "nand read 0x1000000 0 0x1000", wait=3)
print("nand read 0x1000000 0 0x1000:", r)

if b"success" in r or b"FAILED" not in r:
    try:
        data = bytes(soc.readSimpleMemory(0x1000000, 64))
        print("DRAM @ 0x1000000 (first 64 bytes):", data.hex())
        print("ASCII:", data.split(b"\x00")[0][:60])
    except Exception as e:
        print("readSimpleMemory failed:", e)

# Also try reading SRAM region (should be safe)
print("\n--- SRAM reads (safe region) ---")
for addr in [0x10000, 0xd9000000, 0xd9040000, 0xffd00000]:
    try:
        data = bytes(soc.readSimpleMemory(addr, 32))
        print("  0x%08X: %s" % (addr, data.hex()))
    except Exception as e:
        print("  0x%08X: FAILED (%s)" % (addr, e))
