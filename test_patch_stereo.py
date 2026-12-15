#!/usr/bin/env python3
"""Standalone stdlib-only tests for patch_stereo.py."""
import argparse
import os
import struct
import tempfile
import zipfile

import patch_stereo as ps


def make_synthetic_zip(path):
    prog = bytearray(ps.PROG_HALF_SIZE * 2)
    for at, orig, _, _ in ps.STEREO_PATCHES:
        prog[at:at + len(orig)] = orig
    ps.update_checksums(prog)
    even, odd = ps.split(prog)
    with zipfile.ZipFile(path, 'w', zipfile.ZIP_DEFLATED) as z:
        z.writestr('epr-17241.ic32', even)
        z.writestr('epr-17240.ic31', odd)
        z.writestr('epr-17239.ic4', b'SAMPLE_DATA')


def test_synthetic():
    assert os.path.basename(ps.default_out_path('puyopuy2.zip')) == 'puyopuy2s.zip'
    assert os.path.basename(ps.default_out_path('custom.zip')) == 'custom-stereo.zip'
    with tempfile.TemporaryDirectory(prefix='puyo2c2_stereo_') as tmp:
        src = os.path.join(tmp, 'puyopuy2.zip')
        out = os.path.join(tmp, 'puyopuy2-stereo.zip')
        make_synthetic_zip(src)

        info = ps.patch_zip(src, out)
        with zipfile.ZipFile(out, 'r') as z:
            even = z.read('epr-17241.ic32')
            odd = z.read('epr-17240.ic31')
            snd = z.read('epr-17239.ic4')
        assert snd == b'SAMPLE_DATA', 'sound ROM was modified'

        prog = ps.interleave(even, odd)
        for at, _, repl, _ in ps.STEREO_PATCHES:
            assert bytes(prog[at:at + len(repl)]) == repl, f'missing patch at {at:#x}'

        stored = struct.unpack_from('>HH', prog, ps.CHECKSUM_AT)
        assert stored == ps.compute_checksums(prog) == info['new_sums']

        # Refuses to double-patch
        try:
            ps.patch_zip(out, os.path.join(tmp, 'double.zip'))
            raise AssertionError('double-patch should have failed')
        except ValueError as e:
            assert 'already stereo-patched' in str(e)

        # Refuses to overwrite source in-place (including case-variant path on Windows)
        try:
            ps.patch_zip(src, os.path.join(tmp, 'PUYOPUY2.ZIP') if os.name == 'nt' else src)
            raise AssertionError('in-place overwrite should have failed')
        except ValueError as e:
            assert 'must differ' in str(e)

        # Refuses non-Puyo2 bytes
        bad = os.path.join(tmp, 'bad.zip')
        with zipfile.ZipFile(bad, 'w') as z:
            z.writestr('epr-17241.ic32', b'\x00' * ps.PROG_HALF_SIZE)
            z.writestr('epr-17240.ic31', b'\x00' * ps.PROG_HALF_SIZE)
        try:
            ps.patch_zip(bad, os.path.join(tmp, 'bad-out.zip'))
            raise AssertionError('wrong bytes should have failed')
        except ValueError as e:
            assert 'unexpected bytes' in str(e)


def test_real_rom(rom_zip):
    with tempfile.TemporaryDirectory(prefix='puyo2c2_stereo_real_') as tmp:
        out = os.path.join(tmp, 'puyopuy2-stereo.zip')
        info = ps.patch_zip(rom_zip, out)
        assert info['old_sums'] == (0x240c, 0xeb1f), f'unexpected stock checksums: {info["old_sums"]}'
        assert info['new_sums'] == (0xbaa8, 0xc921), f'unexpected stereo checksums: {info["new_sums"]}'
        with zipfile.ZipFile(out, 'r') as z:
            prog = ps.interleave(z.read(info['even_name']), z.read(info['odd_name']))
        assert struct.unpack_from('>HH', prog, ps.CHECKSUM_AT) == ps.compute_checksums(prog)
        print(f'real ROM check PASS: {info["even_crc"]:08x} / {info["odd_crc"]:08x} (checksums baa8,c921)')


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--rom', help='Optional path to stock puyopuy2.zip for real-ROM verification')
    args = p.parse_args()

    test_synthetic()
    print('synthetic checks PASS')
    if args.rom:
        test_real_rom(args.rom)


if __name__ == '__main__':
    main()
