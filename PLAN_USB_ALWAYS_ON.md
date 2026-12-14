# Detailed Execution Plan: Polycom CX3000 "USB Always-On" Firmware Patch

**Target Model:** Polycom CX3000 (Platform `Aries`, TI TNETV107X BSP `LEO`)  
**Base Firmware:** Microsoft Lync Phone Edition `4.0.7577.4531` ([cpe.nbt](firmware/polycom-cx3000/stock/4.0.7577.4531/cab/CPE/cpe.nbt))  
**Goal:** Patch the stock Windows Embedded CE 6.0 firmware so the CX3000 operates immediately as a plug-and-play **USB Audio Class (speaker + 3-mic array) + HID (mute/volume)** speakerphone for **Microsoft Teams** (and any OS audio app) over USB—**without** requiring a Lync/Skype for Business server sign-in, while preserving the proprietary TI C64x+ DSP Acoustic Echo Cancellation (`devnodeServer.x64P` / `ti.mas.aer`).

---

## 1. Confirmed Firmware Structure & Key Facts

Static analysis of [cpe.nbt](firmware/polycom-cx3000/stock/4.0.7577.4531/cab/CPE/cpe.nbt) (`60,565,206` bytes = `0x39c26d6`) established the following:

1. **No Signature Enforcement in `EBOOT`:**
   - `cpe.nbt` consists of **two concatenated unsigned `B000FF` images** with **zero trailing signature**:
     - `0x00000000` – `0x0002b5f3`: `EBOOT` (`img_start=0x8ffc0000`, `img_len=0x0002cc74`)
     - `0x0002b5f3` – `0x039c26d6`: `NK.bin` (`img_start=0x80007000`, `img_len=0x039eadf0`, `entry=0x8000a290`)
   - `EBOOT` explicitly prints:
     - `** ERROR: This boot loader does not support signed .bin images.`
     - `** ERROR: This boot loader does not support signed .nb0 images.`
   - `EBOOT` validates only the **32-bit additive checksum** of each `B000FF` record (`sum(record_bytes) & 0xFFFFFFFF`).
   - `EBOOT` provides an interactive serial console (`Aries>`) with `TFTP`/`DHCP` boot (`boot.bin`, `KERNEL`, `FLASHIMAGE`, `WRITE`, `DISPLAY`, `MODIFY`, `REBOOT`). This enables **risk-free RAM testing over TFTP** before ever writing to NAND.

2. **Target Driver (`usbAudiofndrv.dll`) Is Uncompressed (`RAW`) in `cpe.nbt`:**
   - Module metadata (`ROMHDR` at `0x839efa20`):
     - `e32_va=0x824f45d8`, `o32_va=0x824f4648`, `load_va=0x82a1c000`, `fsize=45056`
   - **`sec[0]` (`.text` + `.rdata`, flags `0x60000020`, `RAW` / uncompressed):**
     - `vsize=0x94f9`, `rva=0x1000`, `psize=0x9600`
     - `dataptr=0x824bf000`, `realaddr=0xc0871000`
     - Contained in `B000FF` **record 133** (`rec_file_off=0x2495f7e`, `rec_addr=0x824bf000`, `rec_len=0x34078`, original checksum `0x015b1d51`)
     - **Exact file offset of `sec[0]` in `cpe.nbt`:** `0x2495f8a`
   - Because `sec[0]` is uncompressed, in-place ARM instruction patches require **no recompression, no section resizing, and no `ROMHDR`/`TOC` modifications**—only updating the 4-byte checksum at `rec_file_off + 8` (`0x2495f86`).

3. **Companion USB Function Driver (`usbfn_tnetv107x.dll`) Is Also Uncompressed (`RAW`):**
   - **`sec[0]` (`.text` + `.rdata`, flags `0x60000020`, `RAW`):**
     - `vsize=0xfe2b`, `rva=0x1000`, `psize=0x10000`, `dataptr=0x8250c000`, `realaddr=0xc0971000`
     - Contained in `B000FF` **record 139** (`rec_file_off=0x24de54e`, `rec_addr=0x8250c000`, `rec_len=0x290d8`)
     - **Exact file offset of `sec[0]` in `cpe.nbt`:** `0x24de55a`

4. **Confirmed Anchor Strings in `usbAudiofndrv.dll` (`sec[0]` base VA `0xc0871000`):**

