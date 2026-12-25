# Lenovo Smart Clock Essential (Alexa) — Erkenntnisse

**Modell:** CD-4N342Y (Alexa Built-in) — NICHT CD-4N341Y (Google Assistant)  
**FCC ID:** O57CD4N342Y  
**Datum:** 2026-12-23

---

## Hardware

| Komponente | Details |
|---|---|
| **SoC** | Amlogic A113X (AXG), 4x Cortex-A53 |
| **DTB Modell** | `axg_s420_v03` |
| **NAND Flash** | Macronix MX30LF4G28AD-TI, 512 MB SLC NAND (TSOP48) |
| **NAND Page Size** | 4 KB (0x1000), OOB 256 Bytes, Erase Block 256 KB (0x40000) |
| **WiFi** | AP6256 (BCM43456) |
| **Audio** | TAS5805 Amplifier |
| **USB VID/PID** | 1b8e:c003 (Amlogic Boot ROM / Burn Mode) |
| **Seriennummer** | REDACTED |
| **Bootloader** | 01.01.230215.144721 |
| **MAC** | REDACTED |

### Boards
- **Mainboard** (40-LXIRIS-MAD4Y1): A113X SoC unter Heatsink, NAND, WiFi, 2x5 Pin Connector
- **Audio/Power Board** (40-LXIRIS-DCD2Y): TAS5805, USB Test Pads (hier sind die USB-Leitungen angelötet)
- **Display Driver Board** (40-LXIRIS9MIC2Y1): Kleine grüne Platine
- **Display LED Board** (J1662AB-16): Pins: NC, NC, SDB, SCL, SDA, GND, GND, 3.3V, MUTE, 5V

### 2x5 Connector (oberhalb Display)
- **KEIN UART!** Nur I2C (D2=SDA, D3=SCL) + 143 kHz Touch Controller Scan Clock
- Bestätigt durch sigrok-Analyse bei 1 MHz und 4 MHz Sample Rate
- Geht zum Mainboard, ist für die Touch-Buttons auf der Oberseite

### UART (noch nicht physisch gefunden)
- Laut DTS: uart_AO_a auf GPIOAO_0 (TX) / GPIOAO_1 (RX) @ 115200 Baud
- Auch uart_AO_b verfügbar (alternative Pins)
- Kernel bootargs: `console=tty1,115200 earlycon=aml_uart,0xff803000`
- Physische Pads auf dem Mainboard noch nicht identifiziert

### JTAG (aus DTB)
- **jtag_apao_pins**: `jtag_ao_tdi`, `jtag_ao_tdo`, `jtag_ao_clk`, `jtag_ao_tms` (AO-Domain)
- **jtag_apee_pins**: `jtag_tdo_x`, `jtag_tdi_x`, `jtag_clk_x`, `jtag_tms_x` (EE-Domain)
- Variable `jtag` jetzt auf `enable` gesetzt (überlebt Reboot)

---

## NAND Partitions (aus DTB)

| # | Name | Größe | Hex |
|---|---|---|---|
| 0 | **logo** | 32 MB | 0x02000000 |
| 1 | **recovery** | 32 MB | 0x02000000 |
| 2 | **rsv** | 8 MB | 0x00800000 |
| 3 | **tee** | 8 MB | 0x00800000 |
| 4 | **crypt** | 32 MB | 0x02000000 |
| 5 | **misc** | 32 MB | 0x02000000 |
| 6 | **instaboot** | 4 MB | 0x00400000 |
| 7 | **boot** | 32 MB | 0x02000000 |
| 8 | **system** | 2048 MB | 0x80000000 |
| 9 | **cache** | 512 MB | 0x20000000 |
| 10 | **data** | Rest | 0xFFFFFFFF |

### MTD Partitions (aus /proc/mtd)

| Device | Größe | Name |
|--------|-------|------|
| mtd0 | 4 MB | bootloader |
| mtd1 | 8 MB | tpl |
| mtd2 | 2 MB | misc |
| mtd3 | 2 MB | logo |
| mtd4 | 16 MB | recovery |
| mtd5 | 15 MB | boot |
| mtd6 | 250 MB | system |
| mtd7 | 203 MB | data |

### I2C Busses (aus FDT)

| Bus | Adresse | Geräte |
|-----|---------|--------|
| i2c0 | 0x1f000 | — |
| **i2c1** | **0x1e000** | **IS31FL3279 (0x34), AW20108 (0x3a), sn5805/ad82128 (0x31)** |
| i2c2 | 0x1d000 | — |
| i2c3 | 0x1c000 | — |
| i2c_AO | 0x5000 (AO-Bus) | stk3311 (0x48, Lichtsensor), MC3416 (0x4c, G-Sensor) |

### Kernel Config (aus /proc/config.gz)
- `CONFIG_AMLOGIC_LEDSCREEN=y`
- `CONFIG_AMLOGIC_LEDSCREEN_IS31FL3279=y`
- `CONFIG_AMLOGIC_LEDSCREEN_AW20108=y`
- `CONFIG_AMLOGIC_LED=y` / `CONFIG_AMLOGIC_LED_SYS=y` / `CONFIG_AMLOGIC_LEDRING=y`
- `CONFIG_AMLOGIC_I2C=y` / `CONFIG_AMLOGIC_I2C_MASTER=y`

### Sensoren (aus FDT)
- **stk3311** @ I2C_AO 0x48 — Lichtsensor (Auto-Helligkeit, gesteuert von `lpsensor`)
- **MC3416** @ I2C_AO 0x4c — Beschleunigungssensor (gesteuert von `gsensor`)
  - `interrupt_pin` = GPIOAO_10
  - `MIC_MUTE_gpio` = GPIOAO_3 (auch der Upgrade-Button!)

### Dumps (in /home/lukas/luna-unlock/dumps/)

