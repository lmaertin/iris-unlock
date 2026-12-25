# techo5 Iris Port

Port of [techo5-dot](https://github.com/HuskerMinion/techo5-dot) (echod) to the **Lenovo Smart Clock Essential with Alexa** (CD-4N342Y, codename "Iris").

This turns the Iris into a Home Assistant voice satellite via ESPHome API, the same way techo5 works on Echo Dots.

## Quick Start

1. **Unlock** the device with [iris-unlock](../) (`iris_unlock.py --unlock`)
2. **Install** techo5: `./install-iris.sh --name "My Clock" --wifi "MyNetwork" --wifi-pass "secret"`
3. **Add** in Home Assistant as an ESPHome device using the printed HA key

## Hardware

- **SoC**: Amlogic A113X (AXG), 4x Cortex-A53, aarch64
- **OS**: Buildroot (not Android/Fire OS)
- **Display**: IS31FL3279 at I2C 0x34 — drives both the 7-segment clock and 5 RGB LEDs
- **Speaker**: AD82128 (ESMT) amplifier at I2C 0x2d (kernel driver: sn5805), PCM playback on hw:0,0
- **Microphones**: PDM array on hw:0,1, S32_LE, 4 channels (2 active + 2 dead lanes)
- **WiFi**: BCM43456 (AP6256), SDIO, dual-band, managed by wpa_supplicant
- **Buttons**: Vol- (GPIO 417), Vol+ (GPIO 418), Action (GPIO 504), Alarm/Dismiss (GPIO 411)
- **Mute**: Hardware switch on the back — cuts microphones and lights mute display icon independently of software
- **Light Sensor**: STK3311 at I2C 0x48 — ambient light + proximity via IIO

## Files

Source files live under `echod/internal/` mirroring the techo5 tree. Build with `-tags dot,iris`.

### Directory layout

```
techo5-iris/
  echod/internal/           # Go source (drop into techo5 echod/internal/)
    cli/echod/clock.go
    feature/clockdisplay/   # iris.go, iris_stub.go, clockdisplay.go
    hardware/
      ambient/              # stk3311.go (light sensor), ambient.go
      buttons/codes_iris.go
      gpio/gpio_iris.go
      led/                  # iris.go, iris_stub.go
      mic/device_iris.go
      privacy/platform_iris.go
      segclock/             # iris.go, iris_stub.go, segclock.go
      speaker/paths_iris.go
    layout/                 # iris.go, iris_stub.go, board_iris.go
  speaker/                  # Tuning files deployed to /rom/tuning/
    EQ_100.cfg              # 1024-tap FIR EQ from stock tonlyeq
    MBCL.cfg                # Limiter (-1 dB speaker protection)
  S99techo5                 # Init script for /rom/etc/init.d/
  deploy.sh                 # Redeploy script (binary + tuning + init)
  install-iris.sh           # Full initial setup after unlock
```

### Existing files that need `!iris` added to their build tag

These files in techo5 must have `&& !iris` appended to their `//go:build` constraint so the iris-specific replacements compile instead:

| File | Original tag | New tag |
|------|-------------|---------|
| `hardware/mic/device_dot.go` | `dot && !donut && !cannoli` | `dot && !donut && !cannoli && !iris` |
| `hardware/speaker/paths_dot.go` | `dot && !donut && !cannoli` | `dot && !donut && !cannoli && !iris` |
| `hardware/speaker/paths_dot_test.go` | `dot && !donut && !cannoli` | `dot && !donut && !cannoli && !iris` |
| `hardware/speaker/paths_radar_dot.go` | `dot && !donut && !cannoli` | `dot && !donut && !cannoli && !iris` |
| `hardware/speaker/paths_radar_dot_test.go` | `dot && !donut && !cannoli` | `dot && !donut && !cannoli && !iris` |
| `hardware/gpio/gpio.go` | `dot` | `dot && !iris` |
| `hardware/privacy/platform_dot.go` | `dot && !donut && !cannoli` | `dot && !donut && !cannoli && !iris` |
| `hardware/buttons/codes_dot.go` | `dot` | `dot && !iris` |
| `layout/board_dot.go` | `dot && !cannoli` | `dot && !cannoli && !iris` |

### Other modifications to existing techo5 files

- `hardware/segclock/segclock.go` — `altBackend` interface, `Face` extended with Temperature, Humidity, Weekday, WeatherIcon, WeatherIcon2, Rain, Celsius
- `feature/clockdisplay/clockdisplay.go` — Calls `irisWeather()` for auxiliary display
- `cli/echod/clock.go` — Initialize Iris Face fields with defaults
- `hardware/led/led.go` — `iris bool` field on `Ring`, iris dispatch in `SetFrame()`
- `hardware/mic/cancel.go` — `Refs == 0` guard in `referenceInto()`
- `layout/mac_idme.go` — `Iris()` added to MAC fallback condition

## Building

From the techo5 `echod/` module directory:

```bash
cd echod
CGO_ENABLED=0 GOOS=linux GOARCH=arm GOARM=7 go build -tags 'dot,iris' -o ../echod-iris ./cmd/echod
```

> **Note:** The Iris userspace is **armhf (32-bit ARM)** despite the aarch64 kernel. Use `GOARCH=arm GOARM=7`, not `arm64`.

## Installing

For a fresh device (after running `iris_unlock.py --unlock`):

```bash
./install-iris.sh --name "Kitchen Clock" --wifi "MyNetwork" --wifi-pass "secret"
```

This stops Alexa, generates a Home Assistant key, deploys echod + tuning + init script, configures WiFi, and starts echod. The HA key is backed up to `backups/<serial>/home-assistant.key`.

For redeployment (updating echod on an already-set-up device):

```bash
./deploy.sh echod-iris
```

echod starts on port 6053 (ESPHome API) and 8928 (sendspin). Add it in Home Assistant as an ESPHome device.

### Speaker tuning

The tuning files in `speaker/` were extracted from the stock firmware's `tonlyeq` ALSA plugin (`libasound_module_pcm_tonlyeq.so`). The plugin contains a 10-band parametric EQ that corrects for the Iris speaker enclosure. The PEQ parameters were converted to a 1024-tap FIR filter (`EQ_100.cfg`) and paired with a passthrough limiter (`MBCL.cfg`). This enables techo5's Bass/Treble/Speaker EQ entities in Home Assistant.

## What works

- Clock display (7-segment time via IS31FL3279)
- Full auxiliary display: temperature, humidity, weekday indicator, weather icons
- Weather icon mapping with `-night`/`-day` suffix stripping for HA conditions
- Thunderstorm (0x1a) and rain (0x0a) icons as dedicated registers
- LED ring (5 LEDs, mapped from techo5's 12-segment model)
- Speaker (AD82128/SN5805 amp, stock init registers + tonlyeq EQ tuning)
- Bass / Treble / Speaker EQ (via asp chain with extracted FIR tuning)
- Microphones (2 active PDM mics, S32_LE→S24_3LE conversion)
- Hardware mute via back switch (mutes mic + lights mute display icon)
- Mute LED on GPIO 500 (for HA-driven software mute)
- Volume buttons, action button, alarm dismiss button
- Adaptive display brightness via STK3311 light sensor
- WiFi management (wpa_supplicant via ESPHome API / Improv BLE)
- ESPHome/Home Assistant integration
- Wake word selection (microWakeWord models)
- NTP time sync (after WiFi connects)

### Display features

The IS31FL3279 drives the full Lenovo display including auxiliary segments beyond the clock:

| Area | Registers | Source |
|------|-----------|--------|
| Time (HH:MM) | cols 1–4 | System clock |
| Colon | 0x4a, 0x5a | Always on |
| Alarm dot | 0x6a | Lit when an ESPHome alarm is set |
| AM/PM | 0x3a / 0x2a | 12-hour mode |
| Temperature | cols 7–8, unit at 0xc | HA weather entity |
| Humidity | cols 5–6 | HA weather entity |
| Weekday indicator | col 9 (rows 0–6 = Sun–Sat) | System clock |
| Weather icons | col 0xb (rows 0–6) | HA weather entity condition |
| Thunderstorm | 0x1a | HA weather condition |
| Rain | 0x0a | HA weather condition |
| Mute icon | hardware-driven | Back mute switch |

Temperature and humidity require a Home Assistant weather entity (e.g. `weather.home`) configured in the ESPHome device settings. The weekday indicator and alarm dot work without any HA configuration.

### Button mapping

| Button | GPIO | Function |
|--------|------|----------|
| Vol- | 417 | Volume down (repeats on hold) |
| Vol+ | 418 | Volume up (repeats on hold) |
| Action | 504 | Invoke assistant (long hold: reset WiFi) |
| Alarm | 411 | Dismiss/snooze ringing alarm (no-op otherwise) |
| Mute switch (back) | n/a | Hardware mic mute + display icon (not readable in software) |

## What's not implemented

- Rain LED (register 0x0a confirmed from stock firmware, lights during boot splash, but does not respond to software writes — may need kernel-level init)
- AW20108 auxiliary display controller (I2C 0x3a, no driver bound)

See [echod_test_results.md](echod_test_results.md) for detailed hardware test results.
