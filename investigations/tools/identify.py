#!/usr/bin/env python3
"""Identify the Amlogic SoC and dump basic info via burn mode."""
import sys
import time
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

# Identify
try:
    ident = soc.identify()
    print("identify():", ident)
except Exception as e:
    print("identify() failed:", e)

# Board ID
try:
    bid = soc.board_id()
    print("board_id():", bid)
except Exception as e:
    print("board_id() failed:", e)

# Try version command
try:
    soc.bulkCmd("version", read_status=False)
    time.sleep(1)
    r = bytes(soc.bulkCmdStat(timeout=700)).split(b"\x00")[0]
    print("version:", r)
except Exception as e:
    print("version failed:", e)

# Try getenv for key variables
for var in ("factory_mode", "bootcmd", "bootargs", "ethaddr", "board"):
    try:
        soc.bulkCmd("getenv %s" % var, read_status=False)
        time.sleep(1)
        r = bytes(soc.bulkCmdStat(timeout=700)).split(b"\x00")[0]
        print("getenv %s: %s" % (var, r))
    except Exception as e:
        print("getenv %s failed: %s" % (var, e))

# Try printenv (might give us everything)
try:
    soc.bulkCmd("printenv", read_status=False)
    time.sleep(2)
    r = bytes(soc.bulkCmdStat(timeout=2000)).split(b"\x00")[0]
    print("printenv:", r[:500])
except Exception as e:
    print("printenv failed:", e)