| Datei | Größe | Inhalt |
|---|---|---|
| config.gz | 9.5 KB | Kernel Config (/proc/config.gz) |
| fdt.dtb | 48 KB | Live Device Tree (/sys/firmware/fdt) |

---

## USB Burn Mode

- ~750ms Fenster beim Cold Boot, pyamlboot kann das Device "parken"
- Sobald geparkt, bleibt USB-Verbindung stabil (kein Timeout)
- **U-Boot erreichbar** — `version` Befehl gibt `success` zurück

### Funktionierende Befehle (über bulkCmd)
| Befehl | Ergebnis |
|---|---|
| `version` | `success` |
| `setenv <var> <val>` | `success` (Wert darf nicht zu lang sein!) |
| `saveenv` | `success` (**persistiert ins NAND!**) |
| `store init 1` | `success` |
| `store disprotect` | `success` |
| `disk_initial 0` | `success` |
| `nand info` | `success` |
| `nand read` | `success` (ab Offset 0x20000, Offset 0 failed) |
| `mtdparts` | `success` |
| `printenv` | `success` (Output geht in DRAM, nicht über USB) |
| `readSimpleMemory` | funktioniert (native Boot ROM API) |
| `update` | Triggert Disconnect (Neustart in Update-Modus) |

### NICHT funktionierende Befehle
| Befehl | Ergebnis |
|---|---|
| `getenv <var>` | `failed:` (für ALLE Variablen) |
| `amlnf info` | `failed:` |
| `store list` | `failed:` |
| `nand read 0x... 0x0 ...` | `failed:` (Offset 0 nicht lesbar) |
| `readMedia` | Gibt 0 Bytes zurück |
| `setenv` mit langem Wert | `send-failed` (USB-Paket zu groß) |

---

## U-Boot Environment — Vollständig rekonstruiert

### Boot-Flow Variablen (aus DRAM String-Dump)

**preboot** (wird zuerst ausgeführt):
```
run bcb_cmd; run factory_reset_poweroff_protect;
run upgrade_check;
i2c mw 1f 3.1 0 2; i2c mw 1f 1.1 fc 2;
run storeargs; run switch_bootmode;
```

**storeargs** (baut die Kernel bootargs):
```
get_bootloaderversion;
setenv bootargs ${initargs} logo=${display_layer},loaded,androidboot.selinux=${EnableSelinux}
  androidboot.firstboot=${firstboot} jtag=${jtag};
setenv bootargs ${bootargs} androidboot.hardware=amlogic
  androidboot.bootloader=${bootloader_version}
  androidboot.build.expect.baseband=N/A;
run cmdline_keys;
```
→ **`EnableSelinux` und `jtag` werden direkt in die Kernel bootargs eingebaut!**

**switch_bootmode** (entscheidet Boot-Modus):
```
get_rebootmode;
if test ${reboot_mode} = factory_reset; then run recovery_from_flash;
else if test ${reboot_mode} = update; then run update;
else if test ${reboot_mode} = cold_boot; then run try_auto_burn;
else if test ${reboot_mode} = fastboot; then fastboot;
fi;fi;fi;fi;
```

**storeboot** (normaler Boot):
```
get_system_as_root_mode; echo system_mode: ${system_mode};
if test ${system_mode} = 1; then
  setenv bootargs ${bootargs} ro rootwait skip_initramfs;
else
  setenv bootargs ${bootargs} ${fs_type};
fi;
if imgread kernel ${boot_part} ${loadaddr}; then bootm ${loadaddr}; fi;
run storeargs; run update;
```

**cmdline_keys** (Device-Identität):
```
if keyman init 0x1234; then
  if keyman read usid ${loadaddr} str; then
    setenv bootargs ${bootargs} androidboot.serialno=${usid};
    setenv serial ${usid};
  else
    setenv bootargs ${bootargs} androidboot.serialno=1234567890;
  fi;
  if keyman read mac ${loadaddr} str; then
    setenv bootargs ${bootargs} mac=${mac} androidboot.mac=${mac};
  fi;
  if keyman read deviceid ${loadaddr} str; then
    setenv bootargs ${bootargs} androidboot.deviceid=${deviceid};
  fi;
fi;
```

**upgrade_key** (Hardware-Taste):
```
if gpio input GPIOAO_3; then echo detect upgrade key; run update; fi;
```
→ **GPIOAO_3 LOW beim Boot = Update-Modus!**

**irremote_update** (IR-Fernbedienung):
```
if irkey 2500000 0xe31cfb04 0xb748fb04; then echo read irkey ok!;
  if itest ${irkey_value} == 0xe31cfb04; then run update;
  else if itest ${irkey_value} == 0xb748fb04; then run update;
  fi;fi;
fi;
```

**recovery_from_sdcard**:
```
if fatload mmc 0 ${loadaddr} aml_autoscript; then autoscr ${loadaddr}; fi;
if fatload mmc 0 ${loadaddr} recovery.img; then
  if fatload mmc 0 ${dtb_mem_addr} dtb.img; then echo sd dtb.img loaded; fi;
  wipeisb; setenv bootargs ${bootargs} ${fs_type}; bootm ${loadaddr};
fi;
```
→ **`aml_autoscript` auf SD-Karte = beliebige U-Boot Befehle ausführen!**

**recovery_from_udisk** (gleiches über USB-Stick):
```
if fatload usb 0 ${loadaddr} aml_autoscript; then autoscr ${loadaddr}; fi;
if fatload usb 0 ${loadaddr} recovery.img; then
  if fatload usb 0 ${dtb_mem_addr} dtb.img; then echo udisk dtb.img loaded; fi;
  wipeisb; setenv bootargs ${bootargs} ${fs_type}; bootm ${loadaddr};
fi;
```

**update**:
```
run usb_burning; run sdc_burning;
if mmcinfo; then run recovery_from_sdcard; fi;
if usb start 0; then run recovery_from_udisk; fi;
run recovery_from_flash;
```

