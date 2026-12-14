# Lync Phone Edition (Aries / TNETV107X) — USB-Always-On Firmware Patch

Repurpose end-of-life **Polycom CX3000 / CX600** and **HP 4120** phones (Microsoft Lync Phone Edition `4.0.7577.4531`) into plug-and-play **USB speakerphones / handsets** with on-device **TI C64x+ DSP Acoustic Echo Cancellation** for **Microsoft Teams**, Zoom, or any OS audio application—**without** requiring a Lync or Skype for Business server sign-in.

> **Disclaimer:** Flashing modified firmware carries a risk of bricking your device. Always test in RAM first using `EBOOT` TFTP boot (Method A) before writing to NAND flash (Method B).

---

## Supported Devices

| Device | Platform / SoC | Firmware Directory | Notes |
| :--- | :--- | :--- | :--- |
| **Polycom CX3000** *(also CX500/CX600)* | TI TNETV107X (`Aries` / `LEO`) | [`firmware/polycom-cx3000/`](firmware/polycom-cx3000/) | CX3000 & CX600 have USB Type-B; CX500 has no USB port |
| **HP 4120** *(also HP 4110)* | TI TNETV107X (`Aries` / `LEO`, Snom OEM) | [`firmware/hp-4120/`](firmware/hp-4120/) | HP 4120 has USB Type-B; HP 4110 has no USB port |

---

## Repository Structure

```text
firmware/
├── polycom-cx3000/
│   ├── stock/4.0.7577.4531/                 # Unpatched Microsoft Lync Phone Edition
│   │   ├── ucupdates.exe
│   │   ├── extracted/
│   │   ├── cab/                             # CPE/cpe.nbt, cpe.cat, cpe_desc.xml
│   │   └── ti_mcu/devnodeServer.x64P
│   └── patched/usb-always-on-4.0.7577.4531/ # Patched USB-always-on outputs
│       ├── cpe_usb_always_on.nbt
│       ├── nk_usb_always_on.bin
│       ├── patch_report.txt
│       └── SHA256SUMS.txt
└── hp-4120/
    ├── stock/4.0.7577.4531/                 # Unpatched Microsoft Lync Phone Edition
    │   ├── ucupdates.exe
    │   ├── extracted/
    │   └── cab/                             # CPE/cpe.nbt, cpe.cat, cpe_desc.xml
    └── patched/usb-always-on-4.0.7577.4531/ # Patched USB-always-on outputs
        ├── cpe_usb_always_on.nbt
        ├── nk_usb_always_on.bin
        ├── patch_report.txt
        └── SHA256SUMS.txt
```

---

## 1. Download & Verify the Patched Firmware

Pick your device folder (`polycom-cx3000` or `hp-4120`) under `firmware/<device>/patched/usb-always-on-4.0.7577.4531/` or download from [GitHub Releases](https://github.com/chatelao/polycom-cx3000/releases):

- **`nk_usb_always_on.bin`** — Standalone patched Windows CE `NK.bin` (`B000FF` format) for **TFTP RAM booting** (`boot.bin`) or kernel flashing.
- **`cpe_usb_always_on.nbt`** — Full `EBOOT + NK.bin` image.
- **`SHA256SUMS.txt`** & **`patch_report.txt`** — Checksums and exact patched offsets.

Verify checksums before booting or flashing:

```bash
cd firmware/<device>/patched/usb-always-on-4.0.7577.4531
sha256sum -c SHA256SUMS.txt
```

---

## 2. How to Install & Test the Patch

> **Why not deploy via Lync / Skype for Business Server?**  
> `UCUpdates.cab` uses Microsoft Authenticode signatures (`cpe.cat` and `cpe_desc.xml`), so Lync Server's Device Update Service will reject a modified `cpe.nbt` inside a `.cab`. However, `EBOOT` **does not** enforce image signatures—it only validates the 32-bit additive checksum on each `B000FF` record—so you can boot or flash the patched image directly via `EBOOT`.

### Prerequisites
- **Serial Console:** A **3.3 V USB-to-TTL UART adapter** (TX, RX, GND) connected to the internal UART header on the PCB (`115200 8N1`, no flow control).
- **Power & Network:** IEEE 802.3af PoE switch/injector (or external DC adapter) + Ethernet connected to the same LAN as your computer.
- **TFTP Server:** Any TFTP server on your computer (`tftpd-hpa`, `Tftpd64`, etc.).
- **USB Cable:** USB Type-A to Type-B cable connected between the phone and your PC.

### Method A: Safe RAM-Only Test via `EBOOT` TFTP (Recommended First Step)
1. Copy `nk_usb_always_on.bin` for your device to your TFTP root directory as **`boot.bin`**.
2. Open the serial terminal at **`115200 8N1`**, power on the phone, and interrupt `EBOOT` to enter the **`Aries>`** prompt.
3. Run `DISPLAY` to back up your `ENVER1.16` environment variables (MACs, IP settings, `BOOT_MODE`, etc.).
4. Trigger a TFTP kernel download (`KERNEL` / `EbootSendBootmeAndWaitForTftp`) so `EBOOT` loads `boot.bin` into RAM and boots it.
5. Connect the USB Type-B cable to your PC—it should enumerate as **Microsoft Lync Microphone** / **Microsoft Lync Phone** (USB Audio + HID) without requiring any Lync sign-in. Select it in Microsoft Teams and test speaker/mic/echo cancellation.

### Method B: Permanent Flash to NAND (Only After Method A Succeeds)
1. Enter the **`Aries>`** prompt in `EBOOT` over UART (`115200 8N1`).
2. Serve `nk_usb_always_on.bin` (or `cpe_usb_always_on.nbt`, depending on your `EBOOT` flash command) over TFTP.
3. Use `EBOOT`'s `FLASHIMAGE` / `WRITE` command to write the patched image to NAND, then run `REBOOT`.
4. Keep the stock `cpe.nbt` from `firmware/<device>/stock/4.0.7577.4531/cab/CPE/cpe.nbt` so you can always restore factory firmware via `EBOOT`.

---

## 3. Building & Verifying Locally

```bash
# Patch both devices (or pass --device polycom-cx3000 / --device hp-4120)
python3 scripts/patch_usb_always_on.py --device all

# Verify B000FF checksums
python3 scripts/verify_b000ff.py firmware/polycom-cx3000/patched/usb-always-on-4.0.7577.4531/cpe_usb_always_on.nbt --mode nbt
python3 scripts/verify_b000ff.py firmware/polycom-cx3000/patched/usb-always-on-4.0.7577.4531/nk_usb_always_on.bin --mode nk
python3 scripts/verify_b000ff.py firmware/hp-4120/patched/usb-always-on-4.0.7577.4531/cpe_usb_always_on.nbt --mode nbt
python3 scripts/verify_b000ff.py firmware/hp-4120/patched/usb-always-on-4.0.7577.4531/nk_usb_always_on.bin --mode nk
```

---

## 4. Documentation & Technical Details

- [PLAN_USB_ALWAYS_ON.md](PLAN_USB_ALWAYS_ON.md) — Detailed patching and verification plan
- [docs/USB_AUDIO_RE_NOTES.md](docs/USB_AUDIO_RE_NOTES.md) — Disassembly notes and exact ARMv6 patch offsets for both devices
- [HARDWARE.md](HARDWARE.md) — Full hardware component list (TI TNETV107X, NAND, CPSW3G PHYs, LCD panels, DSP) and Linux/bare-metal porting notes
