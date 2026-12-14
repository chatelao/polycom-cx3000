#!/usr/bin/env python3
"""Deterministic, fail-closed USB-always-on patcher for Polycom CX3000 (4.0.7577.4531)."""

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


PATCHES = [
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
]

NK_OFFSET = 0x2B5F3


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


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--input",
        default="firmware/stock/4.0.7577.4531/cab/CPE/cpe.nbt",
        help="Input stock cpe.nbt",
    )
    parser.add_argument(
        "--outdir",
        default="firmware/patched/usb-always-on-4.0.7577.4531",
        help="Output directory for patched images",
    )
    args = parser.parse_args()

    with open(args.input, "rb") as f:
        orig_data = f.read()

    buf = bytearray(orig_data)

    # Apply fail-closed patches
    report_lines = [
        "Polycom CX3000 USB-Always-On Patch Report",
        f"Input: {args.input} (SHA-256: {sha256_bytes(orig_data)})",
        "",
        "Applied Patches:",
    ]
    for p in PATCHES:
        actual = struct.unpack_from("<I", buf, p.file_off)[0]
        if actual != p.expected_u32:
            raise ValueError(
                f"Mismatch at {p.name} (file_off=0x{p.file_off:x}, va=0x{p.va:08x}): "
                f"expected 0x{p.expected_u32:08x}, got 0x{actual:08x}"
            )
        struct.pack_into("<I", buf, p.file_off, p.patched_u32)
        report_lines.append(
            f"  - {p.name}: VA=0x{p.va:08x} file_off=0x{p.file_off:08x} "
            f"0x{p.expected_u32:08x} -> 0x{p.patched_u32:08x} ({p.note})"
        )

    # Recompute B000FF checksums in NK.bin
    updated = update_b000ff_checksums(buf, NK_OFFSET)
    report_lines.append("")
    report_lines.append("Updated B000FF Record Checksums:")
    for rec_idx, old_c, new_c in updated:
        report_lines.append(f"  - record[{rec_idx}]: 0x{old_c:08x} -> 0x{new_c:08x}")

    os.makedirs(args.outdir, exist_ok=True)
    out_nbt = os.path.join(args.outdir, "cpe_usb_always_on.nbt")
    out_nk = os.path.join(args.outdir, "nk_usb_always_on.bin")
    out_report = os.path.join(args.outdir, "patch_report.txt")

    with open(out_nbt, "wb") as f:
        f.write(buf)

    nk_bytes = buf[NK_OFFSET:]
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

    print(report_text)


if __name__ == "__main__":
    main()
