#!/usr/bin/env python3
"""Inject adbd overlay into data partition via U-Boot USB burn mode.

Steps:
1. Connect to device in burn mode
2. Restore normal boot (bootcmd=run storeboot)
3. Attach data partition UBI
4. Create UBI volume "data"
5. Upload UBIFS image to DRAM
6. Write UBIFS image to UBI volume
7. Reboot -> overlay mounts -> adbd starts
"""

import sys, time, os
sys.path.insert(0, '/home/lukas/luna-unlock')
from pyamlboot import pyamlboot

VID, PID = 0x1b8e, 0xc003
UBIFS_IMAGE = "/home/lukas/luna-unlock/data_overlay.ubifs"
DRAM_ADDR = 0x08000000

def log(msg):
    print("[%s] %s" % (time.strftime("%H:%M:%S"), msg), flush=True)

def cmd(soc, c, wait=2):
    for att in range(3):
        try:
            soc.bulkCmd(c, read_status=False)
            time.sleep(wait)
            try:
                r = bytes(soc.bulkCmdStat(timeout=5000)).split(b"\x00")[0]
            except:
                r = b"(no reply)"
            log("  [%s]: %s" % (c[:60], r.decode('utf-8', errors='replace')))
            if b"success" in r or b"failed" in r or att == 2:
                return r
            time.sleep(0.3)
        except Exception as e:
            es = str(e).lower()
            if "disconnected" in es or "no such device" in es or "timed out" in es:
                log("  VERBINDUNG VERLOREN: %s" % c)
                return b"DISCONNECTED"
            time.sleep(0.3)
    return b"(send-failed)"

def upload_to_dram(soc, addr, data):
    total = len(data)
    log("Upload %d bytes (%.1f MB) nach DRAM 0x%08x..." % (total, total/1024/1024, addr))
    t0 = time.time()
    try:
        soc.writeLargeMemory(addr, data, blockLength=0x10000)
        dt = time.time() - t0
        log("Upload OK (writeLargeMemory): %.1fs (%.1f KB/s)" % (dt, total/dt/1024))
        return True
    except Exception as e:
        log("writeLargeMemory fehler: %s" % e)
        log("Fallback: writeSimpleMemory (64B chunks, dauert laenger)...")

    errs = 0
    for off in range(0, total, 64):
        chunk = data[off:off+64]
        if len(chunk) < 64:
            chunk += b'\x00' * (64 - len(chunk))
        try:
            soc.writeSimpleMemory(addr + off, chunk)
        except:
            errs += 1
            if errs > 20:
                log("Zu viele Fehler bei 0x%x!" % off)
                return False
            time.sleep(0.05)
            try:
                soc.writeSimpleMemory(addr + off, chunk)
            except:
                return False
        if off > 0 and off % (256*1024) == 0:
            dt = time.time() - t0
            log("  %dK/%dK (%.0f KB/s)" % (off//1024, total//1024, off/dt/1024))

    dt = time.time() - t0
    log("Upload OK (writeSimpleMemory): %.1fs" % dt)
    return True

def verify_upload(soc, addr, data, n=5):
    import random
    ok = 0
    for _ in range(n):
        pos = random.randint(0, len(data)-64) & ~63
        try:
            got = bytes(soc.readSimpleMemory(addr+pos, 64))
            if got == data[pos:pos+64]:
                ok += 1
            else:
                log("  Verify MISMATCH at 0x%x" % pos)
        except:
            pass
    log("Verify: %d/%d OK" % (ok, n))
    return ok == n

def main():
    if not os.path.exists(UBIFS_IMAGE):
        log("FEHLER: %s nicht gefunden!" % UBIFS_IMAGE)
        sys.exit(1)

    with open(UBIFS_IMAGE, 'rb') as f:
        ubifs_data = f.read()
    image_size = len(ubifs_data)
    log("UBIFS Image: %d bytes (%.1f MB)" % (image_size, image_size/1024/1024))

    log("\n=== ADBD INJECTION ===")
    log("Strom ab/an am Geraet...")

    while True:
        try:
            soc = pyamlboot.AmlogicSoC(VID, PID)
            soc.identify()
            log(">>> GERAET GEFUNDEN <<<")
            break
        except KeyboardInterrupt:
            sys.exit(0)
        except:
            time.sleep(0.02)

    for i in range(5):
        r = cmd(soc, "version", wait=0.5)
        if b"success" in r:
            break
        time.sleep(0.3)

    # STEP 1: Restore normal boot
    log("\n=== STEP 1: Boot wiederherstellen ===")
    cmd(soc, "setenv bootcmd 'run storeboot'", wait=1)
    cmd(soc, "setenv bootdelay 5", wait=1)
    cmd(soc, "saveenv", wait=3)

    # STEP 2: Init store, attach data
    log("\n=== STEP 2: Data-Partition ===")
    r = cmd(soc, "store init 1", wait=3)
    if b"DISCONNECTED" in r:
        log("ABBRUCH!")
        sys.exit(1)

    r = cmd(soc, "ubi part data", wait=3)
    if b"success" not in r:
        log("WARNUNG: ubi part data: %s" % r)

    # STEP 3: Create UBI volume
    log("\n=== STEP 3: UBI Volume ===")
    cmd(soc, "ubi remove data", wait=2)
    r = cmd(soc, "ubi create data 0x1000000 dynamic", wait=3)
    if b"success" not in r:
        log("Retry ohne Groesse...")
        r = cmd(soc, "ubi create data", wait=3)
    if b"success" not in r:
        log("WARNUNG: Volume unklar, versuche trotzdem...")

    # STEP 4: Upload UBIFS to DRAM
    log("\n=== STEP 4: UBIFS Upload ===")
    if not upload_to_dram(soc, DRAM_ADDR, ubifs_data):
        log("ABBRUCH: Upload fehlgeschlagen!")
        sys.exit(1)
    verify_upload(soc, DRAM_ADDR, ubifs_data)

    # STEP 5: Write to UBI volume
    log("\n=== STEP 5: UBI Write ===")
    r = cmd(soc, "ubi write 0x%x data 0x%x" % (DRAM_ADDR, image_size), wait=8)
    if b"success" in r:
        log(">>> UBIFS ERFOLGREICH GESCHRIEBEN! <<<")
    else:
        log("ubi write Ergebnis: %s" % r)

    # STEP 6: Verify mount
    log("\n=== STEP 6: Mount-Test ===")
    r = cmd(soc, "ubifsmount ubi0:data", wait=3)
    if b"success" in r:
        log(">>> MOUNT OK! <<<")
        cmd(soc, "ubifsls /upper/etc/init.d", wait=2)
    else:
        log("Mount-Test: %s" % r)

    # STEP 7: Reboot
    log("\n=== STEP 7: Reboot ===")
    log("Geraet bootet jetzt normal.")
    log("Overlay mountet /data/overlay/upper ueber rootfs.")
    log("S01adbd startet /usr/bin/adbd.")
    log("")
    log("Nach Boot pruefen:")
    log("  lsusb | grep 18d1")
    log("  adb devices")
    log("  adb shell")
    log("")
    input("ENTER zum Rebooten (Ctrl+C = Abbruch)...")
    cmd(soc, "reset", wait=1)
    log("Reboot!")

if __name__ == '__main__':
    main()