**try_auto_burn**:
```
update 700 750;
```

### Aktuelle Kernel Bootargs (nach unseren Änderungen)
```
init=/init console=tty1,115200 no_console_suspend
earlycon=aml_uart,0xff803000
ramoops.pstore_en=1 ramoops.record_size=0x8000 ramoops.console_size=0x4000
logo=,loaded,androidboot.selinux=permissive
androidboot.firstboot=1
jtag=enable
androidboot.hardware=amlogic
androidboot.bootloader=01.01.230215.144721
androidboot.build.expect.baseband=N/A
androidboot.serialno=REDACTED
androidboot.rpmb_state=0
```
→ **SELinux=permissive und jtag=enable sind AKTIV!**

### Stored Keys (im Key-Manager)
| Key | Typ | Beschreibung |
|---|---|---|
| usid | raw | Device Serial (REDACTED) |
| mac | mac | MAC-Adresse |
| mac_bt | mac | Bluetooth MAC |
| mac_wifi | mac | WiFi MAC |
| deviceid | raw | Device ID |
| secure_boot_set | raw | **Secure Boot Key!** |
| pcba_sn | raw | PCB Seriennummer |
| lang / country | raw | Sprache/Land |
| locale_lang / locale_region | raw | Lokale |
| colour | raw | Gerätefarbe |
| pro_certs | raw | Produktionszertifikate |
| avs_key | raw | **Alexa Voice Service Key** |
| silence_upgraded_key | raw | Stille-Upgrade Key |
| DhaKeyprkey | raw | DHA Private Key |
| DhaCertcert / DhaCert2cert | raw | DHA Zertifikate |
| idmeSerial / idmeDeviceType | raw | **Amazon IDME Identity** |
| pid | raw | Produkt-ID |
| dss_pub_key | raw | DSS Public Key |
| client_id | raw | Client ID |
| ffsPin | raw | FFS (Frustration-Free Setup) PIN |
| cloud_pubkey | raw | Cloud Public Key |
| ts_deviceid | raw | TS Device ID |
| root_prvkey | raw | **Root Private Key!** |
| https_prvkey | raw | HTTPS Private Key |
| http_cert | raw | HTTP Zertifikat |

---

## Durchgeführte Änderungen

### Versuch 1: setenv + saveenv (21:49 Uhr)
```
setenv jtag enable       → success
saveenv                  → success
setenv factory_mode 1    → success
setenv EnableSelinux permissive → success
saveenv                  → success
```

### Verifikation nach Reboot (21:53 Uhr)
- Variablen überleben Reboot (**saveenv persistiert ins NAND!**)
- `androidboot.selinux=permissive` ist in den Kernel bootargs **AKTIV**
- `jtag=enable` ist in den Kernel bootargs **AKTIV**
- Aber: kein ADB-Device auf USB (Alexa-Firmware hat keinen ADB-Daemon)

### Versuch 2: unlock_full.py (21:58 Uhr)
```
store init 1     → success
store disprotect → success
disk_initial 0   → success
nand info        → success
setenv initargs  → send-failed (zu langer Wert für USB)
saveenv          → success
update           → DISCONNECTED (Device startet neu)
```

---

## ATTACK VECTORS

### 1. ⭐ FASTBOOT MODE (höchste Priorität!)
```
setenv reboot_mode fastboot
```
Wenn `reboot_mode=fastboot`, führt U-Boot `fastboot` aus → direkter Zugriff auf alle Partitionen!
Problem: `reboot_mode` wird von `get_rebootmode` gelesen (aus speziellem Register, nicht env).
**Lösung:** `switch_bootmode` direkt mit `run fastboot` überschreiben.

### 2. ⭐ SD-KARTE mit aml_autoscript (sehr vielversprechend!)
U-Boot führt `autoscr` auf `aml_autoscript` von SD-Karte aus!
→ Beliebige U-Boot-Befehle über SD-Karte einschleusen!
Aufrufkette: `update` → `recovery_from_sdcard` → `fatload mmc 0 ${loadaddr} aml_autoscript`
**Nötig:** `reboot_mode` auf `update` oder `cold_boot` setzen, oder GPIOAO_3 brücken.

### 3. ⭐ GPIOAO_3 Upgrade Button
```
if gpio input GPIOAO_3; then echo detect upgrade key; run update; fi;
```
GPIOAO_3 auf GND legen beim Boot → automatisch Update-Modus → sucht SD/USB!
**Muss auf dem Mainboard identifiziert werden.**

### 4. IR-Remote Update
IR-Codes `0xe31cfb04` oder `0xb748fb04` beim Boot senden → Update-Modus.

### 5. bootcmd auf fastboot ändern
```
setenv bootcmd fastboot
saveenv
```
→ Device startet immer in Fastboot statt normalem Boot!
**VORSICHT:** Kann nur über USB burn mode rückgängig gemacht werden.

### 6. switch_bootmode hijacken
```
setenv switch_bootmode fastboot
saveenv
```

### 7. Direct NAND Write
`nand read` funktioniert → `nand write` könnte auch gehen.
Partitionen direkt über NAND beschreiben (boot, system, recovery).

---

## Fastboot Mode

### Versuch 3: bootcmd=fastboot (22:30 Uhr)
```
setenv bootcmd fastboot → success
saveenv                 → success
```
→ Nach Reboot: Device meldet sich als `18d1:0d02` (Google Celkon A88 = Amlogic Fastboot)

### Fastboot Probe
```
fastboot getvar all:
  secure: yes
  unlocked: no
  serialno: REDACTED
  is-userspace: no
```
**ALLE** Fastboot-Befehle (oem unlock, flash, erase, boot) scheitern mit `secure boot device`.
→ Fastboot war nutzlos wegen Secure Boot — **BIS ZUM UNLOCK (siehe unten)**.

### Bootloader Unlock (ERFOLG!)

