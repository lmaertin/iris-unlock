# iris-unlock

Root & unlock tool for the **Lenovo Smart Clock Essential with Alexa**
(CD-4N342Y, Amlogic A113X). Writes a valid data partition via the SoC's USB
burn mode to enable ADB root access, and optionally unlocks the bootloader
for fastboot flashing. Pure [pyamlboot](https://github.com/superna9999/pyamlboot) —
no vendor tools, no additional hardware beyond soldering 4 test pads.

> **Not for the Google model.** The Google Assistant version (CD-4N341Y, "Luna")
> uses different firmware and a different unlock method. This tool targets the
> Alexa model only.

## What it does

1. Catches the Amlogic USB burn-mode window at power-on
2. Parks the burn-mode server and writes a data partition overlay that enables
   ADB root (`ro.debuggable=1`, `adbd` running as root)
3. Optionally unlocks the bootloader (`factory_mode=0`, `lock=00000000`)

After unlock, partitions can be flashed via `fastboot flash`.

## Requirements

- Soldered USB connection to the 4 test pads on the power board (see [HOWTO](HOWTO.md))
- Python 3.6+
- `pip install pyamlboot` (from git for the latest API)
- `mtd-utils` (for `mkfs.ubifs`)
- Linux host with USB access to the device in burn mode (`1b8e:c003`)

## Usage

```
sudo python3 iris_unlock.py                # root only
sudo python3 iris_unlock.py --unlock       # root + unlock bootloader
```

Start the script, then plug in power. It catches the burn window by itself.
See [HOWTO.md](HOWTO.md) for the full step-by-step guide.

## Installing TECHO5

After unlocking, install [TECHO5 for Lenovo](https://github.com/lmaertin/techo5-lenovo)
to turn the clock into a Home Assistant voice satellite:

```bash
git clone https://github.com/lmaertin/techo5-lenovo.git
cd techo5-lenovo/tools/linux/iris
./install-iris.sh --name "Kitchen Clock" --wifi "MyNetwork" --wifi-pass "secret"
```

See the [install guide](https://github.com/lmaertin/techo5-lenovo/blob/main/docs/install-iris.md)
and the [Iris board README](https://github.com/lmaertin/techo5-lenovo/blob/main/tools/linux/iris/README.md)
for details.

The techo5-iris sources in this repository are a reference copy; the canonical
install scripts and support files live in
[techo5-lenovo/tools/linux/iris/](https://github.com/lmaertin/techo5-lenovo/tree/main/tools/linux/iris).

## Notes

- The unlock survives factory resets — it is a persistent partition write
- This never touches the system partition; a full re-flash restores stock
- The hardware mute switch on the back independently controls mic and display
  mute icon — it is not visible in software

## Credits

- [pyamlboot](https://github.com/superna9999/pyamlboot) by Neil Armstrong
  (superna9999) and contributors (Apache-2.0): the Amlogic USB burn-mode
  protocol library this tool is built on. It is a dependency, not bundled here.

## License

No rights reserved: dedicated to the public domain under
[CC0 1.0](LICENSE) (where that isn't possible, CC0's fallback license grants
everything). Use, change and share it however you like, no credit needed.

## Disclaimer

For your own device only. Unlocks vendor restrictions and voids any
remaining warranty. Provided as-is.
