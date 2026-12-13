#!/usr/bin/env python3
"""Validate all B000FF images and record checksums in a cpe.nbt or NK.bin file."""

import argparse
import struct
import sys


def verify_b000ff_stream(data: bytes, start_off: int, label: str) -> int:
    if data[start_off : start_off + 7] != b"B000FF\n":
        raise ValueError(f"{label}: missing B000FF\\n magic at 0x{start_off:x}")

    img_start, img_len = struct.unpack_from("<II", data, start_off + 7)
    pos = start_off + 15
    rec_idx = 0

    while pos + 12 <= len(data):
        addr, length, stored_chksum = struct.unpack_from("<III", data, pos)
        pos += 12
        if addr == 0 and stored_chksum == 0:
            print(
                f"[{label}] OK: start=0x{img_start:08x} len=0x{img_len:08x} "
                f"entry=0x{length:08x} records={rec_idx} end=0x{pos:x}"
            )
            return pos

        if pos + length > len(data):
            raise ValueError(f"{label}: record {rec_idx} truncated at 0x{pos:x}")

        rec_bytes = data[pos : pos + length]
        calc_chksum = sum(rec_bytes) & 0xFFFFFFFF
        if calc_chksum != stored_chksum:
            raise ValueError(
                f"{label}: record {rec_idx} checksum mismatch at 0x{pos - 12:x}: "
                f"stored=0x{stored_chksum:08x} calc=0x{calc_chksum:08x}"
            )

        if not (img_start <= addr and addr + length <= img_start + img_len):
            raise ValueError(
                f"{label}: record {rec_idx} addr=0x{addr:08x} len=0x{length:x} "
                f"outside [0x{img_start:08x}, 0x{img_start + img_len:08x})"
            )

        pos += length
        rec_idx += 1

    raise ValueError(f"{label}: missing end record")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("image", help="Path to .nbt or .bin file")
    parser.add_argument(
        "--mode",
        choices=["nbt", "nk"],
        default="nbt",
        help="nbt = EBOOT + NK.bin concatenated; nk = standalone NK.bin",
    )
    args = parser.parse_args()

    with open(args.image, "rb") as f:
        data = f.read()

    if args.mode == "nbt":
        eboot_end = verify_b000ff_stream(data, 0, "EBOOT")
        nk_end = verify_b000ff_stream(data, eboot_end, "NK")
        if nk_end != len(data):
            raise ValueError(f"Trailing bytes after NK: {len(data) - nk_end}")
    else:
        nk_end = verify_b000ff_stream(data, 0, "NK")
        if nk_end != len(data):
            raise ValueError(f"Trailing bytes after NK: {len(data) - nk_end}")

    print("ALL B000FF CHECKSUMS VERIFIED.")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(1)