**Methode:** Über den Burn-Mode (1b8e:c003) mit `pyamlboot` die U-Boot-Environment modifiziert:
```
setenv lock 00000000    → success
setenv bootcmd fastboot → success
saveenv                 → success
```

**Ergebnis nach Reboot in Fastboot:**
```
fastboot getvar all:
  secure: no          ← war "yes"!
  unlocked: yes       ← war "no"!
  serialno: REDACTED
```

**Flash-Test erfolgreich:**
```
fastboot flash boot boot.bin → OKAY (12 MB in 1.3s)
```

**Wichtig:** 
- Der `lock`-Wert in der nand_env wird vom Bootloader bei jedem normalen Boot zurückgesetzt
- Änderung über `/dev/nand_env` im laufenden Linux reicht NICHT
- Nur über den Burn-Mode (vor U-Boot-Init) bleibt die Änderung wirksam
- Die eFuse `secure_boot_set` war nie gebrannt (size=0, exist=none) — der Lock war rein softwareseitig
- `oem device-info` und `flashing unlock` geben weiterhin "secure boot device" (OEM-spezifische Befehle nicht implementiert), aber Standard-Flash funktioniert

---

## Filesystem Exploration (via U-Boot UBI)

### Root Filesystem (ubi0:rootfs)
- Mountbar über `ubi part system` → `ubifsmount ubi0:rootfs`
- 214.1 MB gesamt, 106.3 MB belegt (50%)
- **adbd** existiert unter `/usr/bin/adbd` — hat aber kein eigenes Init-Script
- **sshd** Script unter `/etc/init.d/S50sshd` — start() Funktion ist AUSKOMMENTIERT

### Overlay-Mechanismus (vollständig dekodiert)
1. `rcS` startet `S02overlayfs` als ERSTES
2. `S02overlayfs` → `datamount` + `overlaymount`
3. `datamount`: UBI attach data-Partition → mount als `/data`
4. `overlaymount`: `mount -t overlay` mit `/data/overlay/upper` über rootfs → `pivot_root /mnt /rom`
5. **Alles in `/data/overlay/upper/` überschreibt das Root-Filesystem!**

### Data-Partition
- UBI-formatiert, aber war initial LEER (kein Volume vorhanden)
- `ubi part data` = success, aber `ubifsmount` = failed (kein Volume)

---

## ADB Injection — ERFOLG! 🎉 (22:55 Uhr)

### Methode
1. **UBIFS Image erstellt** (`data_overlay.ubifs`, 3.1 MB):
   ```
   mkfs.ubifs -r ubifs_overlay -m 4096 -e 253952 -c 2048 -o data_overlay.ubifs
   ```
   Overlay-Verzeichnisstruktur:
   ```
   ubifs_overlay/
   ├── upper/etc/init.d/S01adbd      (ADB Daemon starten)
   ├── upper/etc/init.d/S01telnetd   (Telnet Backup)
   ├── upper/etc/init.d/S50sshd      (SSHD fix, nicht auskommentiert)
   └── work/
   ```

2. **Via USB Burn Mode injiziert** (`inject_adbd.py`):
   ```
   setenv bootcmd 'run storeboot' + saveenv  → Boot wiederherstellen
   store init 1                               → NAND initialisieren
   ubi part data                              → Data-Partition attachen
   ubi remove data                            → Altes Volume löschen
   ubi create data 0x1000000 dynamic          → 16 MB Volume erstellen
   writeSimpleMemory 0x08000000 <image>       → 3.1 MB in DRAM laden (9s, 350 KB/s)
   ubi write 0x8000000 data 0x326000          → UBIFS auf Volume schreiben → SUCCESS!
   reset                                      → Reboot
   ```

3. **Ergebnis**: Nach normalem Boot meldet sich das Gerät als ADB Device!
   ```
   lsusb: Bus 001 Device 077: ID 18d1:4e26 Google Inc. p212
   adb devices: REDACTED device
   adb shell: / #    ← ROOT SHELL!
   ```

### Wichtige Erkenntnis
**ADB war schon immer in der Original-Firmware aktiv!**
Das Script `S03usbgadget` konfiguriert RNDIS + ADB via configfs.
Unser Overlay war für ADB **nicht nötig** — der entscheidende Schritt war:
1. Ein gültiges UBI-Volume "data" auf der Data-Partition erstellen
2. bootcmd zurück auf `run storeboot` setzen (weg von fastboot)

Ohne mountbares `/data` konnte `S02overlayfs` → `datamount` nichts mounten,
was den gesamten Boot-Prozess beeinträchtigte.

---

## System-Analyse (via ADB Shell)

### Firmware-Version
```
Build:    axg_s420_a6432_release
Version:  OTA ota.2302151140.090
OS:       Buildroot 2020.02.1
Kernel:   Linux 4.9.113 aarch64 (SMP PREEMPT, Feb 15 2023)
Produkt:  ClockIris (Lenovo)
Typ:      eng (Engineering Build!)
```

### Dateisystem
```
/dev/ubi0_0  → /rom      (rootfs, 214 MB, ro)
/dev/ubi1_0  → /data     (user data, 11.6 MB, rw)
overlay      → /         (data/overlay/upper über rootfs)
```

### Netzwerk-Interfaces
| Interface | IP | Funktion |
|---|---|---|
| lo | 127.0.0.1 | Loopback |
| usb0 | 192.168.5.1/24 | USB RNDIS (wird von tonlymain runtergefahren!) |
| wlan0 | (nicht verbunden) | WiFi (BCM, wpa_supplicant) |

### USB Gadget (S03usbgadget)
- VID: 0x18D1, PID: 0x4E26 (Composite: RNDIS + ADB)
- Configfs-basiert: `/sys/kernel/config/usb_gadget/amlogic`
- UDC: `ff400000.dwc2_a`
- **Ethernet-Flackern auf Host**: `tonlymain_Lv1.sh` führt `ifconfig usb0 down` aus,
  nachdem alle Services gestartet sind → Host-NetworkManager sieht Link-Wechsel

