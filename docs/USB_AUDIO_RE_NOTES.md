# USB Audio Reverse-Engineering Notes (`4.0.7577.4531`)

## Summary

Both **Polycom CX500/CX600/CX3000** (`PLCM` BSP) and **HP 4110/4120** (`SNOM` OEM BSP) run Microsoft Lync Phone Edition on the **TI TNETV107X** (`LEO` / `Aries`) platform:

- **`EBOOT`**: Unsigned `B000FF` bootloader (`0x00000000`–`0x0002b5f3` on Polycom, `0x00000000`–`0x0002b67b` on HP). `Leo_Shrub3322` is the default `SERIAL_NO`/`DEVICE_ID` string, not a console password.
- **`TNETV107xWaveDev_*.dll`**: `WAV_Init` initializes the TI Codec Engine / DSP (`devnodeServer.x64P`) audio subsystem at boot.
- **`usbAudiofndrv.dll`** (`sec[0]` base VA `0xc0871000`, uncompressed `RAW` in both images):
  - `CUACAudioStreamEngine` base constructor (`0xc08750a4`) initializes `m_bAllowAudioAccess` (`[this, #0x48]`) to `1` (`TRUE`) at `0xc08750f8` / `0xc0875110`.
  - `Aries.exe` / `uc.dll` opens `UAC1:` and calls `UAC_IOControl` (`0xc0874448`) with `dwIoControlCode = 2` (`0xc087445c` -> `0xc08745b4` -> `0xc0874308`), passing `0` (`FALSE`) when not signed into Lync.
  - `0xc0874308` calls `CUACAudioStreamEngine::AllowAudioAccess` (`0xc0873da8`) for both the Mic (`this + 0x368`) and Speaker (`this + 0x620`) stream engines.

## Applied In-Place ARMv6 Patches (`usbAudiofndrv.dll`, `sec[0]`)

| Device | VA | File Offset (`cpe.nbt`) | `NK` Record | Original | Patched |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Polycom CX3000** | `0xc087430c` | `0x02499296` | `133` | `e1a04001` (`mov r4, r1`) | `e3a04001` (`mov r4, #1`) |
| **Polycom CX3000** | `0xc0873dac` | `0x02498d36` | `133` | `e1a05001` (`mov r5, r1`) | `e3a05001` (`mov r5, #1`) |
| **HP 4120** | `0xc087430c` | `0x02496f6a` | `134` | `e1a04001` (`mov r4, r1`) | `e3a04001` (`mov r4, #1`) |
| **HP 4120** | `0xc0873dac` | `0x02496a0a` | `134` | `e1a05001` (`mov r5, r1`) | `e3a05001` (`mov r5, #1`) |
