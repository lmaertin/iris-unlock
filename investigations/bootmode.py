#!/usr/bin/env python3
"""Switch boot mode on Lenovo Smart Clock Essential (Alexa) CD-4N342Y.

Usage:
  sudo python3 bootmode.py normal     — boot into Linux (run storeboot)
  sudo python3 bootmode.py fastboot   — boot into fastboot mode
  sudo python3 bootmode.py env        — print current U-Boot environment
  sudo python3 bootmode.py setenv K V — set a U-Boot env variable

Requires the device to be in USB burn mode (1b8e:c003).
Power-cycle the clock with USB connected to enter burn mode.
"""
import sys, os, time

try:
    from pyamlboot import pyamlboot
except ImportError:
    print("ERROR: pip install pyamlboot")
    sys.exit(1)

VID, PID = 0x1b8e, 0xc003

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

def wait_for_device():
    log("Waiting for device in USB burn mode (1b8e:c003)...")
    log("Power-cycle the clock NOW")
    while True:
        try:
            soc = pyamlboot.AmlogicSoC(VID, PID)
            soc.identify()
            log("Device found!")
            return soc
        except KeyboardInterrupt:
            sys.exit(0)
        except:
            time.sleep(0.02)

def warmup(soc):
    for _ in range(5):
        r = cmd(soc, "version", wait=0.5)
        if b"success" in r:
            return True
        time.sleep(0.3)
    return False

def mode_normal(soc):
    log("Setting boot mode: NORMAL (Linux)")
    r = cmd(soc, "setenv bootcmd 'run storeboot'", wait=1)
    log("  setenv bootcmd 'run storeboot': %s" % r)
    r = cmd(soc, "saveenv", wait=3)
    log("  saveenv: %s" % r)
    log("")
    log("Done. Power-cycle to boot into Linux.")
    log("ADB should appear as 18d1:4e26 after ~30s.")

def mode_fastboot(soc):
    log("Setting boot mode: FASTBOOT")
    r = cmd(soc, "setenv bootcmd fastboot", wait=1)
    log("  setenv bootcmd fastboot: %s" % r)
    r = cmd(soc, "saveenv", wait=3)
    log("  saveenv: %s" % r)
    log("")
    log("Done. Power-cycle to boot into fastboot.")
    log("Then: sudo fastboot devices")

def print_env(soc):
    log("Reading U-Boot environment...")
    keys = [
        "bootcmd", "lock", "jtag", "EnableSelinux", "bootargs",
        "firstboot", "factory_mode", "reboot_mode", "bootloader_version",
        "serial", "ethaddr",
    ]
    for k in keys:
        r = cmd(soc, "printenv %s" % k, wait=0.8)
        txt = r.decode("utf-8", errors="replace").strip()
        if "success" in txt:
            txt = txt.split("\n")[0] if "\n" in txt else txt
        print("  %s" % txt)

def setenv(soc, key, value):
    log("setenv %s %s" % (key, value))
    r = cmd(soc, "setenv %s %s" % (key, value), wait=1)
    log("  result: %s" % r)
    r = cmd(soc, "saveenv", wait=3)
    log("  saveenv: %s" % r)

def usage():
    print("Usage: sudo python3 bootmode.py <command>")
    print()
    print("Commands:")
    print("  normal     Boot into Linux (restores 'run storeboot')")
    print("  fastboot   Boot into fastboot mode")
    print("  env        Print key U-Boot variables")
    print("  setenv K V Set U-Boot variable K to V and save")
    print()
    print("The device must be in USB burn mode (1b8e:c003).")
    print("Power-cycle with USB connected to enter burn mode.")
    sys.exit(2)

def main():
    if len(sys.argv) < 2:
        usage()

    command = sys.argv[1]

    if command not in ("normal", "fastboot", "env", "setenv"):
        usage()

    if command == "setenv" and len(sys.argv) < 4:
        print("Usage: sudo python3 bootmode.py setenv <key> <value>")
        sys.exit(2)

    soc = wait_for_device()
    warmup(soc)

    if command == "normal":
        mode_normal(soc)
    elif command == "fastboot":
        mode_fastboot(soc)
    elif command == "env":
        print_env(soc)
    elif command == "setenv":
        setenv(soc, sys.argv[2], " ".join(sys.argv[3:]))

if __name__ == "__main__":
    if os.geteuid() != 0:
        print("Run as root: sudo python3 %s" % sys.argv[0])
        sys.exit(1)
    main()
