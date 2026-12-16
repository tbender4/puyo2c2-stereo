#!/usr/bin/env python3
"""Standalone stdlib-only tests for patch_stereo.py."""
import argparse
import os
import struct
import tempfile
import zipfile
from unittest import TestCase
from unittest.mock import patch

import patch_stereo as ps


def make_synthetic_zip(path, corrupt=False):
    prog = bytearray(ps.PROG_HALF_SIZE * 2)
    for at, orig, _, _ in ps.STEREO_PATCHES:
        prog[at:at + len(orig)] = orig
    ps.update_checksums(prog)
    if corrupt:
        prog[-1] ^= 1
    even, odd = ps.split(prog)
    with zipfile.ZipFile(path, 'w', zipfile.ZIP_DEFLATED) as z:
        z.writestr('epr-17241.ic32', even)
        z.writestr('epr-17240.ic31', odd)
        z.writestr('epr-17239.ic4', b'SAMPLE_DATA')


class PatcherTests(TestCase):
    def test_synthetic(self):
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

            assert tuple((n - o) & 0xffff for o, n in zip(info['old_sums'], stored)) == (0x969c, 0xde02)

            # A failed write must leave the previous output intact.
            with patch.object(zipfile.ZipFile, 'writestr', side_effect=OSError('disk full')):
                with self.assertRaisesRegex(OSError, 'disk full'):
                    ps.patch_zip(src, out)
            with zipfile.ZipFile(out) as z:
                assert z.read(info['even_name']) == even and z.read(info['odd_name']) == odd

            with self.assertRaisesRegex(ValueError, 'already stereo-patched'):
                ps.patch_zip(out, os.path.join(tmp, 'double.zip'))
            with self.assertRaisesRegex(ValueError, 'must differ'):
                ps.patch_zip(src, os.path.join(tmp, 'PUYOPUY2.ZIP') if os.name == 'nt' else src)

            bad = os.path.join(tmp, 'bad.zip')
            make_synthetic_zip(bad, corrupt=True)
            with self.assertRaisesRegex(ValueError, 'input EPROM checksums'):
                ps.patch_zip(bad, out)
            with zipfile.ZipFile(bad, 'a') as z:
                z.writestr('EPR-17241.IC32', b'shadow')
            with self.assertRaisesRegex(ValueError, 'duplicate zip entry'):
                ps.patch_zip(bad, out)

            with zipfile.ZipFile(bad, 'w') as z:
                z.writestr('epr-17241.ic32', bytes(ps.PROG_HALF_SIZE))
                z.writestr('epr-17240.ic31', bytes(ps.PROG_HALF_SIZE))
            with self.assertRaisesRegex(ValueError, 'unexpected bytes'):
                ps.patch_zip(bad, out)


def check_real_rom(rom_zip):
    with tempfile.TemporaryDirectory(prefix='puyo2c2_stereo_real_') as tmp:
        out = os.path.join(tmp, 'puyopuy2-stereo.zip')
        info = ps.patch_zip(rom_zip, out)
        assert (info['even_crc'], info['odd_crc']) == (0x6e21458c, 0x9ab89364)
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

    PatcherTests().test_synthetic()
    print('synthetic checks PASS')
    if args.rom:
        check_real_rom(args.rom)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Checks require assertions. Run Python without -O or PYTHONOPTIMIZE.")
    main()
