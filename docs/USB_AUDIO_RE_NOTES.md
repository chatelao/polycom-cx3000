# USB Audio Reverse-Engineering Notes (`4.0.7577.4531`)

## Summary

- **`EBOOT`** (`0x00000000`–`0x0002b5f3` in `cpe.nbt`): Unsigned `B000FF` bootloader. `Leo_Shrub3322` (`0x8ffc41a8`) is the default `SERIAL_NO`/`DEVICE_ID` string, not a console password.
- **`TNETV107xWaveDev_PLCM.dll`** (`sec[0]` base VA `0xc0841000`): `WAV_Init` (`0xc085f448`) -> `0xc085f030` initializes the TI Codec Engine / DSP (`devnodeServer.x64P`) audio subsystem at boot.
- **`usbAudiofndrv.dll`** (`sec[0]` base VA `0xc0871000`, file offset `0x2495f8a` in `B000FF` record `133`):
  - `CUACAudioStreamEngine` base constructor (`0xc08750a4`) initializes `m_bAllowAudioAccess` (`[this, #0x48]`) to `1` (`TRUE`) at `0xc08750f8` / `0xc0875110`.
  - `Aries.exe` / `uc.dll` opens `UAC1:` and calls `UAC_IOControl` (`0xc0874448`) with `dwIoControlCode = 2` (`0xc087445c` -> `0xc08745b4` -> `0xc0874308`), passing `0` (`FALSE`) when not signed into Lync.
  - `0xc0874308` calls `CUACAudioStreamEngine::AllowAudioAccess` (`0xc0873da8`) for both the Mic (`this + 0x368`) and Speaker (`this + 0x620`) stream engines.

## Applied In-Place ARMv6 Patches (`usbAudiofndrv.dll`, `sec[0]`)

| VA | File Offset (`cpe.nbt`) | Original | Patched | Purpose |
| :--- | :--- | :--- | :--- | :--- |
| `0xc087430c` | `0x2499296` | `e1a04001` (`mov r4, r1`) | `e3a04001` (`mov r4, #1`) | Force `bAllow = 1` in `UAC_IOControl` IOCTL 2 handler (`0xc0874308`) |
| `0xc0873dac` | `0x2498d36` | `e1a05001` (`mov r5, r1`) | `e3a05001` (`mov r5, #1`) | Force `bAllow = 1` in `CUACAudioStreamEngine::AllowAudioAccess` (`0xc0873da8`) |
