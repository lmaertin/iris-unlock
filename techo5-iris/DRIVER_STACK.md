# Iris Driver Stack (Lenovo Smart Clock Essential with Alexa, CD-4N342Y)

Complete hardware and driver inventory for kernel replacement planning.

## SoC

| Property | Value |
|----------|-------|
| SoC | Amlogic A113X (AXG) |
| CPU | 4x ARM Cortex-A53 (ARMv8-A), 1.2 GHz |
| RAM | 512 MB DDR (492964 kB usable) |
| Kernel | 4.9.113 SMP PREEMPT (Linaro GCC 6.3-2017.02) |
| Device tree | `amlogic, axg` |
| Boot | Android boot image format, UBIFS root |

## Storage (NAND via MTD/UBI)

| Partition | MTD | Size | Notes |
|-----------|-----|------|-------|
| bootloader | mtd0 | 4 MB | |
| tpl | mtd1 | 8 MB | |
| misc | mtd2 | 2 MB | |
| logo | mtd3 | 2 MB | |
| recovery | mtd4 | 16 MB | |
| boot | mtd5 | 15 MB | Kernel + ramdisk (Android boot.img) |
| system | mtd6 | 256 MB | Mounted as `/rom` via UBI (ubi0_0, UBIFS) |
| data | mtd7 | 208 MB | Mounted as `/data` |

Driver: `amlogic, aml_mtd_nand` (builtin)
Config: `CONFIG_AMLOGIC_NAND=y`, `CONFIG_MTD_UBI=y`

## I2C Buses and Devices

### Bus 0 — EE domain (ff63e000, `amlogic,meson-axg-i2c`)

| Address | Chip | Driver | Purpose |
|---------|------|--------|---------|
| 0x2d | SN5805 (TAS5805M-compatible) | `sn5805` (builtin) | Speaker amplifier with hardware DSP |
| 0x31 | ESMT AD82128 | `ad82128` (builtin) | Secondary amplifier (unused/deep-sleep) |
| 0x34 | IS31FL3279 | `IS31FL3279` (builtin) | Segment display + 5 RGB LEDs |
| 0x3a | AW20108 | none bound | Auxiliary LED controller (unused) |

### Bus 1 — AO domain (ff805000, `amlogic,meson-axg-i2c`)

| Address | Chip | Driver | Purpose |
|---------|------|--------|---------|
| 0x48 | STK3311 | `STK3311` (builtin) | Ambient light + proximity sensor |
| 0x4c | MC3416 | `MC3416` (builtin) | 3-axis accelerometer |

Config: `CONFIG_AMLOGIC_I2C_MASTER=y`, `CONFIG_AMLOGIC_I2C_SLAVE=y`

## Audio Stack

### Audio Bus (ff642000)

| Component | Compatible | Purpose |
|-----------|-----------|---------|
| TDM-A | `amlogic, axg-snd-tdma` | TDM port A |
| TDM-B | `amlogic, axg-snd-tdmb` | TDM port B |
| TDM-C | `amlogic, axg-snd-tdmc` | TDM port C (speaker output) |
| PDM | `amlogic, axg-snd-pdm` | PDM microphone input |
| SPDIF | `amlogic, axg-snd-spdif` | S/PDIF |
| Resample | `amlogic, axg-resample` | Hardware resampler |
| Loopback | `amlogic, axg-loopback` | Audio loopback |
| DDR Manager | `amlogic, axg-audio-ddr-manager` | DMA for audio |
| Audio Clocks | `amlogic, axg-audio-clocks` | Audio PLL/clocks |

### Sound Card

| Property | Value |
|----------|-------|
| Card | AML-AUGESOUND (`amlogic, axg-sound-card`) |
| PCM 0 | TDM-C playback + capture (speaker amp) |
| PCM 1 | PDM capture (microphones) |
| PCM 2 | Loopback capture |

### Speaker Amplifier — SN5805 at 0x2d

The SN5805 is TAS5805M-compatible with a built-in DSP (`tas58051_dsp_read`/`tas58051_dsp_write` sysfs).
Connected to TDM-C. This is the primary (and only active) amplifier.

Sysfs: `/sys/bus/i2c/devices/0-002d/`
- `sn5805_reg` — register dump
- `tas58051_dsp_read` — DSP coefficient readback
- `tas58051_dsp_write` — DSP coefficient programming

The SN5805/TAS5805M hardware DSP supports:
- Biquad EQ filters (up to 15 per channel)
- Dynamic Range Compression (DRC)
- Automatic Gain Limiter (AGL)
- Speaker protection
- Mixer/routing

