# Investigation Tools

Python scripts used during reverse engineering of the Lenovo Smart Clock
Essential (Alexa). These are research tools, not part of the unlock or
install workflow.

## Scripts

| Script | Purpose |
|--------|---------|
| `luna-unlock.py` | Original unlock for the **Google model** (CD-4N341Y) — not for the Alexa model |
| `inject_adbd.py` | Build data overlay with ADB daemon enabled |
| `dump_boot.py` | Dump boot/recovery partitions via burn mode |
| `mega_dump.py` | Full NAND dump (DRAM env, printenv, bootloader, partitions) |
| `nand_dump.py` | NAND partition dump via U-Boot |
| `nand_dump_bootrom.py` | NAND dump via Boot ROM (no U-Boot needed) |
| `nand_probe.py` | NAND geometry probe |
| `dump_configs.py` | Extract rootfs config files |
| `explore_data.py` | Browse extracted rootfs |
| `browse_fs.py` | Interactive UBIFS filesystem browser via burn mode |
| `brute_scan.py` | DRAM address brute-force scan for env strings |
| `find_factorymode.py` | Locate factory_mode env variable in NAND |

## Requirements

All scripts need `pyamlboot` and a device in Amlogic USB burn mode (`1b8e:c003`).

```
pip install pyamlboot
```
