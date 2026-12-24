# echod test results on Iris (CD-4N342Y)

Built: `echod` from techo5 repo, `-tags dot,iris`, `GOOS=linux GOARCH=arm64`, static binary (~61MB).
Installed to `/rom/usr/local/bin/echod` via ADB.

Custom files added to techo5 for Iris support:
- `internal/hardware/mic/device_iris.go` — Iris device config (4ch S32_LE PDM, 2 active mics)
- `internal/hardware/mic/device_dot.go` — added `!iris` build constraint
- `internal/hardware/mic/cancel.go` — handle Refs=0 (no hardware loopback)
- `internal/hardware/segclock/iris.go` — IS31FL3279 clock display backend
- `internal/hardware/segclock/iris_stub.go` — stub for non-iris builds
- `internal/hardware/segclock/segclock.go` — altBackend interface, dispatch to iris
- `internal/hardware/led/iris.go` — IS31FL3279 RGB LED ring (5 LEDs mapped from 12 segments)
- `internal/hardware/led/iris_stub.go` — stub for non-iris builds
- `internal/hardware/led/led.go` — iris field in Ring, dispatch in SetFrame/Frame
- `internal/hardware/speaker/paths_iris.go` — Iris speaker config (PlaybackDevice=0, TAS5805M)
- `internal/hardware/speaker/paths_dot.go` — added `!iris` build constraint (and test/radar files)
- `internal/layout/iris.go` — `Iris() bool { return true }`
- `internal/layout/iris_stub.go` — `Iris() bool { return false }`
- `internal/layout/board_iris.go` — Board detection: returns "iris" / "Lenovo Smart Clock Essential"
- `internal/layout/board_dot.go` — added `!iris` build constraint
- `internal/layout/mac_idme.go` — added Iris fallback to wlan0 MAC (like Sparrow)
- `internal/hardware/gpio/gpio_iris.go` — Software-only mute stubs (no hardware GPIO on Iris)
- `internal/hardware/gpio/gpio.go` — added `!iris` build constraint
- `internal/hardware/privacy/platform_iris.go` — Software-only mute platform
- `internal/hardware/privacy/platform_dot.go` — added `!iris` build constraint
- `internal/hardware/buttons/codes_iris.go` — Iris button mapping (473=Mute, 114/115=Vol, 116=Action)
- `internal/hardware/buttons/codes_dot.go` — added `!iris` build constraint

## Full Daemon — WORKS

```
echod run
```

All major services start successfully:
- `service started service=api` — ESPHome API on port 6053
- `service started service=speaker` — TAS5805M on device 0
- `service started service=capture` — PDM mic array
- `service started service="clock display"` — IS31FL3279 7-segment
- `service started service=ring` — IS31FL3279 RGB LEDs
- `service started service=wake` — wake word detection
- Sendspin on port 8928
- Board detected as "iris" (was "biscuit" before)

Init script installed: `/rom/etc/init.d/S99techo5` (stops Alexa, sets up WiFi, syncs NTP, starts echod)

## Speaker — WORKS

- PCM device 0 (TDM-C), 48kHz
- TAS5805M amp responds, tone plays correctly

## Microphones — WORKS

- PDM device 1, S32_LE, 4 channels, 16 kHz
- `device_iris.go` wraps S32_LE→S24_3LE conversion
- 2 active mics (ch0, ch1); ch2+ch3 are unconnected PDM lanes
- No hardware loopback (Refs=0)

## Clock Display — WORKS

- IS31FL3279 via `/dev/LED_Display_cdev`
- 4 digits, colon, alarm dot all functional
- altBackend interface in segclock: dispatches to iris driver when present

## LED Ring — WORKS

- 5 RGB LEDs on IS31FL3279 columns 0xd/0xe/0xf, rows 0-4
- 12 techo5 segments mapped to 5 LEDs by averaging adjacent segments

## WiFi — WORKS

- BCM43456, SDIO, dual-band
- wpa_supplicant running with control socket
- echod's lib/wifi can manage connections via wpa_cli/ESPHome API

## Mute — WORKS (software-only)

- No hardware GPIO mute on Iris
- Software mute via `privacy/platform_iris.go`
- Mute button is key 473 from mc3416_input (accelerometer tap)
- Daemon reports: "held by the running daemon"

## Buttons — WORKS

4 physical buttons mapped:
- Vol- (KEY_VOLUMEDOWN 114, adc_keypad)
- Vol+ (KEY_VOLUMEUP 115, adc_keypad)
- Mic Mute (key 473, mc3416_input)
- Alarm off / Action (KEY_POWER 116, adc_keypad)

Non-button devices excluded: `input_btrcu`, `aml_vkeypad`

## Board Detection — WORKS

- Detected as "iris" (was "biscuit" / Echo Dot 2 before)
- Model: "Lenovo Smart Clock Essential (iris)"
- Name: "Smart Clock"

## NTP — CONFIGURED

- Init script runs `ntpdate` in background after WiFi setup
- Uses NTP servers from `/etc/default/ntpd`
- Retries up to 5 times with 2s delay
- Needs WiFi connection to work (device currently disconnected)

## ADC_PDM Mixer — FIXED

- Empty `adcs` list suppresses TLV320-style mixer control errors
- No ADC routing needed on AXG PDM codec

## Hardware inventory

| Component | Status | I2C | Notes |
|-----------|--------|-----|-------|
| TAS5805M (speaker amp) | WORKS | 0x31 bus 0 | echod recognizes as "sn5805" |
| IS31FL3279 (display+RGB) | WORKS | 0x34 bus 0 | Clock + 5 RGB LEDs |
| AW20108 (aux display) | DETECTED | 0x3a bus 0 | No driver bound |
| STK3311 (light sensor) | PARTIAL | 0x48 bus 1 | Proximity works, ALS reads 0 |
| MC3416 (accelerometer) | WORKS | 0x4c bus 1 | Reports valid xyz, mute button |
| Bluetooth (HCI) | UP | UART | hci0 running |
| WiFi (BCM43456) | UP | SDIO | Scan works, wpa_supplicant managed |

## Key differences from Echo Dot

| Feature | Echo Dot 3/4 | Iris (CD-4N342Y) |
|---------|-------------|-------------------|
| PCM playback | device 23 | device 0 (TDM-C) |
| PCM capture | device 24 (S24_3LE) | device 1 PDM (S32_LE) |
| LED ring | IS31FL3236 (sysfs frame) | IS31FL3279 (LED_Display_cdev) |
| Clock display | LP5036 (sysfs frame) | IS31FL3279 (shared with ring) |
| Mute | Hardware GPIO (MTK pin 87) | Software-only (mc3416 key 473) |
| OS | Fire OS (Android) | Buildroot (Linux) |
| Flash | eMMC | NAND/UBI |
| WiFi management | Android properties | wpa_supplicant/wpa_cli |

## Remaining items

1. **WiFi connection**: Device needs to be connected to WiFi via ESPHome API / Home Assistant
2. **Light sensor ALS**: Photodiode reads 0 — likely physically blocked in hardware design
3. **AW20108**: Auxiliary display controller at 0x3a, no driver bound — potential for future use
4. **Storage**: echod (61MB) installed on /rom (had to remount RW). /data only 11.6MB.