### Laufende Prozesse (Haupt-Services)

#### Amazon/Alexa Stack
| PID | Prozess | Funktion |
|---|---|---|
| 2902 | SampleApp | **Alexa AVS SDK** (AlexaClientSDKConfig.json) |
| 2315 | ace_eventmgr | Amazon Common Environment Events |
| 2319 | ffs_test_server | Frustration-Free Setup Server |
| 2983 | ffsd_test | FFS Client (auto-Modus) |
| 2721 | MRMApp | Multi-Room Music (MRMConfig.json) |

#### Tonly OEM Stack
| PID | Prozess | Funktion |
|---|---|---|
| 2610 | tonly_program | **Haupt-Applikation** (main_config.json) |
| 2586 | StateMach | UI State Machine |
| 2587 | ledscreen | LED/Segment-Display Steuerung |
| 2556 | ledmngr | Status-LED Management |
| 2609 | tl_miniplayer | Lokaler Media Player (TTS, Sounds, White Noise) |
| 2716 | tonly_button | Button-Handler (+/- Vol, Mic Mute, Alexa) |
| 2717 | tonly_base | Basis-Services |
| 2612 | tonly_ota | OTA Update Client (swupdate) |
| 2555 | intercom | Intercom-Feature |

#### System/IPC
| PID | Prozess | Funktion |
|---|---|---|
| 2396 | eipcd | **Tonly IPC Message Bus** (MSG_AVS_*, MSG_BT_*, etc.) |
| 2406 | tl_acfg | Config Manager (SQLite: /data/cm_acfg.db) |
| 2417 | cm_acfg | Config Manager Client |
| 2246 | adbd | ADB Daemon |
| 2758 | usb_monitor | USB Status Monitor |

#### Audio/Media
| PID | Prozess | Funktion |
|---|---|---|
| 2530 | wpa_supplicant | WiFi (nl80211, BCM) |
| 2495 | dnsmasq | DNS/DHCP für AP-Modus bei Setup |
| 2784 | bluetoothd | BlueZ Daemon |
| 2813 | btmanagerd | Bluetooth Manager |
| 2744 | brcm_patchram_plus | Broadcom BT Firmware Loader |
| 2888 | bluezbled | BLE Daemon |
| 2751 | wifisvc | WiFi Service |

#### Sensoren
| PID | Prozess | Funktion |
|---|---|---|
| 2613 | lpsensor | Lichtsensor (Auto-Helligkeit) |
| 2614 | gsensor | G-Sensor (Lage-Erkennung?) |
| 2350 | input_eventd | Input Event Handler |

### App-Architektur / IPC

**eipcd** ist der zentrale Message Bus (Tonly-proprietär). Alle Apps kommunizieren über Messages:
- `MSG_AVS_VOICE_WAKE_UP` → miniplayer spielt Wake-Sound
- `MSG_TONLY_SYNC_MINIPLAYER_VOLUME` → Lautstärke-Feedback-Sound
- `MSG_BUTTON_MIC_MUTE_ON/OFF` → Privacy-Mode Sounds
- `MSG_BT_CONNECTED/DISCONNECTED` → Bluetooth TTS
- `MSG_OTA_PROCESSING` → OTA-Status Sounds
- `MSG_FIRST_WHITE_NOISE` bis `MSG_SIXTH_WHITE_NOISE` → 6 White-Noise-Sounds

**Boot-Reihenfolge** (tonlymain_Lv1.sh):
```
eipcd → tl_acfg → cm_acfg → (wlan0 warten) → intercom → ledmngr →
StateMach → ledscreen → dbus → tl_miniplayer → tonly_program →
avs_moniter.sh (→ SampleApp) → tonly_ota → lpsensor → gsensor →
ffsd-check.sh → tonly_button → tonly_base → MRMApp
```

### Alexa-Konfiguration
- **Client ID**: amzn1.application-oa2-client.cb394876e42b47719c3f20f8905dfae9
- **Product ID**: Lenovo_CD_4N342Y
- **Wake Word Engine**: PryonLite (Modell: `/etc/awwe/D.en-US.alexa.bin`)
- **Locales**: de-DE, en-US, en-GB, es-ES, fr-FR, it-IT, hi-IN, etc.
- **Spotify**: Client ID 664bbbde590740a28f624c58bd502a9a, via librespot + MRM SDK
- **Multi-Room Music**: WHA v1.4, Spotify eSDK 3.20 + Audible
- **Auth**: CBL (Code-Based Linking), Token in `/data/token.json` (leer = nicht registriert)

### Web-Interface
Eingebauter Webserver unter `/var/www/`:
- `index.html` — Hauptseite
- `wifilist.html` — WiFi-Setup
- `spotify.html` — Spotify-Einrichtung
- `soundbar.html` — Soundbar/Audio-Einstellungen
- `system.html` — Systeminfo
- `swupdate/` — Firmware-Update Interface
- `cgi-bin/`: main.cgi, getinfo.cgi, settoken.cgi, Setdeviceinfo.cgi, soundbar.cgi

### Features
- Alexa Voice Service (AVS SDK SampleApp)
- Wake Word "Alexa" (PryonLite Engine)
- Spotify Connect (librespot + eSDK)
- Multi-Room Music / Whole Home Audio
- Bluetooth Audio (A2DP, HFP)
- 6 White-Noise-Sounds (Wind, Wellen, Feuer, Regen, Dschungel, Stadt)
- LED-Segment-Uhr-Display
- Lichtsensor für Auto-Helligkeit
- G-Sensor
- OTA Updates (swupdate)
- FFS (Frustration-Free Setup) WiFi-Einrichtung
- Web-Interface für Setup & Management

---

## Dumps (in /home/lukas/luna-unlock/dumps/)

