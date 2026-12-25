#!/usr/bin/env python3
"""Deeper SoC identification via burn mode register reads."""
import sys
import time
import struct
from pyamlboot import pyamlboot

VID, PID = 0x1b8e, 0xc003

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
    sys.exit("Timeout — no device found")

print("Connected!")

# Raw identify bytes
try:
    ident = soc.identify()
    print("identify() repr:", repr(ident))
    if hasattr(ident, '__len__'):
        print("identify() hex:", ident.hex() if isinstance(ident, (bytes, bytearray)) else bytes(ident).hex())
except Exception as e:
    print("identify() error:", e)

# Read chip ID registers - try several known Amlogic base addresses
chip_id_addrs = [
    (0xC8100000, "cbus base (old)"),
    (0xC883C000, "assist hw rev (GX)"),
    (0xC11081A8, "metal rev (old)"),
    (0xFF800000, "HIU base (AXG/A113X)"),
    (0xFF800220, "HIU chip family (AXG)"),
    (0xFF63C000, "assist hw rev (AXG)"),
    (0xFF634400, "AO SEC (AXG)"),
    (0xFF634440, "AO SEC chip id (AXG)"),
    (0xFF634444, "AO SEC chip id+4 (AXG)"),
    (0xFF634448, "AO SEC chip id+8 (AXG)"),
    (0xFF63444C, "AO SEC chip id+C (AXG)"),
    (0xFE002000, "SYSCTRL chip id (S4/C3)"),
]

print("\n--- Reading hardware registers ---")
for addr, desc in chip_id_addrs:
    try:
        data = bytes(soc.readSimpleMemory(addr, 16))
        vals = struct.unpack("<IIII", data)
        print("0x%08X (%s): %s  [%08x %08x %08x %08x]" % (
            addr, desc, data.hex(), vals[0], vals[1], vals[2], vals[3]))
    except Exception as e:
        print("0x%08X (%s): FAILED (%s)" % (addr, desc, e))

# Try to get printenv with longer timeout and multiple reads
print("\n--- printenv attempt ---")
try:
    soc.bulkCmd("printenv", read_status=False)
    time.sleep(2)
    for i in range(5):
        try:
            r = bytes(soc.bulkCmdStat(timeout=2000))
            text = r.split(b"\x00")[0]
            if text and len(text) > 10:
                print("printenv chunk %d (%d bytes): %s" % (i, len(text), text[:1000]))
            else:
                print("printenv chunk %d: %s" % (i, repr(text)))
        except Exception as e:
            print("printenv read %d: %s" % (i, e))
            break
        time.sleep(0.3)
except Exception as e:
    print("printenv send failed:", e)

# Try DRAM scan for any env-like strings in a wider range
print("\n--- Quick DRAM scan for env strings ---")
ranges = [
    (0x01000000, 0x01100000),
    (0x10000000, 0x10100000),
    (0x1e000000, 0x1e100000),
    (0x1ec00000, 0x1ed00000),
    (0x20000000, 0x20100000),
    (0x40000000, 0x40100000),
]
for lo, hi in ranges:
    hits = 0
    for a in range(lo, hi, 0x4000):
        try:
            b = bytes(soc.readSimpleMemory(a, 64))
            printable = sum(32 <= c < 127 for c in b)
            if printable > 40 and b"=" in b:
                hits += 1
                if hits <= 3:
                    print("  0x%08X: %s" % (a, b.split(b"\x00")[0][:120]))
        except:
            break
    print("  0x%08X-0x%08X: %d env-like hits" % (lo, hi, hits))