| Offset in `sec[0]` | File Offset in `cpe.nbt` | Virtual Address | String (UTF-16LE) |
| :--- | :--- | :--- | :--- |
| `0x024c` | `0x24961d6` | `0xc087124c` | `TanjayUACMQ` |
| `0x055a` | `0x24964e4` | `0xc087155a` | `Audio_Class` |
| `0x0b90` | `0x2496b1a` | `0xc0871b90` | `AllowAudioAccess: Closing Audio, dir=%x .\r\n` |
| `0x0c28` | `0x2496bb2` | `0xc0871c28` | `AllowAudioAccess: Opening audio because USB is ON dir=%x .\r\n` |
| `0x0e20` | `0x2496daa` | `0xc0871e20` | `UFN_MSG_CONFIGURED,param=%d,ATTACH\r\n` |
| `0x0e88` | `0x2496e12` | `0xc0871e88` | `UFN_MSG_CONFIGURED, param=0, DETACH\r\n` |
| `0x10d0` | `0x249705a` | `0xc08720d0` | `AllowAudioAccess(%d)\r\n` |
| `0x1100` | `0x249708a` | `0xc0872100` | `UAC_IOControl: ERROR_NOT_READY: Attempt to fire HID IOCTLs when USB isn't attached \r\n` |
| `0x123c` | `0x24971c6` | `0xc087223c` | `WAV1:` |
| `0x1416` | `0x24973a0` | `0xc0872416` | `SetState: Opening audio engine, direction=%x .\r\n` |

---

## 2. Execution Phases (For Hydrogen)

### Phase 1: Set Up Disassembly & Inspection Tooling
1. Install ARM disassembly tools in the VM:
   ```bash
   sudo apt-get update && sudo apt-get install -y binutils-arm-none-eabi python3-capstone
   ```
   *(Optional: `radare2` or `ghidra` headless if deeper CFG analysis is needed.)*
2. Write a small helper script `scripts/extract_wince_modules.py` to:
   - Parse `NK.bin` (`0x2b5f3` in `cpe.nbt`), locate `ROMHDR`, and dump uncompressed `sec[0]` binaries (with their exact `realaddr` base VA) for:
     - `usbAudiofndrv.dll` (`base=0xc0871000`, `size=0x9600`)
     - `usbfn_tnetv107x.dll` (`base=0xc0971000`, `size=0x10000`)
     - `TNETV107xWaveDev_PLCM.dll` (`base=realaddr` from `o32_rom`, `RAW` at `0x8249c000`)
     - `Aries.exe` (only if needed to inspect callers of `UAC_IOControl` / USB mode switching)
   - Dump the PE export table (`UAC_Init`, `UAC_IOControl`, `UAC_Open`, etc.) from `e32_rom` so every exported entry point has an exact VA.
   - Extract and inspect WinCE registry hives (`boot.hv`, `default.hv`)—specifically `\Drivers\USB\FunctionDrivers` and `DefaultClientDriver`—using a WinCE `CECOMPRESS` decompressor (or Python LZ77/XPRESS decoder) to confirm what USB client driver is active at boot.

---

### Phase 2: Reverse Engineer the USB Audio Gate & Boot Flow

Using `arm-none-eabi-objdump -D -b binary -m armv6 --adjust-vma=0xc0871000` (and Capstone scripts for xref lookup):

1. **Locate and analyze `USBAudioFn::AllowAudioAccess` and `CUACAudioStreamEngine::AllowAudioAccess`:**
   - Find all literal-pool / PC-relative xrefs to `0xc08720d0` (`AllowAudioAccess(%d)`), `0xc0871b90` (`Closing Audio`), and `0xc0871c28` (`Opening audio because USB is ON`).
   - Identify the member field offset(s) (e.g., `m_bAllowAudioAccess`) in both `USBAudioFn` and `CUACAudioStreamEngine`.
   - Trace the constructors (`USBAudioFn::USBAudioFn`, `CUACAudioStreamEngine::CUACAudioStreamEngine`) and `UAC_Init` to confirm their initial value (expected: `0` / `FALSE`).
   - Trace `UAC_IOControl` to identify the exact IOCTL code that `Aries.exe` uses to toggle `AllowAudioAccess(TRUE/FALSE)`.

2. **Verify USB Function Driver Enumeration (`DefaultClientDriver`):**
   - Check `default.hv` / `usbfn_tnetv107x.dll` to determine whether `usbAudiofndrv.dll` (`Audio_Class`) is loaded automatically at boot (e.g., as part of a Composite USB device alongside RNDIS, or as `DefaultClientDriver`), OR if `Aries.exe` switches the USB function driver via `IOCTL_UFN_CHANGE_CURRENT_CLIENT` only after sign-in.
   - If `DefaultClientDriver` is RNDIS-only and `Audio_Class` is switched dynamically, document the exact registry key or `usbfn_tnetv107x.dll` / `Aries.exe` branch that controls it.

