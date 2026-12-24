#!/usr/bin/env python3
"""Robust SoC probe using luna-unlock's park method + pyamlboot native API."""
import sys
import time
from pyamlboot import pyamlboot

VID, PID = 0x1b8e, 0xc003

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

def cmd(soc, c, wait=1.0):
    for att in range(3):
        try:
            soc.bulkCmd(c, read_status=False)
            time.sleep(wait)
            try:
                r = bytes(soc.bulkCmdStat(timeout=700)).split(b"\x00")[0]
            except:
                r = b"(no reply)"
            if b"success" in r or b"failed" in r or att == 2:
                return r
            time.sleep(0.3)
        except Exception as e:
            if "disconnected" in str(e) or "No such device" in str(e):
                return b"DISCONNECTED"
            time.sleep(0.3)
    return b"(send-failed)"

log("waiting for burn mode (plug power now)...")
soc = park()
if not soc:
    sys.exit("Timeout — no device")
log("parked!")

# Warm-up (critical — first command often fails)
for i in range(5):
    r = cmd(soc, "version")
    if b"success" in r:
        log("warm-up ok (try %d)" % (i + 1))
        break
    if b"DISCONNECTED" in r:
        log("DISCONNECTED during warm-up — check solder joints")
        sys.exit(1)
    time.sleep(0.5)
else:
    log("warm-up failed — continuing anyway")

# Quick getenv probe (known to work from identify3.py)
log("probing environment...")
for var in ("factory_mode", "bootcmd", "upgrade_step"):
    r = cmd(soc, "getenv %s" % var, wait=0.8)
    log("  getenv %s: %s" % (var, r.decode('latin-1', errors='replace').strip()))
    if b"DISCONNECTED" in r:
        sys.exit(1)

# disk_initial
log("initializing storage...")
r = cmd(soc, "disk_initial 0", wait=2)
log("  disk_initial 0: %s" % r.decode('latin-1', errors='replace').strip())
if b"DISCONNECTED" in r:
    sys.exit(1)

# NAND info
r = cmd(soc, "nand info", wait=1.5)
log("  nand info: %s" % r.decode('latin-1', errors='replace').strip())

r = cmd(soc, "nand device", wait=1.5)
log("  nand device: %s" % r.decode('latin-1', errors='replace').strip())

# Try pyamlboot native methods
log("trying pyamlboot native API...")

# getBootAMLC — might tell us about the bootloader format
try:
    result = soc.getBootAMLC()
    log("  getBootAMLC: %s" % repr(result))
except Exception as e:
    log("  getBootAMLC: %s" % e)

# Try tplCommand (sends to TPL stage if loaded)
try:
    soc.tplCommand(b"printenv")
    time.sleep(2)
    r = soc.tplStat()
    log("  tplCommand printenv: %s" % repr(bytes(r)[:200]))
except Exception as e:
    log("  tplCommand: %s" % e)

# Try readMedia — the proper burn mode way to read storage
log("trying readMedia (NAND read via burn protocol)...")
try:
    # readMedia(offset, length) - reads from the boot media
    data = soc.readMedia(0, 512)
    log("  readMedia(0, 512): %d bytes" % len(bytes(data)))
    raw = bytes(data)
    log("  first 64 bytes hex: %s" % raw[:64].hex())
    log("  ASCII: %s" % repr(raw[:64].split(b"\x00")[0]))
except Exception as e:
    log("  readMedia: %s" % e)

# Try reading a larger chunk from offset 0
try:
    data = soc.readMedia(0, 4096)
    raw = bytes(data)
    log("  readMedia(0, 4096): %d bytes" % len(raw))
    # Look for magic bytes
    for off in range(0, min(len(raw), 4096), 16):
        chunk = raw[off:off+16]
        printable = sum(32 <= c < 127 for c in chunk)
        if printable > 8 or chunk[:4] in (b"AMLC", b"@AML", b"\x40AML", b"UBI#", b"UBI!", b"\x55\xaa"):
            log("  offset 0x%04x: %s  %s" % (off, chunk.hex(), repr(chunk)))
except Exception as e:
    log("  readMedia(0,4096): %s" % e)

# SRAM read at safe known Amlogic boot ROM locations
log("reading SRAM...")
safe_addrs = [
    (0xd9000000, "SRAM A base"),
    (0xd9040000, "SRAM B base"),
    (0xd9080000, "SRAM C base"),
    (0x10000000, "DRAM base (if init)"),
]
for addr, desc in safe_addrs:
    try:
        data = bytes(soc.readSimpleMemory(addr, 32))
        log("  0x%08X (%s): %s" % (addr, desc, data.hex()))
    except Exception as e:
        log("  0x%08X (%s): %s" % (addr, desc, e))
        if "disconnected" in str(e).lower() or "No such device" in str(e):
            log("  (device disconnected — stopping)")
            sys.exit(1)

log("done!")
