# Investigation Tools

Python scripts used during reverse engineering of the Lenovo Smart Clock
Essential (Alexa). These are research tools, not part of the unlock or
install workflow.

## Scripts

| Script | Purpose |
|--------|---------|
| `luna-unlock.py` | Original unlock for the **Google model** (CD-4N341Y) — not for the Alexa model |
| `probe.py` | SoC probe using pyamlboot park method |
| `inject_adbd.py` | Build data overlay with ADB daemon enabled |
| `dump_boot.py` | Dump boot/recovery partitions via burn mode |
| `mega_dump.py` | Full NAND dump |
| `nand_dump.py` | NAND partition dump |
| `nand_dump_bootrom.py` | Dump via boot ROM |
| `nand_probe.py` | NAND geometry probe |
| `dump_configs.py` | Extract rootfs configs |
| `explore_data.py` | Browse extracted rootfs |
| `browse_fs.py` | Interactive filesystem browser |
| `brute_scan.py` | DRAM address brute-force scan |
| `brute.py` | Brute-force helpers |
| `find_factorymode.py` | Locate factory_mode env variable in NAND |
| `verify_env.py` | Verify U-Boot env after write |
| `set_fastboot.py` | Set fastboot mode via burn mode |
| `unlock_full.py` | Full unlock sequence (root + bootloader) |
| `unlock_lock.py` | Lock/unlock toggle |
| `enable_jtag.py` | Enable JTAG debug interface |
| `identify.py` / `identify2.py` / `identify3.py` | SoC identification probes |

## Requirements

All scripts need `pyamlboot` and a device in Amlogic USB burn mode (`1b8e:c003`).

```
pip install pyamlboot
```
