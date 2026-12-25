#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Reproduce the experimental 14.23 binary hotfix, or extract/verify legacy
ViceFX launchers and their original in-game module. No network I/O.
"""
import argparse
import hashlib
import struct
from pathlib import Path

SOURCE_SHA = "3d674cf6898f013f6c4ceb957571d015372d4535598d5884c50dededbe87478e"
HOTFIX_SHA = "c0b513c129fb6fa39e39c72ac2486d3f988cd5ec365a11999cc4047ad9de0382"
SOURCE_SIZE = 37592352
OFFSETS = (0x9FEA, 0xA7CBA)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read_original(path):
    data = Path(path).read_bytes()
    if len(data) != SOURCE_SIZE or sha(data) != SOURCE_SHA:
        raise ValueError("Not the exact archived upstream v1.1.3-test1 ELF; refusing.")
    return data


def embedded(data, start_name, end_name):
    """Read a file-backed symbol range from an unstripped ELF64 LE executable."""
    if data[:7] != b"\x7fELF\x02\x01\x01" or len(data) < 64:
        raise ValueError("Expected little-endian ELF64")
    hdr = struct.unpack_from("<16sHHIQQQIHHHHHH", data)
    _, _, machine, _, _, phoff, shoff, _, _, phsize, phnum, shsize, shnum, _ = hdr
    if machine != 62 or phsize != 56 or shsize != 64 or not shnum:
        raise ValueError("Unsupported ELF layout")
    sections = [struct.unpack_from("<IIQQQQIIQQ", data, shoff+i*shsize)
                for i in range(shnum)]
    symbols = {}
    for s in sections:
        if s[1] != 2:  # SHT_SYMTAB
            continue
        _, _, _, _, off, size, link, _, _, entsize = s
        if entsize != 24 or size % entsize:
            raise ValueError("Unsupported symbol table")
        strings = sections[link]
        table = data[strings[4]:strings[4]+strings[5]]
        for pos in range(off, off+size, entsize):
            name, _, _, _, value, _ = struct.unpack_from("<IBBHQQ", data, pos)
            end = table.find(b"\0", name)
            if end < 0:
                raise ValueError("Unterminated symbol name")
            key = table[name:end].decode("ascii", errors="replace")
            if key in (start_name, end_name) and key in symbols and symbols[key] != value:
                raise ValueError("Ambiguous embedded range")
            if key in (start_name, end_name):
                symbols[key] = value
    start, end = symbols[start_name], symbols[end_name]
    if end <= start:
        raise ValueError("Invalid embedded range")
    for i in range(phnum):
        kind, _, off, va, _, filesz, _, _ = struct.unpack_from(
            "<IIQQQQQQ", data, phoff+i*phsize)
        if kind == 1 and va <= start < end <= va+filesz:
            a, b = off+start-va, off+end-va
            if b > len(data):
                raise ValueError("Truncated segment")
            blob = data[a:b]
            if blob[:4] != b"\x7fELF":
                raise ValueError("Embedded range does not start with ELF")
            return blob
    raise ValueError("Embedded range is not file-backed")


def inner(data):
    return embedded(data, "g_payload", "g_payload_end")


def module(data):
    return embedded(data, "_binary_vk_bin_start", "_binary_vk_bin_end")


def hotfix(src, out):
    data = bytearray(read_original(src))
    for off in OFFSETS:
        if data[off-4:off+2] != bytes.fromhex("81 fb 00 00 22 14"):
            raise ValueError(f"Unexpected SDK comparison at {off:#x}")
        data[off] = 0x23
    if sha(data) != HOTFIX_SHA:
        raise ValueError("Unexpected hotfix SHA-256")
    Path(out).write_bytes(data)
    print("14.23-only binary hotfix SHA-256:", sha(data))


def extract(src, out):
    data = inner(read_original(src))
    Path(out).write_bytes(data)
    print("Upstream worker SHA-256:", sha(data))
    print("Upstream graphics module SHA-256:", sha(module(data)))


def verify(src, worker, auto):
    original = module(inner(read_original(src)))
    rebuilt = Path(worker).read_bytes()
    if module(rebuilt) != original:
        raise ValueError("The graphics module changed during the loader rebuild")
    if inner(Path(auto).read_bytes()) != rebuilt:
        raise ValueError("The auto-launcher embeds a different worker")
    print("Original graphics module preserved:", sha(original))
    print("Rebuilt launcher SHA-256:", sha(Path(auto).read_bytes()))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("hotfix", "extract"):
        sub = commands.add_parser(name)
        sub.add_argument("original")
        sub.add_argument("output")
    sub = commands.add_parser("verify")
    sub.add_argument("original")
    sub.add_argument("worker")
    sub.add_argument("auto")
    args = parser.parse_args()
    if args.command == "hotfix":
        hotfix(args.original, args.output)
    elif args.command == "extract":
        extract(args.original, args.output)
    else:
        verify(args.original, args.worker, args.auto)


if __name__ == "__main__":
    main()
