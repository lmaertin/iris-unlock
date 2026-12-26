# Investigations

Research, debugging scripts and hardware exploration notes gathered while
developing iris-unlock and the techo5 Iris port.

## Contents

| Path | Description |
|------|-------------|
| `erkenntnisse.md` | Master notes document (German) — hardware findings, register maps, boot flow |
| `echod_test_results.md` | Detailed echod hardware test results (I2C, GPIO, ALSA, display) |
| `tools/` | Python scripts for reverse engineering (NAND dumps, env brute-force, rootfs extraction) |
| `dumps/` | Binary dumps from the device (boot, NAND, rootfs) — gitignored, large |
| `gpl-source/` | Lenovo's GPL source release — gitignored, ~2 GB |
| `photos/` | Board photos (audio board, test pads) — gitignored |
| `ubifs_overlay/` | UBIFS overlay filesystem used for the data partition write — gitignored |
| `data_overlay.ubifs` | Built overlay image — gitignored |
| `nand_dumps/` | Raw NAND partition dumps — gitignored |
| `bootmode.py` | Switch boot mode (normal/fastboot/burn) via USB |
| `demo_animation.sh` | IS31FL3279 display + RGB LED animation demo |
| `display.sh` | Interactive display register test (set/read individual segments) |
| `test_sensor_display.sh` | STK3311 light/proximity sensor live display on 7-segment |

## Note on `tools/luna-unlock.py`

This is the original unlock script for the **Google Assistant model** (CD-4N341Y, "Luna").
It is kept here for reference — it uses a different method (U-Boot env `factory_mode`)
and is **not compatible** with the Alexa model (CD-4N342Y) that iris-unlock targets.
