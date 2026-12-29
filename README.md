# iris-unlock

Root & unlock tool for the **Lenovo Smart Clock Essential with Alexa**
(CD-4N342Y, Amlogic A113X). Writes a valid data partition via the SoC's USB
burn mode to enable ADB root access, and optionally unlocks the bootloader
for fastboot flashing. Pure [pyamlboot](https://github.com/superna9999/pyamlboot) —
no vendor tools, no additional hardware beyond soldering 4 test pads.

> **Not for the Google model.** The Google Assistant version (CD-4N341Y, "Luna")
> uses different firmware and a different unlock method. See
> [luna-clockd](https://github.com/lmaertin/luna-clockd) for the Google model.

## What it does

1. Catches the Amlogic USB burn-mode window at power-on
2. Parks the burn-mode server and writes a data partition overlay that enables
   ADB root (`ro.debuggable=1`, `adbd` running as root)
3. Optionally unlocks the bootloader (`factory_mode=0`, `lock=00000000`)

After unlock, partitions can be flashed via `fastboot flash`.

## Quick start

Solder USB wires to the 4 test pads on the power board (see [HOWTO](HOWTO.md)),
then run:

```bash
curl -sL https://raw.githubusercontent.com/lmaertin/iris-unlock/main/run.sh | sudo bash
```

With bootloader unlock:

```bash
curl -sL https://raw.githubusercontent.com/lmaertin/iris-unlock/main/run.sh | sudo bash -s -- --unlock-bootloader
```

**Requires Linux** (tested on CachyOS / Arch). The Amlogic USB burn-mode protocol
does not work reliably on macOS. The script installs
[pyamlboot](https://github.com/superna9999/pyamlboot) from GitHub (the PyPI
release is incomplete) and `mtd-utils` automatically. Start the script, then
plug in power — it catches the burn window by itself.

See [HOWTO.md](HOWTO.md) for the full step-by-step guide.

## Manual usage

If you prefer to set things up yourself:

```bash
pip install "git+https://github.com/superna9999/pyamlboot.git"
sudo python3 iris_unlock.py                        # root only
sudo python3 iris_unlock.py --unlock-bootloader    # root + unlock bootloader
```

Requires Linux, Python 3.6+, `mtd-utils` (for `mkfs.ubifs`) and USB access to
the device in burn mode (`1b8e:c003`). pyamlboot must be installed from GitHub —
the PyPI release (1.0.0) is missing the `bulkCmd` method needed for the
burn-mode command protocol.

## After unlocking

With ADB root access you can install custom firmware. See
[techo5-lenovo](https://github.com/lmaertin/techo5-lenovo/tree/main/tools/linux/iris)
for running TECHO5 on the Iris.

## Notes

- The unlock survives factory resets — it is a persistent partition write
- This never touches the system partition; a full re-flash restores stock
- The hardware mute switch on the back independently controls mic and display
  mute icon — it is not visible in software

## Acknowledgements

- [luna-clockd](https://github.com/lmaertin/luna-clockd) — unlock method for the
  Google model (CD-4N341Y) of the same clock; the Amlogic burn-mode approach used
  here is based on that work
- [pyamlboot](https://github.com/superna9999/pyamlboot) by Neil Armstrong
  (superna9999) and contributors (Apache-2.0) — the Amlogic USB burn-mode protocol
  library this tool is built on
- [techo5](https://github.com/HuskerMinion/techo5) by HuskerMinion — the custom
  firmware platform that runs on the unlocked device

## License

[MIT](LICENSE)

## Disclaimer

For your own device only. Unlocks vendor restrictions and voids any
remaining warranty. Provided as-is.
