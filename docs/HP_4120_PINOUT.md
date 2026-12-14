# HP 4120 / HP 4110 (TI TNETV107X) Hardware Pinout & Linux Porting Reference

This document records the hardware register map, pinmux configuration, GPIO assignments, keypad matrix, LED controller, and LCD controller details extracted via static analysis of the HP 4120 WinCE firmware (`firmware/hp-4120/stock/4.0.7577.4531/cab/CPE/cpe.nbt`: `nk.exe`, `tnetv107x_keypad_SNOM.dll`, `tnetv107x_led.dll`, and `DDI_TNETV107X_LIB_SNOM.dll`).

> **Note on verification:** All physical addresses, LPSC IDs, GPIO numbers, IRQ numbers, keypad scan codes, and `PINMUX0`–`PINMUX26` values below were directly observed in uncompressed WinCE code/data sections. Where a driver table resides in a `CECompress`-compressed `.data` section (`sec1`), that is explicitly noted.

---

## 1. SoC & Peripheral Register Map (TI TNETV107X)

| Peripheral | Physical Base | Size / Key Offsets | Driver / Notes |
| --- | --- | --- | --- |
| **System Control / Pinmux** | `0x08087000` | `KICK0R` = `+0x038`, `KICK1R` = `+0x03c`, `PINMUX0..26` = `+0x150..+0x1b8` | `nk.exe` (`0x8000cc18`) |
| **GPIO Controller** | `0x08088000` | `GPIO_IN[0..2]` = `+0x04..+0x0c`, `GPIO_OUT[0..2]` = `+0x10..+0x18`, `GPIO_DIR[0..2]` = `+0x1c..+0x24`, `GPIO_EN[0..2]` = `+0x28..+0x30` | 66 GPIOs (`0..65`), 3 banks (`0..31`, `32..63`, `64..65`); `GPIO_DIR` bit `1` = input, `0` = output |
| **Matrix Keypad Controller** | `0x08088a00` | Key state `[0..2]` = `+0x30, +0x34, +0x38` (96 bits), status/clear = `+0x2c` | LPSC **18** (`tnetv107x_keypad_SNOM.dll`) |
| **PSC (Power & Sleep)** | `0x0808b000` | `PTCMD` = `+0x120`, `PTSTAT` = `+0x128`, `MDSTAT(id)` = `+0x800 + 4*id`, `MDCTL(id)` = `+0xa00 + 4*id` | 44 LPSC modules (`0..43`), `nk.exe` (`0x800112c4`, `0x800113e0`) |
| **LCD Controller (LCDC)** | `0x08030000` | Mapped `0x54` bytes; LPSC **8**, **IRQ 36** (`0x24`) | `DDI_TNETV107X_LIB_SNOM.dll` (`0xc08a27e8`); WinCE FB PA `0x8dda8000` |

### PSC LPSC Module IDs Observed
- **LPSC 8**: LCD Controller (`DDI_TNETV107X_LIB_SNOM.dll` at `0xc08a2780..0xc08a279c`, enabled with state `3`).
- **LPSC 18**: Matrix Keypad Controller (`tnetv107x_keypad_SNOM.dll` at `0xc0921a50`, enabled with state `3`).

---

## 2. Board-Specific GPIOs & IRQs (`nk.exe` OAL Table)

The OAL GPIO query handler (`nk.exe` `0x8000d83c`, `subcmd = 5`) defines the board-specific GPIO lookup table for `id = 1..10`:

| OAL ID | GPIO(s) | Extra Data | Function / Consumer |
| --- | --- | --- | --- |
| `1` | **GPIO 12** | **IRQ 53** (`0x35`), param `5` | **Hook Switch** (`tnetv107x_keypad_SNOM.dll` at `0xc0921c20..0xc0921c94`: configured as GPIO input; IRQ 53 mapped via `IOCTL_HAL_REQUEST_SYSINTR`) |
| `2` | *(none)* | — | Returns `0` (unused) |
| `3` | **GPIO 23** | — | Board GPIO |
| `4` | **GPIO 29**, **GPIO 55** | — | Board GPIO pair |
| `5` | **GPIO 31**, **GPIO 3** | — | Board GPIO pair |
| `6` | **GPIO 42** | — | **LED Slot 7** (`tnetv107x_led.dll` `[r4, #88]`) |
| `7` | **GPIO 43** | — | **LED Slot 4** (`tnetv107x_led.dll` `[r4, #52]`) |
| `8` | **GPIO 46** | — | Board GPIO |
| `9` | **GPIO 51** | — | **LED Slot 3** (`tnetv107x_led.dll` `[r4, #40]`) |
| `10` | **GPIO 53** | — | Board GPIO |

