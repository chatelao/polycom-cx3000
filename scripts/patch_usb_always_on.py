#!/usr/bin/env python3
"""Deterministic, fail-closed USB-always-on patcher for Aries LPE devices (4.0.7577.4531)."""

import argparse
import hashlib
import os
import struct
from dataclasses import dataclass


@dataclass(frozen=True)
class ArmPatch:
    name: str
    va: int
    file_off: int
    expected_u32: int
    patched_u32: int
    note: str


@dataclass(frozen=True)
class DeviceTarget:
    key: str
    display_name: str
    input_nbt: str
    outdir: str
    nk_offset: int
    patches: tuple[ArmPatch, ...]


TARGETS: dict[str, DeviceTarget] = {
    "polycom-cx3000": DeviceTarget(
        key="polycom-cx3000",
        display_name="Polycom CX500 / CX600 / CX3000 (4.0.7577.4531)",
        input_nbt="firmware/polycom-cx3000/stock/4.0.7577.4531/cab/CPE/cpe.nbt",
        outdir="firmware/polycom-cx3000/patched/usb-always-on-4.0.7577.4531",
        nk_offset=0x2B5F3,
        patches=(
            ArmPatch(
                name="usbAudiofndrv.dll!UAC_IOControl_IOCTL2_AllowAudioAccess",
                va=0xC087430C,
                file_off=0x02499296,
                expected_u32=0xE1A04001,  # mov r4, r1
                patched_u32=0xE3A04001,   # mov r4, #1
                note="Force bAllow=1 in UAC_IOControl IOCTL 2 handler",
            ),
            ArmPatch(
                name="usbAudiofndrv.dll!CUACAudioStreamEngine::AllowAudioAccess",
                va=0xC0873DAC,
                file_off=0x02498D36,
                expected_u32=0xE1A05001,  # mov r5, r1
                patched_u32=0xE3A05001,   # mov r5, #1
                note="Force bAllow=1 in CUACAudioStreamEngine::AllowAudioAccess",
            ),
        ),
    ),
    "hp-4120": DeviceTarget(
        key="hp-4120",
        display_name="HP 4110 / HP 4120 (4.0.7577.4531)",
        input_nbt="firmware/hp-4120/stock/4.0.7577.4531/cab/CPE/cpe.nbt",
        outdir="firmware/hp-4120/patched/usb-always-on-4.0.7577.4531",
        nk_offset=0x2B67B,
        patches=(
            ArmPatch(
                name="usbAudiofndrv.dll!UAC_IOControl_IOCTL2_AllowAudioAccess",
                va=0xC087430C,
                file_off=0x02496F6A,
                expected_u32=0xE1A04001,  # mov r4, r1
                patched_u32=0xE3A04001,   # mov r4, #1
                note="Force bAllow=1 in UAC_IOControl IOCTL 2 handler",
            ),
            ArmPatch(
                name="usbAudiofndrv.dll!CUACAudioStreamEngine::AllowAudioAccess",
                va=0xC0873DAC,
                file_off=0x02496A0A,
                expected_u32=0xE1A05001,  # mov r5, r1
                patched_u32=0xE3A05001,   # mov r5, #1
                note="Force bAllow=1 in CUACAudioStreamEngine::AllowAudioAccess",
            ),
        ),
    ),
}


def update_b000ff_checksums(buf: bytearray, start_off: int) -> list[tuple[int, int, int]]:
    assert buf[start_off : start_off + 7] == b"B000FF\n"
    pos = start_off + 15
    updated = []
    rec_idx = 0
    while pos + 12 <= len(buf):
        addr, length, old_chksum = struct.unpack_from("<III", buf, pos)
        if addr == 0 and old_chksum == 0:
            break
        rec_bytes = buf[pos + 12 : pos + 12 + length]
        new_chksum = sum(rec_bytes) & 0xFFFFFFFF
        if new_chksum != old_chksum:
            struct.pack_into("<I", buf, pos + 8, new_chksum)
            updated.append((rec_idx, old_chksum, new_chksum))
        pos += 12 + length
        rec_idx += 1
    return updated


