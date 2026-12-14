#!/usr/bin/env python3
"""Extract uncompressed (RAW) WinCE module sections and PE export tables from cpe.nbt."""

import argparse
import json
import os
import struct


def load_b000ff(data: bytes, start_off: int):
    assert data[start_off : start_off + 7] == b"B000FF\n", f"Missing B000FF at 0x{start_off:x}"
    img_start, img_len = struct.unpack_from("<II", data, start_off + 7)
    pos = start_off + 15
    mem = bytearray(img_len)
    records = []
    while pos + 12 <= len(data):
        rec_file_off = pos
        addr, length, chksum = struct.unpack_from("<III", data, pos)
        pos += 12
        if addr == 0 and chksum == 0:
            return img_start, img_len, length, mem, records, pos
        rec_data = data[pos : pos + length]
        records.append((rec_file_off, addr, length, chksum))
        off = addr - img_start
        if 0 <= off and off + length <= img_len:
            mem[off : off + length] = rec_data
        pos += length
    raise ValueError("Truncated B000FF image")


def parse_exports(mem: bytearray, img_start: int, base_va: int, e32_off: int):
    # WinCE e32_rom header:
    # objcnt(2), imageflags(2), entryrva(4), vbase(4), subsysmajor(2), subsysminor(2),
    # stackmax(4), vsize(4), sect14rva(4), sect14size(4), timestamp(4), unit[9] (9*8 = 72 bytes)
    # unit[0] = EXP (Export Directory): rva(4), size(4) at e32_off + 36
    exp_rva, exp_size = struct.unpack_from("<II", mem, e32_off + 36)
    if exp_rva == 0 or exp_size == 0:
        return {}
    # Find section containing exp_rva
    return {"exp_rva": exp_rva, "exp_size": exp_size}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--nbt",
        default="firmware/polycom-cx3000/stock/4.0.7577.4531/cab/CPE/cpe.nbt",
        help="Path to cpe.nbt",
    )
    parser.add_argument(
        "--out",
        default="/tmp/cx3000_re",
        help="Output directory for extracted binaries",
    )
    parser.add_argument(
        "--modules",
        nargs="+",
        default=[
            "usbAudiofndrv.dll",
            "usbfn_tnetv107x.dll",
            "TNETV107xWaveDev_PLCM.dll",
            "tnetv107x_keypad_PLCM.dll",
            "Aries.exe",
        ],
    )
    args = parser.parse_args()

    os.makedirs(args.out, exist_ok=True)
    with open(args.nbt, "rb") as f:
        data = f.read()

    # Extract EBOOT
    eboot_start, eboot_len, eboot_entry, eboot_mem, _, nk_off = load_b000ff(data, 0)
    with open(os.path.join(args.out, "eboot.bin"), "wb") as f:
        f.write(eboot_mem)
    print(f"EBOOT: start=0x{eboot_start:08x} len=0x{eboot_len:x} entry=0x{eboot_entry:08x}")

    # Extract NK
    nk_start, nk_len, nk_entry, mem, records, _ = load_b000ff(data, nk_off)
    ecec_off = mem.find(b"ECEC")
    romhdr_va = struct.unpack_from("<I", mem, ecec_off + 4)[0]
    romhdr_off = romhdr_va - nk_start
    nummods = struct.unpack_from("<16I", mem, romhdr_off)[4]
    toc_off = romhdr_off + 0x54

    manifest = {}
    targets = set(args.modules)
    for i in range(nummods):
        off = toc_off + i * 32
        attr, ft_lo, ft_hi, fsize, name_va, e32_va, o32_va, load_va = struct.unpack_from("<IIIIIIII", mem, off)
        name_off = name_va - nk_start
        name = mem[name_off : mem.find(b"\x00", name_off)].decode("ascii", errors="replace")
        if name not in targets:
            continue

        e32_off = e32_va - nk_start
        objcnt, flags, entry_rva, vbase = struct.unpack_from("<HHII", mem, e32_off)
        exp_rva, exp_size = struct.unpack_from("<II", mem, e32_off + 36)
        o32_off = o32_va - nk_start

        secs = []
        exports = {}
        for s in range(objcnt):
            vsize, rva, psize, dataptr, realaddr, sflags = struct.unpack_from("<6I", mem, o32_off + s * 24)
            is_comp = bool(sflags & 0x00002000)
            sec_info = {
                "index": s,
                "vsize": vsize,
                "rva": rva,
                "psize": psize,
                "dataptr": dataptr,
                "realaddr": realaddr,
                "flags": sflags,
                "compressed": is_comp,
            }
            if not is_comp and psize > 0:
                sec_bytes = mem[dataptr - nk_start : dataptr - nk_start + psize]
                out_file = os.path.join(args.out, f"{name}.sec{s}.bin")
                with open(out_file, "wb") as out:
                    out.write(sec_bytes)
                sec_info["file"] = out_file

                # Parse exports if exp_rva falls inside this section
                if exp_rva and rva <= exp_rva < rva + vsize:
                    eoff = exp_rva - rva
                    # IMAGE_EXPORT_DIRECTORY: 40 bytes
                    # Characteristics(4), TimeDateStamp(4), Maj(2), Min(2), Name(4), Base(4),
                    # NumberOfFunctions(4), NumberOfNames(4), AddrOfFuncs(4), AddrOfNames(4), AddrOfNameOrds(4)
                    _, _, _, _, _, base_ord, num_funcs, num_names, aof_rva, aon_rva, aoo_rva = struct.unpack_from(
                        "<IIHHIIIIIII", sec_bytes, eoff
                    )
                    for idx in range(num_names):
                        name_rva = struct.unpack_from("<I", sec_bytes, (aon_rva - rva) + idx * 4)[0]
                        ord_idx = struct.unpack_from("<H", sec_bytes, (aoo_rva - rva) + idx * 2)[0]
                        func_rva = struct.unpack_from("<I", sec_bytes, (aof_rva - rva) + ord_idx * 4)[0]
                        n_start = name_rva - rva
                        n_end = sec_bytes.find(b"\x00", n_start)
                        ename = sec_bytes[n_start:n_end].decode("ascii", errors="replace")
                        exports[ename] = {
                            "rva": func_rva,
                            "va": realaddr - rva + func_rva,
                            "ordinal": base_ord + ord_idx,
                        }
            secs.append(sec_info)

        manifest[name] = {
            "vbase": vbase,
            "entry_rva": entry_rva,
            "sections": secs,
            "exports": exports,
        }
        print(f"Extracted {name}: {len(exports)} exports, {sum(1 for s in secs if not s['compressed'])} raw sections")

    with open(os.path.join(args.out, "manifest.json"), "w") as f:
        json.dump(manifest, f, indent=2)


if __name__ == "__main__":
    main()
