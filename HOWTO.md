# iris-unlock: Root & Unlock the Lenovo Smart Clock Essential (Alexa)

**Model:** CD-4N342Y (Alexa Built-in)  
**SoC:** Amlogic A113X  
**Result:** ADB root shell over USB + unlocked bootloader (fastboot flash)

This guide gets you from a sealed clock to `adb shell` as root, and optionally unlocks the bootloader so you can flash custom boot/system images via fastboot. The method writes a valid data partition via the Amlogic USB burn mode — no system partition changes, fully reversible with a factory reset.

> **Note:** This is for the **Alexa model (CD-4N342Y)** only. The Google Assistant model (CD-4N341Y, "Luna") uses different firmware and a different unlock method — they are not compatible.

Tested on Linux. Requires soldering 4 wires (or a pogo-pin adapter).

---

## What you need

- Lenovo Smart Clock Essential **with Alexa** (CD-4N342Y)
- Soldering iron + thin wire (or a [pogo-pin adapter](https://www.printables.com/model/450827-lenovo-smart-clock-2-diy-programming-pogo-pin-dock/) — same form factor as Smart Clock 2)
- USB cable (cut one end, you need D+, D−, GND, VBUS)
- Linux PC with USB
- Python 3.6+
- `pyamlboot`
- `mtd-utils` (provides `mkfs.ubifs`)
- `usbutils` (provides `lsusb`)

## 1. Install dependencies

```bash
python3 -m pip install pyamlboot

# Debian/Ubuntu:
sudo apt install mtd-utils usbutils
# Optional for manual verification: android-tools-adb

# Arch:
sudo pacman -S mtd-utils usbutils
# Optional for manual verification: android-tools
```

## 2. Open the clock and solder USB

Remove the 4 rubber feet on the back. Unscrew the 4 Phillips screws. Carefully pry the back cover off.

You'll see two PCBs connected by a flex cable:
- **Audio/Power board** (40-LXIRIS-DCD2Y) — this has the USB test pads
- **Mainboard** (40-LXIRIS-MAD4Y1) — the A113X SoC is here under the heatsink

Lenovo prints the pinout labels directly on the boards. On the **Audio/Power board**, locate the test pads — a 2×5 grid of gold pads near the USB-C power connector:

![Test pads on Audio/Power board](photos/audio_board_pads.jpg)

The pad layout (as labeled on the PCB):

```
  DP  ○      ○  DM
 GND  ○      ○  GND
VBUS  ○      ○  DC12V
 DET  ○      ○  VBAT
```

You only need **4 pads** for USB:

| Pad | Wire color | USB signal | Note |
|-----|-----------|------------|------|
| **DP** | Green | D+ (Data Plus) | Top-left |
| **DM** | White | D− (Data Minus) | Top-right |
| **GND** | Black | Ground | Middle-left (either GND pad works) |
| **VBUS** | Red | 5V | Below GND on the left |

Solder thin wires to DP, DM, GND, and VBUS. Connect them to a cut USB-A cable:

```
Clock PCB          USB cable (cut end)
─────────          ───────────────────
  DP  ──────────── Green  (D+)
  DM  ──────────── White  (D−)
  GND ──────────── Black  (GND)
  VBUS ──────────── Red    (5V)
```

![USB wires soldered to test pads](photos/usb_wires_soldered.jpg)

The photo above shows thin enamelled wires soldered to the four USB pads. The pads
are part of the 2×5 grid between the two 4R7 inductors and the SOT-23 components
(marked 24CA). Use the **top four pads** — the bottom pads (DET, VBAT, DC12V) are
for the power supply and must not be connected.

> **VBUS is required!** Unlike other Amazon Echo devices, this clock needs VBUS connected for USB detection to work. The clock is still powered by its own USB-C power cable — VBUS is only used for signaling.
>
> Do NOT connect DC12V, DET, or VBAT — these are for the power supply and battery.

**Alternative — no soldering:** The pad layout is compatible with the [Smart Clock 2 pogo-pin dock](https://www.printables.com/model/450827-lenovo-smart-clock-2-diy-programming-pogo-pin-dock/). Print the adapter and use spring-loaded pogo pins instead of soldering.

## 3. Run the script

**Root only:**
```bash
sudo python3 iris_unlock.py
```

**Root + unlock bootloader:**
```bash
sudo python3 iris_unlock.py --unlock-bootloader
```

The script will:
1. Print compatibility and requirements
2. Build a minimal UBIFS image with `upper/` and `work/`
3. Wait for the device in USB burn mode
4. With `--unlock-bootloader`: set `lock=00000000` (enables fastboot flash)
5. Verify DRAM and the written UBI volume
6. Reboot and wait for USB VID/PID `18d1:4e26` with `lsusb`

Now **plug in the clock's power cable**. The Amlogic SoC enters USB burn mode for ~750ms during cold boot. The script catches this window automatically.

```
[*] Building UBIFS image...
[*] UBIFS image: 3301376 bytes (3.1 MB)
[*] Waiting for device in USB burn mode (1b8e:c003)...
[*] Plug in power NOW (or power-cycle the clock)

[*] Device found!
[*] Setting bootcmd to normal boot...
[*] Initializing NAND...
[*] Attaching data partition...
[*] Creating UBI volume 'data'...
[*] Uploading 3301376 bytes to DRAM 0x08000000...
[*] Upload done (9.0s, 358 KB/s)
[*] Writing UBIFS to data partition...
[*] Write successful!
[*] Verifying UBI volume 'data'...
[*] Verified: S01adbd exists and begins with a shell script
[*] Rebooting into normal Linux...
[*] Waiting up to 90s for USB device 18d1:4e26...
[*] USB ADB gadget detected (18d1:4e26)
[*] DONE! Wait ~30s for the clock to boot, then:

    adb devices          # should show the device
    adb shell            # root shell
```

## 4. Connect via ADB

Wait ~30 seconds for the clock to boot (it will show the time on the display).

```bash
adb devices
# List of devices attached
# <serial>    device

adb shell
# / #    ← you're root
```

The clock appears as USB VID/PID `18d1:4e26` (ADB composite device).

## 5. Silence the ethernet flicker (optional)

The clock exposes a USB RNDIS ethernet interface alongside ADB. Your host's NetworkManager will keep trying to configure it. To stop the flicker:

```bash
sudo ip link set $(ip -br link | grep -o 'enp[^ ]*u[^ ]*') down
```

## 5a. Unlock the bootloader (optional)

If you ran `iris_unlock.py --unlock`, the bootloader is now unlocked. You can verify this by entering fastboot mode and checking:

```bash
# Enter fastboot mode (requires burn mode — power-cycle with USB connected):
sudo python3 bootmode.py fastboot
# Then power-cycle the clock

# Verify unlock:
sudo fastboot getvar secure
# secure: no

sudo fastboot getvar unlocked
# unlocked: yes

# Flash a partition:
sudo fastboot flash boot your_boot.img
```

### Boot mode switching with bootmode.py

The `bootmode.py` utility switches between boot modes via the USB burn mode. The device must be in burn mode (1b8e:c003) — power-cycle with USB connected.

```bash
# Boot into normal Linux:
sudo python3 bootmode.py normal

# Boot into fastboot:
sudo python3 bootmode.py fastboot

# Print U-Boot environment variables:
sudo python3 bootmode.py env

# Set any U-Boot variable:
sudo python3 bootmode.py setenv lock 00000000
```

Each command waits for the device to appear in burn mode, so run the command first, then power-cycle the clock.

### How the unlock works

The bootloader lock was a **software-only** flag in the U-Boot environment (`lock=10101000`). The hardware eFuse `secure_boot_set` was never burned (size=0). Setting `lock=00000000` via burn mode changes fastboot from `secure:yes/unlocked:no` to `secure:no/unlocked:yes`.

**Important:** Writing to `/dev/nand_env` from the running Linux does NOT persist — U-Boot rewrites the lock value on every normal boot. The change must go through burn mode before U-Boot's env init runs.

---

## How it works

The clock runs Buildroot Linux with an OverlayFS setup:

1. **Boot:** U-Boot loads the kernel from the `system` partition (read-only UBI)
2. **Init:** `S02overlayfs` runs first — it mounts the `data` partition and overlays `/data/overlay/upper/` on top of the root filesystem via OverlayFS + `pivot_root`
3. **Services:** Init scripts in `/etc/init.d/S??*` run in order. `S03usbgadget` sets up USB RNDIS + ADB and starts `/usr/bin/adbd` (the ADB daemon binary is already in the stock firmware!)

**The problem:** On a fresh/reset device, the data partition has no valid UBI volume. Without `/data`, the overlay can't mount, and the boot process is incomplete.

**The fix:** We write a valid UBI volume named "data" containing the overlay directory structure. This is all the boot process needs to complete normally — and ADB was already built into the firmware via `S03usbgadget`.

### What the script does in detail

1. **Builds a UBIFS image** containing:
   ```
   upper/etc/init.d/S01adbd           # fallback ADB (if S03usbgadget fails)
   upper/etc/init.d/S04disable_rndis  # disables USB ethernet flicker
   work/                               # required by OverlayFS
   ```

2. **Connects via USB burn mode** — the A113X enters burn mode for ~750ms on cold boot (USB VID:PID `1b8e:c003`). The pyamlboot library catches this and can send U-Boot commands.

3. **Restores normal boot** — sets `bootcmd` to `run storeboot` (in case it was changed to `fastboot` during experimentation).

4. **Creates the UBI volume** — `ubi part data` → `ubi create data` → uploads UBIFS image to DRAM → `ubi write` to the volume.

5. **Verifies the result** — verifies random DRAM samples, mounts `ubi0:data`, loads `/upper/etc/init.d/S01adbd`, and confirms the shell-script content.

6. **Reboots and checks with `lsusb`** — waits up to 90 seconds for USB VID/PID `18d1:4e26`. `adb` is optional and is only needed for the manual root-shell check.

### Reversibility

- **Factory reset** (hold + and − buttons for 15 seconds) reformats the data partition, removing the overlay
- The system partition is never modified
- SELinux is set to permissive (persists in U-Boot env, can be reset with `setenv EnableSelinux enforcing; saveenv` via burn mode)

---

## Troubleshooting

**Device not detected (`1b8e:c003` doesn't appear in `lsusb`):**
- Check your solder joints on DP, DM, GND and VBUS (all four are required)
- VBUS must be connected — unlike other devices, the A113X needs it for USB detection
- Make sure USB ground is shared (connect GND wire or use same power strip)
- The burn mode window is very short (~750ms) — the script polls continuously, just plug in power while it's running

**Script connects but commands fail:**
- If you see many timeouts, power-cycle the clock and try again
- The connection is stable once established — if it drops, the device may have booted past U-Boot

**ADB doesn't appear after reboot:**
- Wait at least 30 seconds — the full boot takes time
- Check `lsusb | grep 18d1` — you should see `18d1:4e26`
- If you see `18d1:0d02` instead, the device is in fastboot mode — run the script again to fix bootcmd

**`adb devices` shows "unauthorized":**
- Try `adb kill-server && adb devices`
- The device runs as root, there should be no authorization needed

**Fastboot shows `secure:yes` after unlock:**
- The lock only persists when set via burn mode. U-Boot resets it on every normal boot.
- Run `sudo python3 bootmode.py fastboot` and power-cycle to enter fastboot with the unlocked state.

**`fastboot oem device-info` returns "secure boot device":**
- This is expected — Lenovo never implemented OEM-specific fastboot commands. Standard commands (`flash`, `erase`, `getvar`) work fine when unlocked.

---

## Scripts overview

| Script | Purpose |
|--------|---------|
| `iris_unlock.py` | Root the clock (+ optional `--unlock-bootloader`) |
| `bootmode.py` | Switch between normal/fastboot boot via burn mode |
| `display.sh` | Control the 7-segment display, icons, and RGB LEDs |
| `demo_animation.sh` | 8-act demo animation (digits, icons, RGB effects) |
| `tools/` | Low-level investigation scripts (dump, probe, inject) |

---

## Device info

| Property | Value |
|----------|-------|
| Model | CD-4N342Y |
| SoC | Amlogic A113X (4× Cortex-A53) |
| NAND | 512 MB SLC (Macronix MX30LF4G28AD) |
| RAM | ~480 MB |
| OS | Buildroot 2020.02.1, Linux 4.9.113 |
| Build | axg_s420_a6432_release (eng) |
| Alexa SDK | AVS SDK SampleApp |
| WiFi | BCM43456 (AP6256) |
| Bluetooth | Broadcom (BlueZ) |
| Audio | AD82128 (ESMT) amplifier at I2C 0x2d |
| USB | Composite: RNDIS + ADB (`18d1:4e26`) |

**Compatibility:** This guide is for the Alexa model **CD-4N342Y** with Amlogic A113X. The Google Assistant model **CD-4N341Y** ("Luna") is a sister device with different firmware — this unlock is **not compatible** with it.