def sha256_bytes(b: bytes | bytearray) -> str:
    return hashlib.sha256(b).hexdigest()


def patch_target(target: DeviceTarget, input_override: str | None, outdir_override: str | None):
    input_path = input_override or target.input_nbt
    outdir = outdir_override or target.outdir

    with open(input_path, "rb") as f:
        orig_data = f.read()

    buf = bytearray(orig_data)

    report_lines = [
        f"{target.display_name} USB-Always-On Patch Report",
        f"Input: {input_path} (SHA-256: {sha256_bytes(orig_data)})",
        "",
        "Applied Patches:",
    ]
    for p in target.patches:
        actual = struct.unpack_from("<I", buf, p.file_off)[0]
        if actual != p.expected_u32:
            raise ValueError(
                f"[{target.key}] Mismatch at {p.name} (file_off=0x{p.file_off:x}, va=0x{p.va:08x}): "
                f"expected 0x{p.expected_u32:08x}, got 0x{actual:08x}"
            )
        struct.pack_into("<I", buf, p.file_off, p.patched_u32)
        report_lines.append(
            f"  - {p.name}: VA=0x{p.va:08x} file_off=0x{p.file_off:08x} "
            f"0x{p.expected_u32:08x} -> 0x{p.patched_u32:08x} ({p.note})"
        )

    updated = update_b000ff_checksums(buf, target.nk_offset)
    report_lines.append("")
    report_lines.append("Updated B000FF Record Checksums:")
    for rec_idx, old_c, new_c in updated:
        report_lines.append(f"  - record[{rec_idx}]: 0x{old_c:08x} -> 0x{new_c:08x}")

    os.makedirs(outdir, exist_ok=True)
    out_nbt = os.path.join(outdir, "cpe_usb_always_on.nbt")
    out_nk = os.path.join(outdir, "nk_usb_always_on.bin")
    out_report = os.path.join(outdir, "patch_report.txt")
    out_sums = os.path.join(outdir, "SHA256SUMS.txt")

    with open(out_nbt, "wb") as f:
        f.write(buf)

    nk_bytes = buf[target.nk_offset :]
    with open(out_nk, "wb") as f:
        f.write(nk_bytes)

    report_lines.extend(
        [
            "",
            "Outputs:",
            f"  - {out_nbt} ({len(buf)} bytes, SHA-256: {sha256_bytes(buf)})",
            f"  - {out_nk} ({len(nk_bytes)} bytes, SHA-256: {sha256_bytes(nk_bytes)})",
        ]
    )
    report_text = "\n".join(report_lines) + "\n"
    with open(out_report, "w") as f:
        f.write(report_text)

    sums_text = (
        f"{sha256_bytes(buf)}  cpe_usb_always_on.nbt\n"
        f"{sha256_bytes(nk_bytes)}  nk_usb_always_on.bin\n"
        f"{sha256_bytes(report_text.encode('utf-8'))}  patch_report.txt\n"
    )
    with open(out_sums, "w") as f:
        f.write(sums_text)

    print(report_text)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--device",
        choices=[*TARGETS.keys(), "all"],
        default="all",
        help="Target device firmware to patch (default: all)",
    )
    parser.add_argument(
        "--input",
        default=None,
        help="Override input stock cpe.nbt (only valid for single --device)",
    )
    parser.add_argument(
        "--outdir",
        default=None,
        help="Override output directory (only valid for single --device)",
    )
    args = parser.parse_args()

    if args.device == "all":
        if args.input or args.outdir:
            raise ValueError("--input and --outdir cannot be used with --device all")
        for target in TARGETS.values():
            patch_target(target, None, None)
    else:
        patch_target(TARGETS[args.device], args.input, args.outdir)


if __name__ == "__main__":
    main()