---

## 3. Matrix Keypad & Hook Switch (`tnetv107x_keypad_SNOM.dll`)

- **Controller**: TI TNETV107X Keypad (`0x08088a00`), LPSC **18**.
- **Scan Geometry**: 3 × 32-bit state registers (`96` bits) scanned with **stride 9** (9 columns × 6 rows populated, max key index `0x51` = 81).
- **Keymap Table** (`0xc0921080` in `tnetv107x_keypad_SNOM.dll.sec0.bin`, WinCE `VK_*` codes):

| Row | Col 0 | Col 1 | Col 2 | Col 3 | Col 4 |
| --- | --- | --- | --- | --- | --- |
| **Row 0** (`0..4`) | `'1'` (`0x31`) | `'2'` (`0x32`) | `'3'` (`0x33`) | `VK_F5` (`0x74`) | `VK_F12` (`0x7b`) |
| **Row 1** (`9..13`) | `'4'` (`0x34`) | `'5'` (`0x35`) | `'6'` (`0x36`) | `VK_UP` (`0x26`) | `VK_F3` (`0x72`) |
| **Row 2** (`18..22`) | `'7'` (`0x37`) | `'8'` (`0x38`) | `'9'` (`0x39`) | `VK_LEFT` (`0x25`) | `VK_RETURN` / OK (`0x0d`) |
| **Row 3** (`27..31`) | `'*'` / `VK_MULTIPLY` (`0x6a`) | `'0'` (`0x30`) | `'#'` / `VK_F7` (`0x76`) | `VK_DOWN` (`0x28`) | `VK_RIGHT` (`0x27`) |
| **Row 4** (`36..40`) | `VK_F2` (`0x71`) | `VK_F1` (`0x70`) | `VK_VOLUME_MUTE` (`0xad`) | `VK_HOME` (`0x24`) | `VK_BACK` (`0x08`) |
| **Row 5** (`45..46`) | `VK_VOLUME_DOWN` (`0xae`) | `VK_VOLUME_UP` (`0xaf`) | — | — | — |

- **Hook Switch**: **GPIO 12** (input), **IRQ 53** (`tnetv107x_keypad_SNOM.dll` `0xc0921c20..0xc0921cc0`).
- **Linux Driver**: `drivers/input/keyboard/tnetv107x-keypad.c` (`ti,tnetv107x-keypad` / `tnetv107x_keypad_data`) + `gpio-keys` for GPIO 12 (`SW_HEADPHONE_INSERT` or `KEY_PHONE` / hook switch).

---

## 4. LEDs (`tnetv107x_led.dll`)

- **Structure**: `LED_Init` (`0xc08f1238`) initializes **17 LED slots** (`0..16`, 12 bytes/entry: `{type, gpio1, gpio2}` at `0xc08f2020`).
  - `type == 0`: unused
  - `type == 1`: single-GPIO LED (`gpio1`)
  - `type == 2`: dual-GPIO bi-color LED (`gpio1`, `gpio2`)
- **Active IOCTL Indices**: `LED_IOControl` (`0xc08f13f4`) accepts LED indices `3..16`, supporting on/off (`subcmd 1`), state query (`subcmd 2`), and blink timing (`subcmd 3`).
- **Dynamically Resolved GPIOs**: At `LED_Init`, slots **3, 4, and 7** are populated from the OAL table:
  - Slot `3` → **GPIO 51** (OAL `id=9`)
  - Slot `4` → **GPIO 43** (OAL `id=7`)
  - Slot `7` → **GPIO 42** (OAL `id=6`)
