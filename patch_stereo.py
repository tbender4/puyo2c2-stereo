#!/usr/bin/env python3
"""patch_stereo.py [-o OUT.zip] INPUT.zip

Standalone stereo audio patcher for Sega System C2 Puyo Puyo 2 (puyopuy2).
Removes the C2 sound driver's two mono-downmix instructions and updates the
16-bit EPROM checksums at 0x1f8 (IC32) / 0x1fa (IC31) for TEST SYSTEM ->
MEMORY TEST. Physical hardware validation is still pending.

Works on stock puyopuy2.zip and compatible C2 builds (stdlib-only, Python 3).
WARNING: Only use stereo-patched EPROMs on a stereo-modded System C2 PCB
(a mono tap on MOL loses hard-right sounds).
"""
import argparse
import hashlib
import os
import shutil
import struct
import tempfile
import zipfile
import zlib

PROG_HALF_SIZE = 0x80000  # 512 KB per program EPROM (1 MB interleaved)
CHECKSUM_AT = 0x0001f8

STEREO_PATCHES = (
    # (byte_offset, expected_original_bytes, replacement_bytes, description)
    (0x047018, b'\x06\x04\x00\x20', b'\x4e\x71\x4e\x71', 'nop addi.b #$20, d4 (mono-downmix volume table)'),
    (0x0470a4, b'\x00\x00\x00\xc0', b'\x4e\x71\x4e\x71', 'nop ori.b  #$c0, d0 (force L+R mono on $B4+ch)'),
)

STOCK_CRCS = {
    'even': 0x1cad1149,  # epr-17241.ic32
    'odd':  0xbeecf96d,  # epr-17240.ic31
}


def compute_checksums(prog):
    """Return (ic32_even, ic31_odd) 16-bit EPROM checksums matching MEMORY TEST."""
    if len(prog) != PROG_HALF_SIZE * 2:
        raise ValueError(f'expected 1 MB program, got {len(prog)} bytes')
    return tuple(
        sum((prog[a] << 8) | prog[a + 2] for a in range(off, len(prog), 4)
            if not (CHECKSUM_AT <= a < CHECKSUM_AT + 8)) & 0xffff
        for off in (0, 1)
    )


def update_checksums(prog):
    """Write updated 16-bit EPROM checksums to 0x1f8 (IC32) and 0x1fa (IC31)."""
    sums = compute_checksums(prog)
    prog[CHECKSUM_AT:CHECKSUM_AT + 4] = struct.pack('>HH', *sums)
    return sums


def interleave(even, odd):
    if len(even) != PROG_HALF_SIZE or len(odd) != PROG_HALF_SIZE:
        raise ValueError(f'expected two 512 KB EPROMs, got {len(even)} and {len(odd)} bytes')
    prog = bytearray(PROG_HALF_SIZE * 2)
    prog[0::2] = even
    prog[1::2] = odd
    return prog


def split(prog):
    return bytes(prog[0::2]), bytes(prog[1::2])


def apply_stereo(prog):
    """Apply the two 4-byte stereo NOP patches and update EPROM checksums."""
    prog = bytearray(prog)
    for at, orig, repl, desc in STEREO_PATCHES:
        got = bytes(prog[at:at + len(orig)])
        if got == repl:
            raise ValueError(f'ROM already stereo-patched at {at:#08x} ({desc})')
        if got != orig:
            raise ValueError(
                f'unexpected bytes at {at:#08x} ({desc}): got {got.hex()}, expected {orig.hex()}'
            )
        prog[at:at + len(orig)] = repl
    sums = update_checksums(prog)
    return prog, sums


def find_program_chips(entries):
    """Return the IC32 and IC31 filenames from the ZIP directory."""
    chips = [entry for entry in entries if entry.file_size == PROG_HALF_SIZE]
    # Prefer stock CRCs even if the files were renamed.
    even = [e.filename for e in chips if e.CRC == STOCK_CRCS['even']]
    odd = [e.filename for e in chips if e.CRC == STOCK_CRCS['odd']]
    if len(even) > 1 or len(odd) > 1:
        raise ValueError('duplicate stock EPROM in zip')
    if not (even and odd):
        even = [e.filename for e in chips if e.filename.lower().endswith('.ic32')]
        odd = [e.filename for e in chips if e.filename.lower().endswith('.ic31')]
    if len(even) != 1 or len(odd) != 1:
        raise ValueError('expected one even (.ic32) and one odd (.ic31) 512 KB program EPROM in zip')
    return even[0], odd[0]


