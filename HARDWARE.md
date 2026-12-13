# Polycom CX3000 Hardware & Component Analysis

This document summarizes the hardware components, firmware architecture, and alternative OS porting options for the **Polycom CX3000** (platform codename **Aries**, TI BSP codename **LEO**), derived from static analysis of the Windows Embedded CE 6.0 firmware image ([cpe.nbt](file:///home/antigravity/chatelao/polycom-cx3000/firmware/4.0.7577.4531/cab/CPE/cpe.nbt), version `4.0.7577.4531`) and cross-referenced with upstream Linux/U-Boot `tnetv107x` support.

---

## 1. Core SoC & Processing

| Component | Details | Evidence in Firmware |
| :--- | :--- | :--- |
| **SoC** | **Texas Instruments TNETV107X** (DaVinci VoIP family, BSP `LEO`) | `nk.exe` (`TNETV107x`), `DspInterfaceMonitor.exe` (`evmTNETV107X`) |
| **Application CPU** | **ARM1176JZF-S** (ARMv6, little-endian) | `nk.exe` (`ARM1176`, ICache/DCache) |
| **DSP Core** | **TI TMS320C64x+** (`ti.catalog.c6000`) | [devnodeServer.x64P](file:///home/antigravity/chatelao/polycom-cx3000/firmware/4.0.7577.4531/ti_mcu/devnodeServer.x64P) |
| **DMA Controller** | TI **EDMA3** | `edma_tnetv107x.dll` (`PAL_sysEdma3*`) |
| **Watchdog** | TI TNETV107X DSP Watchdog | `dspwdt_tnetv107x.dll` |
| **Operating System (Stock)** | Windows Embedded CE 6.0 (`WINCE600`), shared image for CX500 / CX600 / CX3000 | `updateInfo.xml`, `tnetv107x_keypad_PLCM.dll` (`C:\WINCE600\PLATFORM\LEO\...`) |

---

## 2. Memory & Storage

| Component | Details | Evidence in Firmware |
| :--- | :--- | :--- |
| **RAM** | **DDR2** SDRAM (`DDR2`, `DDRALGHEAP`, `DSPLINKMEM`) | `TNETV107xWaveDev_PLCM.dll`, `nk.exe` (NK image mapped at `0x80007000`, bootloader at `0x8ffc0000`) |
| **NAND Flash** | **Samsung `K9F1G08U0A`** (128 MB, 8-bit SLC) or **`K9F2G08U0A`** (256 MB, 8-bit SLC) | `nk.exe`, `LeoNand_PLCM.dll` (`MSFLSH50`, `K9F2G08U0A`, `K9F1G08U0A`) |
| **EEPROM** | Serial/I2C EEPROM accessed via TI SSP controller (stores MAC, board rev, USB VID/PID) | `nk.exe` (`KERNELSSP_eeprom_read`, `KERNELSSP_eeprom_write`), `usbAudiofndrv.dll` (`GetVIDFromFlash`, `GetPIDFromFlash`) |

---

## 3. Networking & Power

| Component | Details | Evidence in Firmware |
| :--- | :--- | :--- |
| **Ethernet Switch / MAC** | **TI CPSW3G** 3-port Gigabit Ethernet Switch (Host + LAN port + PC pass-through port, VLAN-aware) | `Cpsw3gMiniport_PLCM.dll` (`TI-CPSW3G ADAPTER`, `LAN port speed %dM PC port speed %dM`) |
| **Ethernet PHYs** | Supported in driver: **Agere GEP1168**, **Marvell 88EC048**, **Marvell 88EC046** | `Cpsw3gMiniport_PLCM.dll` |
| **Power Supply** | IEEE 802.3af **PoE Class 3** (48 V DC, 0.375 A) or optional external AC adapter | `adapter_plugin_det_PLCM.dll` (`TNETV107X_ADAPTER_PLUGIN_EVENT`), CX3000 datasheet |

---

## 4. Display & UI Peripherals

| Component | Details | Evidence in Firmware |
| :--- | :--- | :--- |
| **Display Controller** | TI **L137 / DA830 / TNETV107X Raster LCDC** (`l137_lcdc`) | `DDI_TNETV107X_LIB_PLCM.dll` (`l137_lcdc_init`, `PLLC_LCD_CLOCK`) |
| **Supported LCD Panels** | Auto-detected 3.5" QVGA (320×240) 24-bit TFT:<br>• **Tianma `TM035KDH03-36`**<br>• **Tianma `TM035KDH03-39`**<br>• **DataImage `FX03056NDSSWBG01`**<br>• **Samsung LCD** (model unspecified) | `DDI_TNETV107X_LIB_PLCM.dll` |
| **Backlight** | Controlled via display driver (`BacklightLevelOn`, `BacklightLevelIdle`, `BacklightLevelOff`, `BacklightFadeTime`) | `DDI_TNETV107X_LIB_PLCM.dll`, `Aries.exe` |
| **Keypad** | TNETV107X Matrix Keypad Controller + GPIO hook/button interrupts | `tnetv107x_keypad_PLCM.dll` (`TNETV107X_KPAD_REGS_PA`) |
| **LEDs** | GPIO-driven status/mute LEDs | `tnetv107x_led.dll` |
| **ADC** | Analog-to-digital converter driver (hardware revision / mic / button sensing) | `ADC.dll` |

---

## 5. Audio & DSP Subsystem

| Component | Details | Evidence in Firmware |
| :--- | :--- | :--- |
| **DSP Firmware** | `devnodeServer.x64P` (1,402,816 bytes; internally `devnodeServer_enc2.x64P`, encrypted/signed DSPLink image) | `cpe.nbt` (`FILES`), `TNETV107xWaveDev_PLCM.dll`, `dsplinkk_plcm_sec.dll` |
| **DSP Software Stack** | TI Codec Engine + DSPLink (`cmemk.dll`, `dsplinkk_plcm_sec.dll`) + TI IPPAFE (`ti.mas.afe`, `ti.mas.aer` echo canceller, `ti.mas.apu`, `ti.mas.aeu`) | `TNETV107xWaveDev_PLCM.dll`, `DspInterfaceMonitor.exe` |
| **DSP Audio Codecs** | `L16_PCM`, `G.711` (`g711enc`/`g711dec`), `MS RTAudio` (`msrtaenc`/`msrtadec`) | `TNETV107xWaveDev_PLCM.dll` |
| **Audio Hardware (CX3000)** | 3× integrated omnidirectional microphones, full-duplex speakerphone, 2× external extension mic ports | CX3000 datasheet |

---

## 6. USB, Serial & Buses

| Component | Details | Evidence in Firmware |
| :--- | :--- | :--- |
| **USB Device Port** | TI TNETV107X USB Function + CDMA (`usbfn_tnetv107x.dll`, `usbcdma_tnetv107x.dll`), Type-B port | `usbfn_tnetv107x.dll`, `usbAudiofndrv.dll` (RNDIS + USB Audio Class + HID) |
| **UART / Serial** | 16550-compatible DaVinci UART + DMA | `serial_leo.dll`, `serdma_leo.dll` |
| **SSP / I2C** | TI Synchronous Serial Port (SSP) + I2C controller | `nk.exe` (`OALIoctlSSPCommand`, `I2C addr write`) |

---

## 7. Alternative OS & Software Porting Options

### A. Linux Kernel (`mach-davinci` / `tnetv107x`)
Mainline Linux previously included upstream support for the **TI TNETV107X** SoC (introduced in Linux `2.6.36` and present through `3.x` / early `4.x` before `tnetv107x` board support was retired):
- **Board / SoC code:** `arch/arm/mach-davinci/tnetv107x.c`, `board-tnetv107x-evm.c`
- **GPIO:** `drivers/gpio/gpio-tnetv107x.c`
- **SSP / SPI / I2C:** `CONFIG_MFD_TI_SSP` (`ti-ssp`)
- **NAND Flash:** `davinci_nand` (1-bit HW ECC, `K9F1G08U0A` / `K9F2G08U0A`)
- **Ethernet:** `ti_cpsw` / `davinci_cpdma` (CPSW3G switch + Marvell/Agere PHY via `mdio`)
- **Display:** `da8xx-fb` (supports the same TI L137/DA830 Raster LCDC IP block)
- **Keypad:** `tnetv107x-keypad` / `matrix_keypad`
- **UART Console:** `8250_davinci` (`ttyS0`, `115200n8`)

> **Recommended Path:** Use an older LTS Linux kernel (e.g., Linux 3.10–4.4 where `tnetv107x` is still intact, or forward-port `tnetv107x.c` + `gpio-tnetv107x.c` to a modern kernel) with a minimal **Buildroot** or **OpenWrt** rootfs, running **BareSIP**, **PJSIP**, or **Asterisk** for open SIP VoIP.

### B. Bootloader (U-Boot & Existing WinCE EBOOT)
- **U-Boot:** U-Boot has `arch/arm/cpu/arm1176/tnetv107x` (`aemif.c`, `clock.c`, `init.c`, `mux.c`, `timer.c`) as a reference for low-level PLL, DDR2, and AEMIF/NAND initialization.
- **Chainloading via Stock Bootloader:** The stock Windows CE bootloader (`0x00000`–`0x2b5f3` in `cpe.nbt`) is Microsoft `EBOOT` with **DHCP + TFTP + BOOTME** support (`boot.bin` in `B000FF` format). If you locate the internal UART header on the PCB, you can likely interrupt `EBOOT` and TFTP-boot a `B000FF`-wrapped U-Boot or Linux `zImage` without immediately overwriting NAND.

### C. Key Porting Challenges
1. **Encrypted DSP Firmware (`devnodeServer_enc2.x64P`):** Because the stock C64x+ DSP image is encrypted/signed (`dsplinkk_plcm_sec.dll`) and built for TI's WinCE Codec Engine, you cannot directly reuse `devnodeServer.x64P` under Linux without porting/extracting keys. Instead, plan to drive the audio codec/McASP directly from the ARM1176 via ALSA SoC and handle codecs/AEC in user space (e.g., SpeexDSP/WebRTC AEC + PJSIP/BareSIP).
2. **Board-Specific Pinmux & GPIOs:** Exact GPIO numbers for the CX3000 LCD backlight, LEDs, hook/mute buttons, and external mic detection will need to be mapped either by tracing the PCB or disassembling `DDI_TNETV107X_LIB_PLCM.dll`, `tnetv107x_led.dll`, and `tnetv107x_keypad_PLCM.dll`.
