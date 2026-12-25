#!/usr/bin/env python3
"""Safe SoC probing via bulkCmd only — no register reads that crash the device."""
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

# Raw identify
try:
    ident = soc.identify()
    if isinstance(ident, str):
        raw = ident.encode('latin-1')
    else:
        raw = bytes(ident)
    print("identify raw hex:", raw.hex())
    print("identify raw bytes:", list(raw))
except Exception as e:
    print("identify error:", e)

# Channel warmup
for i in range(5):
    r = cmd(soc, "version")
    if b"success" in r:
        print("warm-up ok (try %d)" % (i + 1))
        break
    time.sleep(0.5)

# Probe U-Boot commands
commands = [
    "version",
    "getenv boardid",
    "getenv board",
    "getenv serial",
    "getenv model",
    "getenv hostname",
    "getenv partition",
    "getenv bootcmd",
    "getenv bootargs",
    "getenv factory_mode",
    "getenv lock",
    "getenv oem_unlock",
    "getenv fts_enabled",
    "getenv firstboot",
    "getenv upgrade_step",
    "getenv reboot_mode",
    "getenv aml_dt",
    "getenv dtb_mem_addr",
    "getenv platform",
    "getenv variant",
    "getenv chipname",
    "getenv soc",
    "aml_getversion",
    "store",
    "store part",
    "disk_initial 0",
    "amlmmc part 1",
    "nand info",
    "nand device",
]

print("\n--- Probing U-Boot commands ---")
for c in commands:
    r = cmd(soc, c)
    decoded = r.decode('latin-1', errors='replace').strip()
    if decoded and decoded != "success" and not decoded.startswith("FAILED"):
        print("  %-30s -> %s" % (c, decoded[:200]))
    elif decoded == "success":
        print("  %-30s -> (success, no data)" % c)
    else:
        print("  %-30s -> %s" % (c, decoded[:200]))