def patch_zip(src_zip, out_zip):
    if os.path.exists(out_zip) and os.path.samefile(src_zip, out_zip):
        raise ValueError('output zip path must differ from input zip path (refusing to overwrite source ROM)')
    with zipfile.ZipFile(src_zip) as zin:
        entries = [e for e in zin.infolist() if not e.is_dir()]
        if len({e.filename.casefold() for e in entries}) != len(entries):
            raise ValueError('duplicate zip entry')
        even_name, odd_name = find_program_chips(entries)
        prog = interleave(zin.read(even_name), zin.read(odd_name))
        old_sums = struct.unpack_from('>HH', prog, CHECKSUM_AT)
        patched, new_sums = apply_stereo(prog)
        if old_sums != compute_checksums(prog):
            raise ValueError('input EPROM checksums do not match. Verify the dump before patching')
        new_even, new_odd = split(patched)
        replacements = {even_name: new_even, odd_name: new_odd}

        out_dir = os.path.dirname(os.path.abspath(out_zip))
        os.makedirs(out_dir, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=out_dir) as tmp:
            staged = os.path.join(tmp, 'stereo.zip')
            with zipfile.ZipFile(staged, 'w', zipfile.ZIP_DEFLATED) as zout:
                for entry in entries:
                    name = entry.filename
                    if name in replacements:
                        zout.writestr(name, replacements[name])
                    else:
                        with zin.open(entry) as src, zout.open(name, 'w') as dest:
                            shutil.copyfileobj(src, dest)
            os.replace(staged, out_zip)

    return {
        'even_name': even_name,
        'odd_name': odd_name,
        'even_crc': zlib.crc32(new_even) & 0xffffffff,
        'odd_crc': zlib.crc32(new_odd) & 0xffffffff,
        'even_sha1': hashlib.sha1(new_even).hexdigest(),
        'odd_sha1': hashlib.sha1(new_odd).hexdigest(),
        'old_sums': old_sums,
        'new_sums': new_sums,
    }


def default_out_path(src_zip):
    parent, fname = os.path.split(src_zip)
    stem, ext = os.path.splitext(fname)
    out_stem = 'puyopuy2s' if stem.lower() == 'puyopuy2' else f'{stem}-stereo'
    return os.path.join(parent, f'{out_stem}{ext or ".zip"}')


def main():
    p = argparse.ArgumentParser(
        description='Patch a Sega System C2 Puyo Puyo 2 zip to restore YM3438 stereo panning.'
    )
    p.add_argument('input_zip', help='Input MAME zip (e.g. puyopuy2.zip)')
    p.add_argument('-o', '--output', help='Output zip path (default: puyopuy2s.zip for puyopuy2.zip, otherwise <input>-stereo.zip)')
    args = p.parse_args()

    out_zip = args.output or default_out_path(args.input_zip)
    try:
        info = patch_zip(args.input_zip, out_zip)
    except (OSError, zipfile.BadZipFile, ValueError, RuntimeError) as exc:
        raise SystemExit(f'error: {exc}')

    print(f'written {out_zip}')
    print(f'  {info["even_name"]:<18s} 524288  {info["even_crc"]:08x}  {info["even_sha1"]}')
    print(f'  {info["odd_name"]:<18s} 524288  {info["odd_crc"]:08x}  {info["odd_sha1"]}')
    print(
        f'  EPROM checksums (0x1f8/0x1fa): '
        f'{info["old_sums"][0]:04x},{info["old_sums"][1]:04x} -> '
        f'{info["new_sums"][0]:04x},{info["new_sums"][1]:04x}'
    )


if __name__ == '__main__':
    main()
