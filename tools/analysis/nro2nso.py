# SPDX-License-Identifier: GPL-3.0-or-later
"""Wrap an NRO (a module the game loads at run time through nn::ro) as an uncompressed NSO, so the lifter and the runtime's
NSO loader take it like any ExeFS module.

    python tools/analysis/nro2nso.py IN.nro OUT

NRO layout (Switchbrew "NRO"): the image starts at file offset 0 with the same "+4 = MOD0 offset" word an NSO's text has;
header at 0x10 ("NRO0", +0x08 total size), segments at 0x20 (text), 0x28 (ro), 0x30 (data) as (offset, size), bss size at
0x38, build id at 0x40. Offsets are image offsets, so they become the NSO's memory offsets unchanged. The NSO written here has
flags 0 (no LZ4), the NRO's build id, and SHA-256 hashes of the segments.
"""
import hashlib
import struct
import sys


def nro_to_nso(d):
    if d[0x10:0x14] != b'NRO0':
        raise ValueError('not an NRO (no NRO0 magic at 0x10)')
    segs = [struct.unpack_from('<II', d, 0x20 + 8 * i) for i in range(3)]
    bss = struct.unpack_from('<I', d, 0x38)[0]
    build_id = d[0x40:0x60]
    datas = [d[o:o + s] for o, s in segs]
    hdr = bytearray(0x100)
    hdr[0:4] = b'NSO0'
    struct.pack_into('<III', hdr, 4, 0, 0, 0)                  # version, reserved, flags (uncompressed)
    off = 0x100
    for i, ((moff, size), data) in enumerate(zip(segs, datas)):
        extra = bss if i == 2 else 0                           # text: module name offset, ro: name size, data: bss size
        struct.pack_into('<IIII', hdr, 0x10 + 0x10 * i, off, moff, size, extra)
        struct.pack_into('<I', hdr, 0x60 + 4 * i, size)        # stored size = size (no compression)
        hdr[0xA0 + 0x20 * i:0xC0 + 0x20 * i] = hashlib.sha256(data).digest()
        off += size
    hdr[0x40:0x60] = build_id
    return bytes(hdr) + b''.join(datas)


def main(argv):
    if len(argv) != 3:
        sys.exit(__doc__)
    d = open(argv[1], 'rb').read()
    out = nro_to_nso(d)
    open(argv[2], 'wb').write(out)
    print('%s -> %s: %d bytes, build id %s' % (argv[1], argv[2], len(out), d[0x40:0x60].hex().upper()))


if __name__ == '__main__':
    main(sys.argv)
