# Investigations

Research, debugging scripts and hardware exploration notes gathered while
developing iris-unlock and the techo5 Iris port.

## Contents

| Path | Description |
|------|-------------|
| `erkenntnisse.md` | Master notes document (German) — hardware findings, register maps, boot flow |
| `echod_test_results.md` | Detailed echod hardware test results (I2C, GPIO, ALSA, display) |
| `tools/` | Python scripts used during reverse engineering (NAND dumps, SoC probing, env brute-force) |
| `dumps/` | Binary dumps from the device (boot, NAND, rootfs) — gitignored, large |
| `gpl-source/` | Lenovo's GPL source release — gitignored, ~2 GB |
| `photos/` | Board photos (audio board, test pads) — gitignored |
| `ubifs_overlay/` | UBIFS overlay filesystem used for the data partition write — gitignored |
| `data_overlay.ubifs` | Built overlay image — gitignored |
| `nand_dumps/` | Raw NAND partition dumps — gitignored |
| `bootmode.py` | Early boot-mode experiments |
| `demo_animation.sh` | Display animation demo |
| `display.sh` | Display register test script |
| `calibrate_buttons.sh` | Button GPIO calibration script |
| `test_sensor_display.sh` | Light/proximity sensor display test |

## Note on `tools/luna-unlock.py`

This is the original unlock script for the **Google Assistant model** (CD-4N341Y, "Luna").
It is kept here for reference — it uses a different method (U-Boot env `factory_mode`)
and is **not compatible** with the Alexa model (CD-4N342Y) that iris-unlock targets.