3. **Verify Audio Engine & DSP Startup (`WAV1:` + `devnodeServer.x64P`):**
   - Inspect `CUACAudioStreamEngine::SetState` (xref `0xc0872416` and `0xc087223c` `WAV1:`) to see how `usbAudiofndrv.dll` opens `WAV1:` (`waveInOpen` / `waveOutOpen` or `CreateFile(L"WAV1:")` + `DeviceIoControl`).
   - Inspect `TNETV107xWaveDev_PLCM.dll` (`WAV_Init` / `WAV_Open` / `WAV_IOControl`) to confirm:
     - Does `TNETV107xWaveDev_PLCM.dll` load `devnodeServer.x64P` automatically during `WAV_Init` at boot, or does it wait for an IOCTL from `Aries.exe`?
     - What is the default audio path / gain / mute state when `WAV1:` is opened (speakerphone + 3 internal mics vs. handset/headset)?
     - Does `Aries.exe` ever force-mute or override `WAV1:` routing when unsigned-in?

4. **Check Physical Mute & Volume Button Integration:**
   - Trace `USBAudioFn::SendHIDReport` and `CHIDFunction::SendUCQString` in `usbAudiofndrv.dll`, and see how `Aries.exe` / `TanjayUACMQ` message queue forwards physical keypad (`tnetv107x_keypad_PLCM.dll`) Mute / Vol+ / Vol- events into USB HID reports.
   - Determine whether Mute/Volume HID works without sign-in or requires a small additional patch in `Aries.exe` (or if basic USB audio works first and HID sync is a Phase 2b enhancement).

---

### Phase 3: Design Minimal, Surgical In-Place ARM Patches

Keep all patches **in-place** inside uncompressed `RAW` sections so `ROMHDR`, `TOC`, and section sizes never change:

1. **Core Patch (`usbAudiofndrv.dll`, `sec[0]` at `0x2495f8a`):**
   - **Patch A (Default Allow = TRUE):** In `USBAudioFn` / `CUACAudioStreamEngine` initialization, initialize the `AllowAudioAccess` boolean member to `1` (`MOV rX, #1`) instead of `0`.
   - **Patch B (Ignore Disallow Calls):** In `USBAudioFn::AllowAudioAccess(BOOL bAllow)`, force the argument `bAllow` to `1` (e.g., `MOV r1, #1` at function prologue) OR turn `AllowAudioAccess(0)` into an early return so `Aries.exe` cannot disable USB audio when not signed into Lync.
   - **Patch C (Audio Stream Open on USB Configure):** Verify that when the PC enumerates the device (`UFN_MSG_CONFIGURED`, `param != 0`) and selects the UAC alternate interface (`SET_INTERFACE`), `CUACAudioStreamEngine::SetState` opens `WAV1:` cleanly without blocking on `TanjayUACMQ` or `Aries.exe`.

