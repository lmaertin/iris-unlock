# echod test results on Iris (CD-4N342Y)

Built: `echod` from techo5 repo, `-tags dot,iris`, `GOOS=linux GOARCH=arm64`, static binary (~61MB).
Installed to `/rom/usr/local/bin/echod` via ADB.
Tested: 2026-12-24

## Full Daemon — WORKS

All services start successfully within seconds:
- ESPHome API on port 6053 (name: `smart-clock-27bc58`)
- Sendspin on port 8928
- Home Assistant connects, 8 entities followed, 6 other devices in house discovered
- mDNS advertising on both IPv4 and IPv6
- Board detected as "iris" / "Lenovo Smart Clock Essential (iris)"

Init script `/etc/init.d/S99techo5`:
- Stops Alexa services (S48avs, S47kvs, etc.)
- Sets up wpa_supplicant socket symlink
- Syncs NTP in background
- Starts echod via `start-stop-daemon -S -b -m -p PID -a /rom/usr/local/bin/echod -- run`
- Stop/start/restart all tested and working

## Clock Display — WORKS

- IS31FL3279 via `/dev/LED_Display_cdev`
- 4 digits + colon + alarm dot
- Wall clock service running (adaptive brightness, 12h/24h)
- `echod tools clock show HH:MM` confirmed

## LED Ring — WORKS

- 5 RGB LEDs on IS31FL3279
- Red, green, blue, off all tested
- 12 techo5 segments mapped to 5 LEDs

## Speaker — WORKS

- TAS5805M on PCM device 0 (TDM-C)
- 48kHz playback
- Sendspin media player connected to HA

## Microphones — WORKS

- PDM device 1, S32_LE, 4 channels, 16 kHz
- 2 active mics (ch0, ch1); ch2+ch3 dead
- S32_LE→S24_3LE repacking
- No ADC routing errors (empty adcs list)

## Mute — WORKS (software-only)

- Software mute via `privacy/platform_iris.go`
- "held by the running daemon: Home Assistant and the screen show it"

## Buttons — WORKS

- mc3416_input (event0): mute key 473
- adc_keypad (event3): vol-/vol+/action
- aml_vkeypad and input_btrcu excluded as non-buttons

## WiFi — WORKS

- BCM43456, connected to configured network
- wpa_supplicant managed, wpa_cli working
- NTP synced after WiFi connect

## Mixer — WORKS

- 40 controls visible, all functional
- No ADC_PDM routing errors
- Volume controls working

## No Errors

The only non-critical messages:
- "no eMMC found; no flash wear sensors" (expected: NAND/UBI, not eMMC)
- "room brightness comes from the light sensor service; no lux file on this board" (ALS reads 0)
- "disabling driver boot animation failed" (no 0x003f device on this board)
- "bluetooth audio not up yet" (bluealsa not configured)