**Key insight for music stutter:** echod currently runs software DSP (ASP) on the CPU.
The SN5805 has a hardware DSP that could handle EQ/DRC/MBCL natively, offloading the CPU.
Stock firmware likely used the hardware DSP via the `tas58051_dsp_write` interface.

Config: `CONFIG_AMLOGIC_SND_SOC_SN5805=y`

### Secondary Amplifier — AD82128 at 0x31

ESMT AD82128 at 0x31. Currently in deep sleep (all registers read 0xfffffffb).
Not used by echod (speaker output goes through SN5805 only).
Has `UsbPwrGpio` and `PD_gpio` and `FAULT_gpio` in device tree.

Config: `CONFIG_AMLOGIC_SND_SOC_AD82128=y`

### Microphones

PDM microphones on `amlogic, axg-snd-pdm`. PCM device 1 (capture only).
Loopback available on PCM device 2.

### ALSA Mixer Controls

Key controls:
- `Loopback datain source` — currently PDMIN
- `Loopback tdmin lb source` — currently TDMOUT_C
- `Hardware resample enable` — available (32K–192K or Disable)
- `Audio In Source` / `Audio Out Sink` — routing matrix
- `I2SIn CLK` — 0/3M/6M/12M

Config: `CONFIG_AMLOGIC_AUDIO_DSP=y`, `CONFIG_AMLOGIC_SND_SOC_AUGE=y`

## Display — IS31FL3279 at 0x34

7-segment clock display + weather icons + 5 RGB LEDs on a single IS31FL3279.
Accessed via `/dev/LED_Display_cdev` (2-byte writes: register, value).

Register encoding: `row << 4 | column`
- Columns 0x0–0xc: display segments
- Column 0xa: rain (row 0 = 0x0a), thunder (row 1 = 0x1a)
- Columns 0xd/0xe/0xf: RGB LEDs (rows 0–4 = LED 1–5)
- Column 0xf rows 5–8: display enable registers (0x5f, 0x6f, 0x8f)

Note: Register 0x4f (row 4, col 0xf) is LED5 Blue — NOT a display enable despite stock firmware writing 0xaa to it.

Config: `CONFIG_AMLOGIC_LEDSCREEN_IS31FL3279=y`, `CONFIG_AMLOGIC_LEDSCREEN=y`

### AW20108 at 0x3a (unused)

Auxiliary LED controller. No kernel driver bound. Compatible: `awinic, AW20108`.
Config: `CONFIG_AMLOGIC_LEDSCREEN_AW20108=y`

### LED Ring (IS31FL3279 RGB columns)

5 RGB LEDs, right-to-left (LED 1 = rightmost). Mapped to techo5's 12-segment ring model.
LED5 Blue (register 0x4f) was previously skipped due to believed display conflict — now cleared to 0x00 at init.

Config: `CONFIG_AMLOGIC_LEDRING=y`

### sys_led

Single system LED via `/sys/class/leds/sys_led` (PWM-backed).
Currently unused (brightness=0). Purpose unknown — possibly power indicator on board.

Config: `CONFIG_AMLOGIC_LED_SYS=y`, `CONFIG_LEDS_PWM=y`

## Sensors

### STK3311 at I2C bus 1, address 0x48

Sensortek STK3311 ambient light + proximity sensor.
Driver: `STK3311` (builtin). Bus 1 is on AO domain (ff805000).

Config: `CONFIG_AMLOGIC_L_P_SENSOR=y`, `CONFIG_AMLOGIC_SENSOR=y`

### MC3416 at I2C bus 1, address 0x4c

mCube MC3416 3-axis accelerometer.
Driver: `MC3416` (builtin). Same AO-domain I2C bus.

Config: `CONFIG_AMLOGIC_G_SENSOR=y`

### SAR ADC

Amlogic SAR ADC at ff809000 (`amlogic,meson-axg-saradc`).
Used for ADC keypad (not for buttons on Iris — GPIO-based).

Config: `CONFIG_AMLOGIC_SARADC=y`

## Buttons / Input

### GPIO Buttons (active on Iris)

| GPIO | Function | Active Low |
|------|----------|------------|
| 411 | Mute/Alarm (wecker) | Yes |
| 417 | Volume Down | Yes |
| 418 | Volume Up | Yes |
| 504 | Action (assistant) | Yes |

Additional GPIOs exported but unused by echod: 414, 416, 453, 500.

### Hardware Mute Switch (back of device)

Physical toggle directly wired to microphone and display mute icon LED.
NOT readable via GPIO, ADC, or any software interface.
Completely independent of echod — hardware-level mic disconnect.

