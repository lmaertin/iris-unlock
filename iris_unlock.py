#!/usr/bin/env python3
"""
Root & Unlock the Lenovo Smart Clock Essential (Alexa) — CD-4N342Y

Writes a valid A113X data partition via Amlogic USB burn mode to enable
ADB root access through a data-overlay, and optionally unlocks the
bootloader so partitions can be flashed via fastboot.

The script does not flash the system partition and is intended for
CD-4N342Y; for the Google model (CD-4N341Y) see luna-clockd.

Requirements:
  - Python 3.6+
  - pyamlboot: pip install pyamlboot
  - Linux or macOS with USB access to the device

Usage:
  1. Unplug the clock from power
  2. Connect USB cable (soldered to test pads) to your PC
  3. Run:  sudo python3 iris_unlock.py [--unlock-bootloader]
  4. Plug in power — the script catches the boot ROM window
  5. Wait for "DONE" then check: adb shell

Flags:
  --unlock-bootloader
              Also unlock the bootloader (sets lock=00000000 and
              secure=no/unlocked=yes in fastboot). After unlock,
              partitions can be flashed via: fastboot flash boot boot.img

The script:
  - Creates a minimal UBIFS image with upper/work overlay directories
  - Uploads and verifies it in device DRAM via USB burn mode
  - Writes and mounts it as UBI volume data
  - Verifies /upper/etc/init.d/S01adbd before reboot
  - Sets bootcmd to normal boot and waits for USB ID 18d1:4e26
  - With --unlock-bootloader: sets lock=00000000 before saveenv

License: MIT
"""

import sys, os, time, tempfile, subprocess, struct, argparse, platform
import shutil, gzip

try:
    from pyamlboot import pyamlboot
except ImportError:
    print("ERROR: pip install pyamlboot")
    sys.exit(1)

VID, PID = 0x1b8e, 0xc003
DRAM_ADDR = 0x08000000

# --- Overlay file contents ---

S03_USBGADGET_ALREADY_STARTS_ADB = True

ADBD_INIT = b"""#!/bin/sh
# Fallback ADB starter (S03usbgadget normally handles this)
case "$1" in
  start)
    if [ ! -d /sys/kernel/config/usb_gadget/amlogic ]; then
      echo 0 > /sys/class/android_usb/android0/enable 2>/dev/null
      echo 18d1 > /sys/class/android_usb/android0/idVendor 2>/dev/null
      echo 0d02 > /sys/class/android_usb/android0/idProduct 2>/dev/null
      echo adb > /sys/class/android_usb/android0/functions 2>/dev/null
      echo 1 > /sys/class/android_usb/android0/enable 2>/dev/null
      mkdir -p /dev/usb-ffs/adb
      mount -t functionfs adb /dev/usb-ffs/adb 2>/dev/null
      /usr/bin/adbd &
    fi
    ;;
  stop) killall adbd 2>/dev/null ;;
esac
"""

DISABLE_RNDIS = b"""#!/bin/sh
# Disable RNDIS ethernet (keeps ADB working, stops host-side flicker)
case "$1" in
  start) ifconfig usb0 down 2>/dev/null ;;
esac
"""

_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
_UBIFS_FALLBACK = os.path.join(_SCRIPT_DIR, "misc", "overlay.ubifs.gz")


def log(msg):
    print("[*] %s" % msg, flush=True)


def cmd(soc, c, wait=2):
    for _ in range(3):
        try:
            soc.bulkCmd(c, read_status=False)
            time.sleep(wait)
            try:
                r = bytes(soc.bulkCmdStat(timeout=5000)).split(b"\x00")[0]
            except:
                r = b"(no reply)"
            return r
        except Exception as e:
            if "disconnected" in str(e).lower():
                return b"DISCONNECTED"
            time.sleep(0.3)
    return b"(failed)"