| Datei | Größe | Inhalt |
|---|---|---|
| dram_env_384k.bin | 384 KB | U-Boot Env Hash-Tabelle |
| env_strings.txt | 11 KB | Extrahierte Strings aus Env |
| dram_bootloader_2M.bin | 2 MB | DRAM Bootloader-Bereich |
| dram_dtb.bin | 256 KB | **Device Tree Blob** (dekompilierbar!) |
| nand_bl2.bin | 512 KB | BL2 Bereich (0xFF = leer/verschlüsselt?) |
| nand_fip.bin | 1 MB | FIP Bereich (0xFF) |
| nand_env.bin | 256 KB | NAND Env Partition (0xFF) |
| printenv_loadaddr.bin | 128 KB | DRAM bei loadaddr (enthält printenv-artige Daten) |
| device_tree.dts | ~2100 Zeilen | Dekompilierter Device Tree |

---

## Boot Chain (Amlogic A113X)

```
Boot ROM (fest im SoC) → liest NAND page 0 (Config)
  ↓ Lädt BL2 von pages 0-1023 (verschlüsselt, AES-256-CBC)
BL2 (ARM Trusted Firmware) → initialisiert DDR
  ↓ Lädt FIP aus reserviertem Bereich
BL31 (Secure Monitor / TrustZone) → bleibt resident
BL33 (U-Boot 2015.01) → preboot → storeargs → switch_bootmode → storeboot
  ↓
Linux Kernel 4.9.113 (bootargs inkl. androidboot.selinux=permissive)
```

### Secure Boot
- BL2 ist verschlüsselt (AES-256-CBC)
- `secure_boot_set` Key in Key-Manager
- amlogic-usbdl (CVE-2021-0467) funktioniert NICHT auf A113X

---

## Tools & Scripts

| Script | Funktion |
|---|---|
| `brute.py` | USB Poller, verbindet automatisch beim Boot |
| `brute_scan.py` | DRAM Scanner, sucht U-Boot Env Strings |
| `find_factorymode.py` | Gezielter Scan nach factory_mode |
| `enable_jtag.py` | Setzt jtag=enable, factory_mode=1, saveenv |
| `verify_env.py` | Prüft ob Env-Änderungen Reboot überleben |
| `mega_dump.py` | Mega-Dump: DRAM, NAND, DTB, Env, printenv |
| `unlock_full.py` | store init + env changes + update trigger |
| `nand_dump.py` | NAND Dump via U-Boot nand read |
| `nand_dump_bootrom.py` | NAND Dump via native readMedia API |
| `probe.py` | SoC Probe, testet alle Befehle |
| `luna-unlock.py` | Original luna-unlock (für Google-Version) |
| `set_fastboot.py` | Setzt bootcmd=fastboot, saveenv |
| `browse_fs.py` | UBIFS Filesystem Explorer via U-Boot |
| `dump_configs.py` | Dumpt Config-Dateien aus rootfs |
| `explore_data.py` | Data-Partition Explorer + Config Dump |
| `inject_adbd.py` | **UBIFS Overlay Injection** (ADB enablen) |

---

## Overlay-Dateien (in /home/lukas/luna-unlock/ubifs_overlay/)

| Datei | Funktion |
|---|---|
| `upper/etc/init.d/S01adbd` | ADB Daemon starten (USB Gadget + adbd) |
| `upper/etc/init.d/S01telnetd` | Telnet als Backup-Zugang |
| `upper/etc/init.d/S50sshd` | SSHD mit aktiver start()-Funktion |

---

## Gedumpte Config-Dateien (in dumps/rootfs/)

| Datei | Inhalt |
|---|---|
| `etc/datamount` | Data-Partition UBI mount Script |
| `etc/overlaymount` | OverlayFS + pivot_root Mechanismus |
| `etc/init.d/S02overlayfs` | Overlay-Starter (ruft datamount + overlaymount) |
| `etc/init.d/rcS` | Haupt-Init-Script |
| `etc/inittab` | Init-Tabelle (ttyS0 Shell, telnetd auskommentiert) |
| `etc/fstab` | Filesystem-Tabelle (kein /data Mount!) |

---

## LED Display — Vollständige Register-Map (IS31FL3279)

**Chip:** IS31FL3279 @ I2C 0x34, gesteuert über `/dev/LED_Display_cdev`  
**Protokoll:** 2-Byte-Writes: `{register, brightness}` — 0x00=aus, 0xaa=an, 0xff=max  
**Register-Encoding:** Upper Nibble = Row (Segment), Lower Nibble = Column (Position)  
**Init-Sequenz:** `0x4f 0xaa`, `0x5f 0xaa`, `0x8f 0xaa` (DISPLAY_ON)  
**WICHTIG:** Jeder Write muss einzeln sein (2 Bytes pro `printf > /dev/LED_Display_cdev`)

### 7-Segment Layout
```
  aaa    = Row 6 (0x6_)
 f   b   = Row 1 (0x1_)  Row 5 (0x5_)
  ggg    = Row 0 (0x0_)
 e   c   = Row 2 (0x2_)  Row 4 (0x4_)
  ddd    = Row 3 (0x3_)
```

### Haupt-Ziffern (Cols 1–4)

| Register | Digit 1 | Digit 2 | Digit 3 | Digit 4 |
|----------|---------|---------|---------|---------|
| Row 6 (a, oben) | 0x61 | 0x62 | 0x63 | 0x64 |
| Row 5 (b, oben-rechts) | 0x51 | 0x52 | 0x53 | 0x54 |
| Row 4 (c, unten-rechts) | 0x41 | 0x42 | 0x43 | 0x44 |
| Row 3 (d, unten) | 0x31 | 0x32 | 0x33 | 0x34 |
| Row 2 (e, unten-links) | 0x21 | 0x22 | 0x23 | 0x24 |
| Row 1 (f, oben-links) | 0x11 | 0x12 | 0x13 | 0x14 |
| Row 0 (g, mitte) | 0x01 | 0x02 | 0x03 | 0x04 |