- **Static LED Table (`0xc08f2020`)**: Stored in `tnetv107x_led.dll` section 1 (`150` bytes, `CECompress`-compressed in `cpe.nbt` at `0x80477f50`). The remaining OAL GPIOs (`23, 29, 55, 31, 3, 46, 53`) and any static LED GPIOs can be mapped on Linux via `leds-gpio` once probed or decompressed.

---

## 5. Display & Backlight (`DDI_TNETV107X_LIB_SNOM.dll`)

- **LCDC**: `0x08030000`, LPSC **8**, **IRQ 36** (`0x24`), DMA/EDMA via `edma_tnetv107x.dll`.
- **Linux Driver**: `drivers/video/fbdev/da8xx-fb.c` (or `tilcdc` / DaVinci LCDC).
- **Pin/Panel Descriptor**: The driver calls `0x00222014` with `(14, 108)` and `(15, 36)` during init (`0xc08a27f4..0xc08a2820`), and reads panel/backlight parameters from `0xc08afd40` / `0xc08afd90` (stored in `CECompress`-compressed `sec1` of `DDI_TNETV107X_LIB_SNOM.dll`).

---

## 6. Master Pinmux Configuration (`PINMUX0`–`PINMUX26`)

`nk.exe` (`0x8000cc9c`) unlocks `0x08087038`/`0x0808703c` (`KICK0R`/`KICK1R`) and programs **141 pins** (`pin_id` `0..140`) from the table at `0x839c6700` (`nk.exe.sec2.bin` offset `0x700`) into `PINMUX0..PINMUX26` (`0x08087150 + 4*reg`, 5-bit fields at `shift = 0, 5, 10, 15, 20, 25`, 3-bit mode value written at `shift + 2`).

### Non-Zero Mux Modes (Active Alternate Functions)

| `pin_id` Range | `PINMUX` Register(s) | Bit Shift(s) | Mux Mode |
| --- | --- | --- | --- |
| `4..5` | `PINMUX0` | `20, 25` | `1` |
| `6..10` | `PINMUX1` | `0, 5, 10, 15, 20` | `1` |
| `13..17` | `PINMUX2` | `5, 10, 15, 20, 25` | `1` |
| `18..23` | `PINMUX3` | `0, 5, 10, 15, 20, 25` | `1` |
| `46` | `PINMUX7` | `20` | `1` |
| `49..50` | `PINMUX8` | `5, 10` | `1` |
| `56..61` | `PINMUX10` | `0, 5, 10, 15, 20, 25` | `1` |
| `80..81` | `PINMUX15` | `0, 5` | `1` |
| `87` | `PINMUX16` | `5` | `1` |
| `88` | `PINMUX16` | `10` | `3` |
| `89` | `PINMUX16` | `15` | `1` |
| `127..130` | `PINMUX24` | `10, 15, 20, 25` | `1` |
| `131..134` | `PINMUX25` | `0, 5, 10, 15` | `1` |

All other `pin_id` entries (`0..3, 11..12, 24..45, 47..48, 51..55, 62..79, 82..86, 90..126, 135..140`) are initialized to **mode `0`**.

---

## 7. Embedded Linux Integration Summary

1. **Pinmux & Clocks (PSC)**: Either preserve the bootloader (`U-Boot` / WinCE) `PINMUX0..26` state at `0x08087150` or program the table above after writing the `KICK0R`/`KICK1R` unlock sequence (`0x08087038`). Enable **LPSC 8** (LCDC) and **LPSC 18** (Keypad) via `0x0808b000`.
2. **GPIO & Hook Switch**: Bind `gpio-tnetv107x` to `0x08088000` (66 GPIOs, 3 banks). Register **GPIO 12** (`IRQ 53`) as a `gpio-keys` input for hook-switch detection.
3. **Keypad**: Bind `tnetv107x-keypad` (`0x08088a00`, LPSC 18) with the 9-column × 6-row keymap in Section 3.
4. **LEDs**: Bind `leds-gpio` to **GPIOs 42, 43, 51** (and remaining board GPIOs `3, 23, 29, 31, 46, 53, 55` after probing/decoding `tnetv107x_led.dll` `sec1`).
5. **Display**: Bind `da8xx-fb` to `0x08030000` (LPSC 8, IRQ 36).
