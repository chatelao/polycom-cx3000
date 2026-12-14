# Polycom CX3000 — USB-Always-On Firmware Patch

Repurpose the end-of-life **Polycom CX3000** (Microsoft Lync Phone Edition `4.0.7577.4531`) into a plug-and-play **USB speakerphone + 3-microphone array** with on-device **TI C64x+ DSP Acoustic Echo Cancellation (`ti.mas.aer`)** for **Microsoft Teams**, Zoom, or any OS audio application—**without** requiring a Lync or Skype for Business server sign-in.

> **Disclaimer:** Flashing modified firmware carries a risk of bricking your device. Always test in RAM first using `EBOOT` TFTP boot (Method A) before writing to NAND flash (Method B).

---

## Repository Structure

```text
firmware/
├── stock/
│   └── 4.0.7577.4531/                 # Unpatched Microsoft Lync Phone Edition 4.0.7577.4531
│       ├── ucupdates.exe              # Original Microsoft self-extracting package
│       ├── extracted/                 # Extracted installer + UCUpdates.cab
│       ├── cab/                       # Unpacked CAB (CPE/cpe.nbt, cpe.cat, cpe_desc.xml)
│       └── ti_mcu/devnodeServer.x64P  # Extracted TI TNETV107X C64x+ DSP firmware
└── patched/
    └── usb-always-on-4.0.7577.4531/   # Patched USB-always-on firmware
        ├── cpe_usb_always_on.nbt      # Full EBOOT + patched NK.bin image
        ├── nk_usb_always_on.bin       # Standalone patched NK.bin (TFTP boot.bin)
        ├── patch_report.txt           # Exact patched VAs, file offsets, and checksums
        └── SHA256SUMS.txt             # SHA-256 checksums for all patched outputs
```

---

## 1. Download the Patched Firmware

The patched binaries are available directly in [`firmware/patched/usb-always-on-4.0.7577.4531/`](firmware/patched/usb-always-on-4.0.7577.4531/) and on the [GitHub Releases](https://github.com/chatelao/polycom-cx3000/releases) page:

- **`nk_usb_always_on.bin`** — Standalone patched Windows CE `NK.bin` (`B000FF` format) for **TFTP RAM booting** (`boot.bin`) or kernel flashing.
- **`cpe_usb_always_on.nbt`** — Full `EBOOT + NK.bin` image.
- **`SHA256SUMS.txt`** — Checksums to verify your download before booting/flashing.
- **`patch_report.txt`** — Exact patched virtual addresses, file offsets, and checksums.

Verify checksums locally before proceeding:

```bash
cd firmware/patched/usb-always-on-4.0.7577.4531
sha256sum -c SHA256SUMS.txt
```

---

## 2. How to Install & Test the Patch

> **Why not deploy via Lync / Skype for Business Server?**  
> `UCUpdates.cab` uses Microsoft Authenticode signatures (`cpe.cat` and `cpe_desc.xml`), so Lync Server's Device Update Service will reject a modified `cpe.nbt` inside a `.cab`. However, the phone's `EBOOT` bootloader **does not** enforce image signatures—it only validates the 32-bit additive checksum on each `B000FF` record—so you can boot or flash the patched image directly via `EBOOT`.

### Prerequisites
- **Serial Console:** A **3.3 V USB-to-TTL UART adapter** (TX, RX, GND) connected to the internal UART header on the CX3000 PCB (`115200 8N1`, no flow control).
- **Power & Network:** IEEE 802.3af PoE switch/injector (or 48 V DC adapter) + Ethernet connected to the same LAN as your computer.
- **TFTP Server:** Any TFTP server on your computer (e.g., `tftpd-hpa` on Linux, `Tftpd64` on Windows, or `tftp-server` on macOS).
- **USB Cable:** USB Type-A to Type-B cable connected between the CX3000 and your PC.

---

### Method A: Safe RAM-Only Test via `EBOOT` TFTP (Recommended First Step)

This boots the patched firmware **into RAM only** without modifying NAND flash. If anything goes wrong, simply power-cycle the phone to return to stock firmware.

1. **Prepare the TFTP server:**
   - Copy `nk_usb_always_on.bin` to your TFTP root directory and rename (or symlink) it to **`boot.bin`**.
   - Ensure your firewall allows UDP port `69` (TFTP) and `BOOTME` broadcasts on the LAN.
2. **Open the `EBOOT` serial prompt:**
   - Connect your serial terminal at **`115200 8N1`**.
   - Power on the CX3000 and press Enter/Space as prompted during `EBOOT` initialization to enter the **`Aries>`** prompt.
3. **Back up your environment variables:**
   - Run `DISPLAY` at the `Aries>` prompt and save the output (MAC addresses, IP settings, `BOOT_MODE`, etc.).
4. **TFTP-boot `nk_usb_always_on.bin` into RAM:**
   - Configure TFTP server IP / DHCP if needed (using `MODIFY` at `Aries>`), then trigger a network kernel download (`KERNEL` / `EbootSendBootmeAndWaitForTftp`).
   - `EBOOT` will fetch `boot.bin` (`nk_usb_always_on.bin`), verify every `B000FF` record checksum, and jump to `0x8000a290`.
5. **Test in Microsoft Teams:**
   - Once Windows CE finishes booting, connect the USB Type-B cable to your PC.
   - Windows/macOS/Linux should enumerate the CX3000 as **Microsoft Lync Microphone** / **Microsoft Lync Phone** (USB Audio + HID) without requiring any Lync sign-in.
   - Select it as both **Speaker** and **Microphone** in Microsoft Teams and run a test call to verify speaker output, 3-mic pickup, and hardware DSP echo cancellation.

---

### Method B: Permanent Flash to NAND (Only After Method A Succeeds)

Once you have verified that RAM boot works on your unit:

1. Enter the **`Aries>`** prompt in `EBOOT` over UART (`115200 8N1`).
2. Ensure `nk_usb_always_on.bin` (or `cpe_usb_always_on.nbt`, depending on your `EBOOT` flash command) is served on your TFTP server.
3. Use `EBOOT`'s `FLASHIMAGE` / `WRITE` command to download and write the patched image to NAND flash, then run `REBOOT`.
4. **Recovery:** Keep a copy of the stock [cpe.nbt](firmware/stock/4.0.7577.4531/cab/CPE/cpe.nbt) so you can always re-flash the factory firmware via `EBOOT`.

---

## 3. Building & Verifying Locally

To regenerate and verify the patched binaries from the stock firmware:

```bash
python3 scripts/patch_usb_always_on.py
python3 scripts/verify_b000ff.py firmware/patched/usb-always-on-4.0.7577.4531/cpe_usb_always_on.nbt --mode nbt
python3 scripts/verify_b000ff.py firmware/patched/usb-always-on-4.0.7577.4531/nk_usb_always_on.bin --mode nk
```

---

## 4. Documentation & Technical Details

- [PLAN_USB_ALWAYS_ON.md](PLAN_USB_ALWAYS_ON.md) — Detailed patching and verification plan
- [docs/USB_AUDIO_RE_NOTES.md](docs/USB_AUDIO_RE_NOTES.md) — Disassembly notes and exact ARMv6 patch offsets in `usbAudiofndrv.dll`
- [HARDWARE.md](HARDWARE.md) — Full hardware component list (TI TNETV107X, NAND, CPSW3G PHYs, LCD panels, DSP) and Linux/bare-metal porting notes