### Font-Tabelle (welche Rows auf 0xaa setzen)

| Ziffer | Segments | Rows |
|--------|----------|------|
| 0 | a,b,c,d,e,f | 1,2,3,4,5,6 |
| 1 | b,c | 4,5 |
| 2 | a,b,d,e,g | 0,2,3,5,6 |
| 3 | a,b,c,d,g | 0,3,4,5,6 |
| 4 | b,c,f,g | 0,1,4,5 |
| 5 | a,c,d,f,g | 0,1,3,4,6 |
| 6 | a,c,d,e,f,g | 0,1,2,3,4,6 |
| 7 | a,b,c | 4,5,6 |
| 8 | a,b,c,d,e,f,g | 0,1,2,3,4,5,6 |
| 9 | a,b,c,d,f,g | 0,1,3,4,5,6 |

### Doppelpunkt

| Register | Element |
|----------|---------|
| 0x4a | Unterer Doppelpunkt-Punkt |
| 0x5a | Oberer Doppelpunkt-Punkt |

### Kleine Ziffern — Wetter-Info (Cols 5–8)

Gleiches 7-Segment-Layout wie Haupt-Ziffern.
- **Col 5–6:** Luftfeuchtigkeit (2 Ziffern, z.B. "88" %)
- **Col 7–8:** Temperatur Zehner/Einer (2 Ziffern, z.B. "88" in -188°F)

| Register | Digit 5 | Digit 6 | Digit 7 | Digit 8 |
|----------|---------|---------|---------|---------|
| Row 6 (a) | 0x65 | 0x66 | 0x67 | 0x68 |
| Row 5 (b) | 0x55 | 0x56 | 0x57 | 0x58 |
| Row 4 (c) | 0x45 | 0x46 | 0x47 | 0x48 |
| Row 3 (d) | 0x35 | 0x36 | 0x37 | 0x38 |
| Row 2 (e) | 0x25 | 0x26 | 0x27 | 0x28 |
| Row 1 (f) | 0x15 | 0x16 | 0x17 | 0x18 |
| Row 0 (g) | 0x05 | 0x06 | 0x07 | 0x08 |

### Wochentage (Col 9)

| Register | Wochentag |
|----------|-----------|
| 0x69 | Sun |
| 0x59 | Mon |
| 0x49 | Tue |
| 0x39 | Wed |
| 0x29 | Thu |
| 0x19 | Fri |
| 0x09 | Sat |

### Indikatoren (Col 0xa)

| Register | Element |
|----------|---------|
| 0x0a | ⚠ RGB-LED (nicht Display!) |
| 0x1a | 🌩 Regenwolke mit Blitz |
| 0x2a | PM |
| 0x3a | AM |
| 0x4a | Unterer Doppelpunkt |
| 0x5a | Oberer Doppelpunkt |
| 0x6a | ⏰ Wecker-Icon |

### Wetter/Status-Icons (Col 0xb)

| Register | Icon |
|----------|------|
| 0x0b | ⚠ Warnung (! im Kreis) |
| 0x1b | 💨 Wind |
| 0x2b | ❄ Schneewolke |
| 0x3b | 🏠 Haus |
| 0x4b | 🌫 Nebel (drei horizontale Linien) |
| 0x5b | ☀ Sonne |
| 0x6b | ☁ Bewölkt |

**Laut offizieller Anleitung** hat das Display 8 Wettersymbole: Sun, Wind, Rain, Fog, Cloudy, Snow, Thunderstorm, Bad Weather.  
**Rain-LED ist auf diesem Exemplar nicht bestückt/defekt** — LED leuchtet bei keinem Register auf keinem der beiden Chips (IS31FL3279 + AW20108, alle Register getestet, 2026-12-25). Gleiches gilt für das Mic-Mute-Symbol (durchgestrichener Kreis).  
Echod nutzt ☁ Cloudy als Fallback für Regen-Bedingungen.

### Einheiten/Symbole (Col 0xc)

| Register | Symbol |
|----------|--------|
| 0x0c | dB (Lärm-Warnung) |
| 0x1c | °C |
| 0x2c | °F |
| 0x3c | Temp-Hunderter "1" unten (unteres Segment) |
| 0x4c | Temp-Hunderter "1" oben (oberes Segment) |
| 0x5c | − Minuszeichen (negative Temperatur) |
| 0x6c | % (Luftfeuchtigkeit) |

### RGB-LED Steuerung (Cols 0xd–0xf)

5 RGB-LEDs oberhalb des Displays, gesteuert über cdev-Register.  
**sysfs-Pfad blockiert** wenn `ledmngr` nicht läuft — nur cdev funktioniert zuverlässig!  
**ACHTUNG:** 0x4f = LED5 Blau UND Display-Init-Register! Nicht für Blau verwenden.

Mapping (3 Spalten × 5 Rows = 15 Kanäle):

| LED | Position | Rot (col d) | Grün (col e) | Blau (col f) | Chip-Regs |
|-----|----------|-------------|--------------|--------------|-----------|
| L5 | links | 0x4d | 0x4e | 0x4f* | 0x00,0x01,0x02 |
| L4 | | 0x3d | 0x3e | 0x3f | 0x03,0x04,0x05 |
| L3 | mitte | 0x2d | 0x2e | 0x2f | 0x06,0x07,0x08 |
| L2 | | 0x1d | 0x1e | 0x1f | 0x09,0x0a,0x0b |
| L1 | rechts | 0x0d | 0x0e | 0x0f | 0x0c,0x0d,0x0e |

*0x4f ist auch Display-Init — LED5 Blau am besten nicht nutzen oder nach Init setzen.

Rows 5–6 (0x5d/0x6d etc.) sind KEINE RGB-Register (sysfs zeigt NONE).