def build_ubifs_image():
    if shutil.which("mkfs.ubifs"):
        log("Building UBIFS image...")
        tmpdir = tempfile.mkdtemp(prefix="clock_overlay_")
        rootd = os.path.join(tmpdir, "root")
        initd = os.path.join(rootd, "upper", "etc", "init.d")
        workd = os.path.join(rootd, "work")
        os.makedirs(initd)
        os.makedirs(workd)

        for name, content in [
            ("S01adbd", ADBD_INIT),
            ("S04disable_rndis", DISABLE_RNDIS),
        ]:
            path = os.path.join(initd, name)
            with open(path, "wb") as f:
                f.write(content)
            os.chmod(path, 0o755)

        outfile = os.path.join(tmpdir, "overlay.ubifs")
        try:
            subprocess.check_call([
                "mkfs.ubifs",
                "-r", rootd,
                "-m", "4096",
                "-e", "253952",
                "-c", "2048",
                "-o", outfile,
            ], stdout=subprocess.DEVNULL)
        except subprocess.CalledProcessError as exc:
            print("ERROR: mkfs.ubifs failed with exit status %d" % exc.returncode)
            sys.exit(1)

        with open(outfile, "rb") as f:
            data = f.read()
        shutil.rmtree(tmpdir, ignore_errors=True)
    elif os.path.isfile(_UBIFS_FALLBACK):
        log("mkfs.ubifs not found — using pre-built image...")
        with open(_UBIFS_FALLBACK, "rb") as f:
            data = gzip.decompress(f.read())
    else:
        print("ERROR: mkfs.ubifs not found and no pre-built image at %s" % _UBIFS_FALLBACK)
        print("       Install mtd-utils or clone the full repo.")
        sys.exit(1)

    log("UBIFS image: %d bytes (%.1f MB)" % (len(data), len(data) / 1024 / 1024))
    return data



def _check_usb_device(vid_pid):
    if shutil.which("lsusb"):
        try:
            out = subprocess.check_output(
                ["lsusb"], stderr=subprocess.STDOUT, timeout=3
            ).decode("utf-8", errors="replace")
            return vid_pid in out
        except (subprocess.TimeoutExpired, subprocess.CalledProcessError):
            return False
    if platform.system() == "Darwin":
        try:
            out = subprocess.check_output(
                ["system_profiler", "SPUSBDataType"],
                stderr=subprocess.STDOUT, timeout=10
            ).decode("utf-8", errors="replace")
            v, p = vid_pid.split(":")
            return ("0x" + v) in out and ("0x" + p) in out
        except (subprocess.TimeoutExpired, subprocess.CalledProcessError):
            return False
    return False


def wait_for_expected_device(timeout=90):
    log("Waiting up to %ds for USB device 18d1:4e26..." % timeout)
    deadline = time.time() + timeout

    while time.time() < deadline:
        if _check_usb_device("18d1:4e26"):
            log("USB ADB gadget detected (18d1:4e26)")
            return True
        time.sleep(2)

    log("Timed out waiting for USB device 18d1:4e26")
    return False