### ADC Keypad

`amlogic, adc_keypad` — present but not used for buttons on Iris (GPIO-based).

Config: `CONFIG_AMLOGIC_ADC_KEYPADS=y`, `CONFIG_AMLOGIC_GPIO_KEY=y`

## GPIO Controllers

| Chip | Base | GPIOs | Purpose |
|------|------|-------|---------|
| gpiochip411 | 411 | PERIPHS (EE domain) | Main GPIO bank |
| gpiochip497 | 497 | AOBUS (AO domain) | Always-on GPIO bank |

Pinctrl drivers:
- `amlogic,meson-axg-periphs-pinctrl` at ff634480
- `amlogic,meson-axg-aobus-pinctrl` at ff800014

Config: `CONFIG_AMLOGIC_PINCTRL_MESON_AXG=y`, `CONFIG_AMLOGIC_PINCTRL_MESON_AXG_PMX=y`

## Networking

### WiFi

Broadcom BCM43xx via `dhd.ko` (loadable module).
Interface: `wlan0`. Signal: -48 dBm.

Config: `CONFIG_AMLOGIC_WIFI=y`

### Bluetooth

QCA via `hci_uart.ko` + `btqca.ko` (loadable modules).
Interface: `hci0` (UART). Name: `Lenovo Smart Clock-C58`.

Config: `CONFIG_BT_HCIUART_QCA=y`, `CONFIG_BT_QCA=m`

### Ethernet (USB RNDIS)

USB gadget `usb0` interface (RNDIS). Used for ADB over network.

Config: `CONFIG_USB_CONFIGFS_RNDIS=y`

## USB

| Controller | Address | Type |
|------------|---------|------|
| DWC2 | ff400000 | USB 2.0 OTG (device mode for ADB) |
| DWC3 | ff500000 | USB 3.0 host (via XHCI) |
| USB2 PHY | ffe09000 | `amlogic, amlogic-new-usb2` |
| USB3 PHY | ffe09080 | `amlogic, amlogic-new-usb3` |

Config: `CONFIG_USB_DWC3_HOST=y`, `CONFIG_AMLOGIC_USB2PHY=y`, `CONFIG_AMLOGIC_USB3PHY=y`

## PWM

Three PWM controllers:
- `amlogic,axg-ao-pwm` at ff802000 (AO domain)
- `amlogic,axg-ao-pwm` at ff807000 (AO domain)
- `amlogic,axg-ee-pwm` at ffd1b000 (EE domain)

`pwm-leds` platform device present (drives `sys_led`).

Config: `CONFIG_AMLOGIC_PWM=y`, `CONFIG_LEDS_PWM=y`

## Clocks

- `amlogic,axg-clkc` — main EE clock controller (ff63c000)
- `amlogic,axg-aoclkc` — AO clock controller
- `arm, scpi-clks` — SCPI clock interface (CPU frequency scaling)
- `amlogic, axg-audio-clocks` — audio PLL and dividers

Config: `CONFIG_AMLOGIC_GX_CLK=y`, `CONFIG_AMLOGIC_COMMON_CLK_SCPI=y`

## Security / TrustZone

- OP-TEE: `optee.ko` + `optee_armtz.ko` (loadable modules)
- Secure monitor: `amlogic, secmon`
- Efuse: `amlogic, efuse`
- DMA crypto: `amlogic,aes_dma` + `amlogic,sha_dma`
- Unifykey: `amlogic, unifykey`

Config: `CONFIG_AMLOGIC_SEC=y`, `CONFIG_AMLOGIC_CRYPTO=y`

## Misc

| Component | Compatible | Purpose |
|-----------|-----------|---------|
| Watchdog | `amlogic, meson-wdt` at ffd0f0d0 | Hardware watchdog |
| RTC | `amlogic, aml_vrtc` | Virtual RTC |
| IR remote | `amlogic, aml_remote` at ff808040 | IR receiver |
| IR blaster | `amlogic, aml_irblaster` | IR transmitter |
| Ramoops | at 0x07400000 | Persistent crash log (4 MB) |
| RAM dump | `amlogic, ram_dump` | Debug |
| DDR bandwidth | `amlogic, ddr-bandwidth` | Performance monitor |
| DMC monitor | `amlogic, dmc_monitor` | Memory controller |
| Thermal | `amlogic, aml-thermal` + CPU/GPU thermal | Temperature monitoring |
| JTAG | `amlogic, jtag` | Debug port (exposed) |
| RNG | `amlogic,meson-rng` at ff634018 | Hardware RNG |
| SPI | `amlogic,meson-axg-spicc` x2 | SPI controllers |