### AW20108 (zweiter LED-Treiber)

**Chip:** AW20108 @ I2C 0x3a — **NICHT BESTÜCKT auf diesem Board!**  
Kernel-Config `CONFIG_AMLOGIC_LEDSCREEN_AW20108=y` und DT-Node `AW20108@3A` existieren,
aber der Chip antwortet NICHT auf dem I2C-Bus (i2cdetect zeigt kein Device, i2cset/i2cget
liefern "No such device or address"). Der Kernel-Treiber-Probe scheitert (kein `driver`-Symlink
in sysfs, kein `AW20108_reg` Attribut). Chip-Select `0xF0 0x02` via cdev ist wirkungslos.  
Alle Display-LEDs hängen ausschließlich am IS31FL3279.

### Mute-LED / Rain-LED

**Rain-LED:** Nicht vorhanden. Alle 128 IS31FL3279 PWM-Register (0x00–0x7F) auf 0xFF getestet —
Rain-Symbol leuchtet bei keinem Register. AW20108 nicht bestückt. LED ist physisch nicht
verbunden auf diesem Board. Echod nutzt ☁ Cloudy als Fallback für Regen.

**Mute-Button:** NICHT auf GPIO 500! GPIO 500 (`MIC_MUTE_gpio` in debugfs) reagiert nicht
auf Tastendruck. Stattdessen: **`/dev/input/event0` (mc3416_input)**, Key-Code **0xF9 (249)**.
Die Taste ist über den MC3416-Beschleunigungssensor-Treiber geroutet (I2C bus 1, Addr 0x4C).
`tonly_button` liest GPIO 500 — das ist für dieses Board falsch/veraltet.

**Mute-LED:** Display-Connector (J1662AB-16) Pin 9 = MUTE. Welcher SoC-Pin diesen treibt: unbekannt.
Nicht auf IS31FL3279 (alle PWM-Register 0xFF getestet, kein Mute-Symbol).

Ausgeschlossene GPIOs für Mute-LED:
- GPIO 453 (GPIOA_16, `PD_gpio`) — kein Effekt
- Alle AO-Domain GPIOs (497-511) — kein Effekt
- GPIOA_10 bis GPIOA_13 (GPIO 447-450, unclaimed) — kein Effekt
- `sys_led` (PWM auf GPIOZ_4) — kein sichtbarer Effekt auf Display

**Kernel-Treiber:** Einziger bekannter ioctl: `_IOR(0x88, 2, uint32_t)` = 0x80048802 — liest
Chip-Identität ("LED_IS31FL3279"). IS31FL3279_file_ioctl ist 0x130 Bytes groß.
sysfs-Attribute unter `/sys/devices/virtual/LED_Display_cdev/LED_Display_cdev/`:
- `IS31FL3279_5LED` — 5 RGB-LED Steuerung (die 5 weißen LEDs oberhalb des Displays, 15 Reg = 5×RGB)
- `LED_type_infer` — gibt "LED_IS31FL3279" zurück
- IS31FL3279 Chip-ID (Reg 0xFC) = 0x68

### Vollständige GPIO-Belegung (aus debugfs)

**periphs-banks (GPIO 411–496, pinctrl@ff634480):**

| GPIO | Pin-Name | Richtung | Label | Funktion |
|------|----------|----------|-------|----------|
| 411 | GPIOZ_0 | in | KEY_ALARM_gpio | Wecker-Taste |
| 414 | GPIOZ_3 | in | AD_DET_IN_gpio | Audio-Erkennung |
| 415 | GPIOZ_4 | — | pwmleds | PWM_B → sys_led |
| 416 | GPIOZ_5 | out=1 | USB_PWR_gpio | USB Stromversorgung |
| 417 | GPIOZ_6 | in | VOL_sub_gpio | Vol- Taste |
| 418 | GPIOZ_7 | in | VOL_add_gpio | Vol+ Taste |
| 421 | GPIOZ_10 | in | interrupt_pin | Sensor-Interrupt |
| 446 | GPIOA_9 | out=1 | SD_gpio | IS31FL3279 SDB Enable |
| 453 | GPIOA_16 | out=1 | PD_gpio | Verstärker Power-Down? |
| 454 | GPIOA_17 | out=0 | USB_HOST_EN_gpio | USB Host Enable |
| 455 | GPIOA_18 | in | FAULT_gpio | Verstärker Fault |
| 464/465 | GPIOX_17/18 | — | sdio_wifi | WiFi SDIO |
| 479 | GPIOX_32 | out=1 | bt_rfkill | Bluetooth rfkill |

**aobus-banks (GPIO 497–511, pinctrl@ff800014):**

| GPIO | Pin-Name | Richtung | Label | Funktion |
|------|----------|----------|-------|----------|
| 500 | GPIOAO_3 | in | MIC_MUTE_gpio | Mute-Taste |
| 502 | GPIOAO_5 | out=0 | ffe09080.usb3phy | USB3 PHY |
| 503 | GPIOAO_6 | in | dc_12v_in_gpio | 12V DC Erkennung |
| 504 | GPIOAO_7 | in | KEY_PLAY_gpio | Action-Taste |
| 505 | GPIOAO_8 | in | interrupt_pin | Sensor-Interrupt #2 |
| 510 | GPIOAO_13 | out=0 | usb_switch_en_gpio | USB Switch |

**Pinmux-belegte Pins (nicht als GPIO nutzbar):**
- GPIOZ_8/9: I2C1 (STK3311, MC3416)
- GPIOAO_10/11: I2C_AO (IS31FL3279, SN5805, AD82128)
- GPIOAO_0/1: UART_AO (Konsole)
- GPIOA_0/2/3/4/5: TDM-C Audio (I2S)
- GPIOA_14/15: PDM Mikrofon
- GPIOA_19/20: SPDIF In/Out
- BOOT_0–12: NAND Flash
