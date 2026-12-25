# techo5 Iris Port

Port of [techo5-dot](https://github.com/HuskerMinion/techo5-dot) (echod) to the **Lenovo Smart Clock Essential with Alexa** (CD-4N342Y, codename "Iris").

This turns the Iris into a Home Assistant voice satellite via ESPHome API, the same way techo5 works on Echo Dots.

## Quick Start

1. **Unlock** the device with [iris-unlock](../) (`root_clock.py --unlock`)
2. **Setup** techo5: `./setup.sh --name "My Clock"`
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

These files go into techo5's `echod/internal/` tree. Build with `-tags dot,iris`.

### New files (drop in)

| File | techo5 path | Purpose |
|------|-------------|---------|
| `hardware/mic/device_iris.go` | `hardware/mic/` | PDM capture at S32_LE, repacks to S24_3LE |
| `hardware/segclock/iris.go` | `hardware/segclock/` | IS31FL3279 clock + weather/temp/humidity display |
| `hardware/segclock/iris_stub.go` | `hardware/segclock/` | Stub for non-iris builds |
| `feature/clockdisplay/iris.go` | `feature/clockdisplay/` | Feeds HA weather data and weekday into the display |
| `feature/clockdisplay/iris_stub.go` | `feature/clockdisplay/` | No-op for non-iris builds |
| `hardware/led/iris.go` | `hardware/led/` | 5 RGB LEDs mapped from 12 techo5 segments |
| `hardware/led/iris_stub.go` | `hardware/led/` | Stub for non-iris builds |
| `hardware/speaker/paths_iris.go` | `hardware/speaker/` | Speaker config (device 0, TAS5805M) |
| `hardware/gpio/gpio_iris.go` | `hardware/gpio/` | Software-only mute stubs |
| `hardware/privacy/platform_iris.go` | `hardware/privacy/` | Software mute platform |
| `hardware/buttons/codes_iris.go` | `hardware/buttons/` | Button keycode mapping |
| `layout/iris.go` | `layout/` | `Iris() bool` returns true |
| `layout/iris_stub.go` | `layout/` | `Iris() bool` returns false |
| `layout/board_iris.go` | `layout/` | Board detection ("iris") |
| `init/S99techo5` | *(device: `/etc/init.d/`)* | Init script: stops Alexa, syncs NTP, starts echod |
| `speaker/EQ_100.cfg` | *(device: `/rom/tuning/`)* | 1024-tap FIR EQ extracted from stock tonlyeq plugin |
| `speaker/MBCL.cfg` | *(device: `/rom/tuning/`)* | Limiter config (passthrough with -1 dB speaker protection) |
| `deploy.sh` | *(host)* | Deploy script: remounts /rom, pushes binary + tuning + init |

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

### Other modifications

- **`hardware/segclock/segclock.go`**: Added `altBackend` interface and dispatch in `Show()`, `ShowFace()`, `Off()`, `Find()`; extended `Face` with Iris-only fields (Temperature, Humidity, Weekday, WeatherIcon, Celsius)
- **`feature/clockdisplay/clockdisplay.go`**: Calls `irisWeather()` to fill Iris auxiliary display fields before each draw
- **`cli/echod/clock.go`**: Initialize Iris Face fields with defaults
- **`hardware/led/led.go`**: Added `iris bool` field to `Ring`, iris dispatch in `SetFrame()`, `findIrisRing()` call in `New()`
- **`hardware/mic/cancel.go`**: Added `Refs == 0` guard in `referenceInto()`
- **`layout/mac_idme.go`**: Added `Iris()` to MAC fallback condition (like Sparrow)

## Building

From the techo5 `echod/` module directory:

```bash
cd echod
CGO_ENABLED=0 GOOS=linux GOARCH=arm GOARM=7 go build -tags 'dot,iris' -o ../echod-iris ./cmd/echod
```

> **Note:** The Iris userspace is **armhf (32-bit ARM)** despite the aarch64 kernel. Use `GOARCH=arm GOARM=7`, not `arm64`.

## Deploying

Use the deploy script:

```bash
./deploy.sh echod-iris
```

This remounts `/rom` read-write, pushes the binary to `/rom/echod`, the tuning files to `/rom/tuning/`, the init script to `/rom/etc/init.d/S99techo5`, remounts read-only, and restarts echod.

Manual steps if needed:

```bash
adb shell "mount -o remount,rw /rom"
adb push echod-iris /rom/echod
adb shell "mkdir -p /rom/tuning"
adb push speaker/EQ_100.cfg /rom/tuning/EQ_100.cfg
adb push speaker/MBCL.cfg /rom/tuning/MBCL.cfg
adb push S99techo5 /rom/etc/init.d/S99techo5
adb shell "chmod +x /rom/echod /rom/etc/init.d/S99techo5"
adb shell "mount -o remount,ro /rom"
adb shell "/etc/init.d/S99techo5 restart"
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