def upload_to_dram(soc, addr, data):
    total = len(data)
    log("Uploading %d bytes to DRAM 0x%08x..." % (total, addr))
    t0 = time.time()

    # Try fast path first
    try:
        # Pad to block boundary for writeLargeMemory
        blk = 0x10000
        padded = data + b'\x00' * (blk - len(data) % blk) if len(data) % blk else data
        soc.writeLargeMemory(addr, padded, blockLength=blk)
        log("Upload done (%.1fs, %.0f KB/s)" % (
            time.time() - t0, total / (time.time() - t0) / 1024))
        return True
    except:
        pass

    # Fallback: 64-byte chunks
    log("Using slow 64-byte transfer...")
    errs = 0
    for off in range(0, total, 64):
        chunk = data[off:off + 64]
        if len(chunk) < 64:
            chunk += b'\x00' * (64 - len(chunk))
        try:
            soc.writeSimpleMemory(addr + off, chunk)
        except:
            errs += 1
            if errs > 20:
                return False
            time.sleep(0.05)
            try:
                soc.writeSimpleMemory(addr + off, chunk)
            except:
                return False
        if off > 0 and off % (512 * 1024) == 0:
            log("  %dK / %dK" % (off // 1024, total // 1024))

    log("Upload done (%.1fs)" % (time.time() - t0))
    return True


def verify_upload(soc, addr, data, samples=5):
    import random

    ok = 0
    for _ in range(samples):
        pos = random.randint(0, max(0, len(data) - 64)) & ~63
        try:
            got = bytes(soc.readSimpleMemory(addr + pos, 64))
            if got == data[pos:pos + 64]:
                ok += 1
            else:
                log("  Upload mismatch at 0x%x" % (addr + pos))
        except Exception as exc:
            log("  Upload verification failed at 0x%x: %s" % (addr + pos, exc))

    log("DRAM verification: %d/%d samples OK" % (ok, samples))
    return ok == samples


def wait_for_device():
    log("Waiting for device in USB burn mode (1b8e:c003)...")
    log("Plug in power NOW (or power-cycle the clock)")
    print()

    while True:
        try:
            soc = pyamlboot.AmlogicSoC(VID, PID)
            soc.identify()
            log("Device found!")
            return soc
        except KeyboardInterrupt:
            raise
        except:
            time.sleep(0.02)


def check_dependencies():
    pass


def unlock_bootloader(soc):
    log("=== BOOTLOADER UNLOCK ===")
    log("Setting lock=00000000...")
    r = cmd(soc, "setenv lock 00000000", wait=1)
    log("  setenv lock 00000000: %s" % r)
    if b"success" not in r:
        log("WARNING: setenv lock failed: %s" % r)
        return False
    log("Bootloader unlock flag set.")
    log("After reboot, fastboot will report: secure=no, unlocked=yes")
    return True


def print_start_banner(do_unlock=False):
    print("=" * 72)
    if do_unlock:
        print("Rooting & Unlocking Lenovo Smart Clock Essential (Alexa)")
    else:
        print("Rooting Lenovo Smart Clock Essential with Alexa Built-in")
    print("=" * 72)
    print("Compatible model: CD-4N342Y")
    print()
    print("This script:")
    print("  - Creates a minimal UBIFS overlay image")
    print("  - Writes and verifies a UBI 'data' volume")
    print("  - Restores normal boot with 'run storeboot'")
    print("  - Does not modify the system partition")
    if do_unlock:
        print("  - Unlocks the bootloader (lock=00000000)")
        print("  - Enables fastboot flash commands")
    print()
    print("WARNING: Experimental; use at your own risk.")
    print("=" * 72)
    print()


def confirm_compatible_model():
    print("HARDWARE SAFETY CHECK")
    print("The USB burn-mode ID 1b8e:c003 identifies Amlogic A113X burn mode,")
    print("but it cannot distinguish CD-4N342Y from other compatible-looking devices.")
    print()

    try:
        tty = open("/dev/tty", "r")
    except OSError:
        tty = None

    if tty is None and not sys.stdin.isatty():
        print("ERROR: Interactive confirmation is required.")
        print("Run this script directly in a terminal and confirm the exact model.")
        sys.exit(1)

    try:
        if tty:
            print("Is the attached device exactly CD-4N342Y? [yes/no]: ", end="", flush=True)
            answer = tty.readline().strip().lower()
        else:
            answer = input("Is the attached device exactly CD-4N342Y? [yes/no]: ").strip().lower()
    except (EOFError, KeyboardInterrupt):
        print("\nAborted: compatible model was not confirmed.")
        sys.exit(0)

    if answer != "yes":
        print("Aborted: the attached device was not confirmed as CD-4N342Y.")
        sys.exit(1)

    print("Confirmed: proceeding only for CD-4N342Y.")
    print()


def main():
    parser = argparse.ArgumentParser(description="Root & unlock Lenovo Smart Clock Essential (Alexa) CD-4N342Y")
    parser.add_argument("--unlock-bootloader", action="store_true", dest="unlock", help="Also unlock the bootloader for fastboot flash")
    args = parser.parse_args()

    print_start_banner(do_unlock=args.unlock)
    confirm_compatible_model()
    ubifs_data = build_ubifs_image()
    image_size = len(ubifs_data)

    print()
    soc = wait_for_device()

    # Verify connection
    r = cmd(soc, "version", wait=0.5)
    if b"success" not in r:
        log("WARNING: version command returned: %s" % r)

    # Step 1: Restore normal boot + optional unlock
    log("Setting bootcmd to normal boot...")
    cmd(soc, "setenv bootcmd 'run storeboot'", wait=1)
    cmd(soc, "setenv EnableSelinux permissive", wait=1)

    if args.unlock:
        unlock_bootloader(soc)

    cmd(soc, "saveenv", wait=3)

    # Step 2: Init NAND and attach data partition
    log("Initializing NAND...")
    r = cmd(soc, "store init 1", wait=3)
    if b"DISCONNECTED" in r:
        log("FATAL: Lost connection during store init")
        sys.exit(1)

    log("Attaching data partition...")
    r = cmd(soc, "ubi part data", wait=3)
    if b"success" not in r:
        log("WARNING: ubi part data: %s" % r)

    # Step 3: Create UBI volume
    log("Creating UBI volume 'data'...")
    cmd(soc, "ubi remove data", wait=2)
    r = cmd(soc, "ubi create data 0x1000000 dynamic", wait=3)
    if b"success" not in r:
        cmd(soc, "ubi create data", wait=3)

    # Step 4: Upload UBIFS image
    if not upload_to_dram(soc, DRAM_ADDR, ubifs_data):
        log("FATAL: Upload failed")
        sys.exit(1)

    if not verify_upload(soc, DRAM_ADDR, ubifs_data):
        log("FATAL: DRAM verification failed")
        sys.exit(1)

    # Step 5: Write to UBI volume
    log("Writing UBIFS to data partition...")
    r = cmd(soc, "ubi write 0x%x data 0x%x" % (DRAM_ADDR, image_size), wait=8)
    if b"success" in r:
        log("Write successful!")
    elif b"failed" in r:
        log("FATAL: ubi write failed: %s" % r)
        sys.exit(1)
    else:
        log("WARNING: ubi write returned: %s" % r)

    # Step 6: Verify the written UBI volume before rebooting
    log("Verifying UBI volume 'data'...")
    r = cmd(soc, "ubifsmount ubi0:data", wait=3)
    if b"success" not in r:
        log("FATAL: ubifsmount ubi0:data failed: %s" % r)
        sys.exit(1)

    r = cmd(soc, "ubifsls /", wait=2)
    log("UBIFS root: %s" % r)

    r = cmd(soc, "ubifsls /upper", wait=2)
    log("UBIFS /upper: %s" % r)

    r = cmd(soc, "ubifsls /upper/etc/init.d", wait=2)
    log("UBIFS init.d: %s" % r)

    verify_addr = 0x09000000
    r = cmd(soc, "ubifsload 0x%x /upper/etc/init.d/S01adbd" % verify_addr, wait=3)
    if b"success" in r:
        try:
            script = bytes(soc.readSimpleMemory(verify_addr, 64))
            if b"#!/bin/sh" in script:
                log("Verified: S01adbd exists and begins with a shell script")
            else:
                log("WARNING: S01adbd loaded but content check was inconclusive: %r" % script)
        except Exception as exc:
            log("WARNING: Could not read S01adbd verification data: %s" % exc)
    else:
        log("FATAL: Could not load /upper/etc/init.d/S01adbd: %s" % r)
        sys.exit(1)

    # Step 7: Reboot
    print()
    log("Rebooting into normal Linux...")
    cmd(soc, "reset", wait=1)

    # Wait for the normal USB gadget boot mode
    if wait_for_expected_device(timeout=90):
        log("USB boot completed; expected gadget is visible")
    else:
        log("WARNING: USB gadget not visible within timeout")

    print()
    log("DONE! You can now check manually:")
    print()
    if shutil.which("lsusb"):
        print("    lsusb | grep 18d1:4e26")
    print("    adb devices")
    print("    adb shell")
    print()
    print("  To disable the USB ethernet flicker on your host:")
    print("    sudo ip link set $(ip -br link | grep -o 'enp[^ ]*u[^ ]*') down")
    print()
    if args.unlock:
        print("  Bootloader is UNLOCKED. To enter fastboot:")
        print("    1. Power-cycle into burn mode (1b8e:c003)")
        print("    2. sudo python3 -c \"")
        print("       from pyamlboot import pyamlboot; import time")
        print("       soc = pyamlboot.AmlogicSoC(0x1b8e, 0xc003); soc.identify()")
        print("       soc.bulkCmd('setenv bootcmd fastboot', read_status=False)")
        print("       time.sleep(1); soc.bulkCmdStat(timeout=2000)")
        print("       soc.bulkCmd('saveenv', read_status=False)")
        print("       time.sleep(2); print(soc.bulkCmdStat(timeout=2000))\"")
        print("    3. Power-cycle, then: sudo fastboot devices")
        print("    4. sudo fastboot flash boot your_boot.img")
        print()


if __name__ == "__main__":
    if os.geteuid() != 0:
        print("Run as root: sudo python3 %s" % sys.argv[0])
        sys.exit(1)
    check_dependencies()
    main()