2. **Conditional Patches (Only If Phase 2 Reveals Them Necessary):**
   - **USB Client Selection:** If `Audio_Class` is not active by default, patch `usbfn_tnetv107x.dll` (or `default.hv`) so `Audio_Class` (or composite RNDIS+UAC+HID) is selected on boot.
   - **Audio Routing / DSP Init:** If `TNETV107xWaveDev_PLCM.dll` leaves the speakerphone muted or unrouted until `Aries.exe` sends an IOCTL, patch `WAV_Init` / `WAV_Open` to default to the CX3000 speakerphone + 3-mic array profile.
   - **Suppress `Aries.exe` Interference (if needed):** If `Aries.exe` actively tears down `WAV1:` or resets USB when sign-in fails, patch the specific teardown call in `Aries.exe` (note: keep `Aries.exe` running if it drives the LCD/backlight/keypad, or verify what happens if only its USB-disable call is NOP'd).

---

### Phase 4: Build an Automated, Idempotent Patcher Script

Create `scripts/patch_usb_always_on.py` with the following guarantees:

1. **Inputs:**
   - Reads `firmware/polycom-cx3000/stock/4.0.7577.4531/cab/CPE/cpe.nbt` (never mutates the original file).
2. **Fail-Closed Verification:**
   - Before applying each patch, asserts the exact expected original bytes at each file offset.
   - Logs each patch's module name, VA, file offset, original ARM instruction(s), and patched ARM instruction(s).
3. **`B000FF` Checksum Recalculation:**
   - Parses the `NK.bin` `B000FF` stream starting at `0x2b5f3`.
   - Recomputes the 32-bit additive checksum (`sum(rec_data) & 0xFFFFFFFF`) for every modified record (e.g., `rec[133]` for `usbAudiofndrv.dll`) and writes it back to `rec_file_off + 8`.
   - Verifies **all 170 records** in `NK.bin` pass checksum validation after patching.
4. **Outputs (written to `build/`, gitignored or committed as needed):**
   - `build/nk_usb_always_on.bin` — Standalone `NK.bin` (`0x2b5f3`..`0x39c26d6`) ready to serve as `boot.bin` over TFTP to `EBOOT` for **RAM-only testing**.
   - `build/cpe_usb_always_on.nbt` — Full `EBOOT + NK` image for permanent flashing once verified.
   - `build/patch_report.txt` — Exact SHA-256 hashes, patched offsets, and before/after disassembly diff.

---

### Phase 5: Verification & Hardware Testing Procedure

#### A. Automated Pre-Hardware Verification (Run in VM)
1. Run `python3 scripts/patch_usb_always_on.py`.
2. Re-parse `build/nk_usb_always_on.bin` and `build/cpe_usb_always_on.nbt` with an independent `B000FF` validator:
   - Confirm `B000FF\n` magic, `img_start=0x80007000`, `img_len=0x039eadf0`, `entry=0x8000a290`.
   - Confirm 100% of `B000FF` records pass `sum(bytes) & 0xFFFFFFFF == stored_checksum`.
   - Confirm `ROMHDR` (`0x839efa20`) and all 213 modules / 81 files remain intact.
3. Disassemble the patched regions of `usbAudiofndrv.dll` with `arm-none-eabi-objdump` and visually confirm valid ARMv6 instructions, balanced stack/registers, and clean branch targets.

#### B. Safe Hardware Bring-Up (TFTP RAM Boot — No NAND Write)
1. Connect a 3.3 V USB-to-TTL UART adapter to the CX3000 internal UART header (`115200 8N1`).
2. Power on via PoE (or 48 V adapter) and interrupt `EBOOT` to reach the `Aries>` prompt.
3. Run `DISPLAY` to record the stock `ENVER1.16` environment variables (MACs, IP, `BOOT_MODE`, etc.) as a backup.
4. Host `build/nk_usb_always_on.bin` as `boot.bin` on a local TFTP server on the same LAN.
5. Boot into RAM via `EBOOT` (`KERNEL` / TFTP download) and watch serial logs for:
   - `TNETV107xWaveDev_PLCM.dll` loading `devnodeServer.x64P` cleanly.
   - `usbAudiofndrv.dll` initializing with `AllowAudioAccess(1)`.
6. Plug the CX3000 USB Type-B cable into a Windows/Linux/macOS PC and verify:
   - Device enumerates as **Microsoft Lync Microphone** / **Microsoft Lync Phone** (UAC + HID) with **no Lync sign-in**.
   - Audio playback through the CX3000 speaker works.
   - Audio capture from the 3-mic array works (and verify hardware echo cancellation during a Microsoft Teams test call).
   - Physical Mute / Volume +/- buttons work (or note any follow-up HID patch needed).

#### C. Permanent Flash (Only After RAM Boot Is Verified)
- Once RAM boot passes all Teams audio tests, flash `build/nk_usb_always_on.bin` to NAND via `EBOOT` (`FLASHIMAGE` / `WRITE`), or keep `EBOOT` intact so NAND can always be restored to stock [cpe.nbt](firmware/polycom-cx3000/stock/4.0.7577.4531/cab/CPE/cpe.nbt).

---

## 3. Known Risks & Contingencies

| Risk | Mitigation |
| :--- | :--- |
| **`Audio_Class` not enumerated until `Aries.exe` switches USB mode** | Inspect `default.hv` and `usbfn_tnetv107x.dll` in Phase 2; patch `DefaultClientDriver` or the mode-switch trigger so `Audio_Class` is active at boot. |
| **DSP (`devnodeServer.x64P`) or `WAV1:` stays muted/idle without Lync call state** | Trace `TNETV107xWaveDev_PLCM.dll` in Phase 2 to confirm whether `WAV1:` activates DSP AEC purely on `waveInOpen`/`waveOutOpen` or requires a specific `WAV_IOControl` routing call from `Aries.exe`. |
| **Hardware `EBOOT` has a custom key/password or disabled serial prompt** | Note string `Leo_Shrub3322` in `EBOOT`—check in Phase 2 whether it is a console unlock password or magic string in `EBOOT` before hardware testing! |
| **Teams desktop client quirk with Lync UAC/HID descriptors** | Verify standard UAC1/UAC2 playback & recording first; HID Telephony sync can be refined iteratively via `usbAudiofndrv.dll`. |

---

## 4. Deliverables Expected From Hydrogen
1. `scripts/extract_wince_modules.py` — Extracts `RAW` modules and exports from `cpe.nbt`.
2. `docs/USB_AUDIO_RE_NOTES.md` — Disassembly findings (exact VAs, struct offsets, IOCTL codes, and `EBOOT` `Leo_Shrub3322` check).
3. `scripts/patch_usb_always_on.py` — Deterministic, fail-closed patcher + `B000FF` checksum repacker.
4. `scripts/verify_b000ff.py` — Standalone validator for patched `NK.bin` / `cpe.nbt` images.