## Kernel Modules (loadable)

| Module | Size | Purpose |
|--------|------|---------|
| dhd | 1.4 MB | Broadcom WiFi (BCM43xx) |
| hci_uart | 29 KB | Bluetooth HCI UART |
| btqca | 16 KB | Qualcomm Bluetooth |
| optee | 49 KB | OP-TEE client |
| optee_armtz | 33 KB | OP-TEE ARM TrustZone |
| snd-aloop | (available) | ALSA loopback (not loaded) |
| ddr_window | (available) | DDR debug tool |
| ath/ath10k | (available) | Atheros WiFi (not used) |
| gspca_main | (available) | USB webcam (not used) |
| lcd | (available) | LCD backlight (not used) |

## Key Kernel Configs for Custom Kernel

Essential configs to preserve for Iris functionality:

```
# SoC / Platform
CONFIG_AMLOGIC_DRIVER=y
CONFIG_AMLOGIC_MESON64_VERSION=y
CONFIG_AMLOGIC_IOMAP=y
CONFIG_AMLOGIC_GX_REBOOT=y
CONFIG_AMLOGIC_GX_SUSPEND=y

# Audio (critical)
CONFIG_AMLOGIC_SND_SOC_AUGE=y
CONFIG_AMLOGIC_SND_SOC_SN5805=y
CONFIG_AMLOGIC_SND_SOC_AD82128=y
CONFIG_AMLOGIC_AUDIO_DSP=y
CONFIG_AMLOGIC_SND_SPLIT_MODE=y

# Display + LEDs
CONFIG_AMLOGIC_LEDSCREEN_IS31FL3279=y
CONFIG_AMLOGIC_LEDRING=y
CONFIG_AMLOGIC_LED_SYS=y

# Sensors
CONFIG_AMLOGIC_L_P_SENSOR=y
CONFIG_AMLOGIC_G_SENSOR=y
CONFIG_AMLOGIC_SENSOR=y

# I2C
CONFIG_AMLOGIC_I2C_MASTER=y

# Storage
CONFIG_AMLOGIC_NAND=y
CONFIG_MTD_UBI=y

# USB
CONFIG_AMLOGIC_USB2PHY=y
CONFIG_AMLOGIC_USB3PHY=y
CONFIG_USB_DWC3_HOST=y

# Input
CONFIG_AMLOGIC_GPIO_KEY=y
CONFIG_AMLOGIC_SARADC=y

# Networking
CONFIG_AMLOGIC_WIFI=y

# Clocks/Power
CONFIG_AMLOGIC_GX_CLK=y
CONFIG_AMLOGIC_COMMON_CLK_SCPI=y
CONFIG_AMLOGIC_CPUFREQ=y
CONFIG_AMLOGIC_PWM=y

# Pinctrl
CONFIG_AMLOGIC_PINCTRL_MESON_AXG=y
CONFIG_AMLOGIC_PINCTRL_MESON_AXG_PMX=y

# Thermal
CONFIG_AMLOGIC_THERMAL=y
CONFIG_AMLOGIC_TEMP_SENSOR=y
```

## Notes for Kernel Replacement

1. **Audio DSP**: The SN5805 has a hardware DSP that stock firmware used. echod currently
   runs software DSP (ASP) on the CPU, causing music stutter. Switching to hardware DSP
   via `tas58051_dsp_write` would free CPU cycles and improve audio quality.

2. **Kernel version**: Stock is 4.9.113 (vendor BSP). The mainline kernel has Amlogic AXG
   support from ~5.0 onwards. Key drivers to check for mainline:
   - Audio: `sound/soc/meson/` (axg-tdm, axg-pdm, axg-fifo, axg-card)
   - Pinctrl: `drivers/pinctrl/meson/` (axg)
   - Clock: `drivers/clk/meson/` (axg)
   - NAND: needs Amlogic MTD driver (not mainlined for AXG as of 5.x)

3. **Display driver**: IS31FL3279 and AW20108 are vendor drivers, not mainline. Need
   to port or use userspace I2C (current approach via /dev/LED_Display_cdev works).

4. **WiFi**: Broadcom `dhd.ko` is a vendor driver. May need `brcmfmac` for mainline.

5. **Bluetooth**: QCA UART — well supported in mainline.

6. **Boot**: Android boot.img with kernel + ramdisk + DTB. Command line:
   `root=/dev/ubi0_0 rootfstype=ubifs init=/sbin/init`
