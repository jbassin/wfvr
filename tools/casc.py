#!/usr/bin/env python3
"""Read files straight out of the local WoW Forever install (Blizzard's CASC storage).

    tools/casc.py info                 # build, file counts
    tools/casc.py get <fileDataID> [out]   # extract one file by fileDataID

From Python:
    import casc
    st = casc.Storage()                # finds the `wowf` build in .build.info
    data = st.read_fdid(134400)        # bytes, or raises KeyError if not stored locally
    for fdid, data in st.read_many(fdids): ...   # efficient bulk read (one root/encoding pass)

How it works (format notes: wowdev.wiki TACT/CASC pages):
  .build.info (Product=wowf) -> build key -> Data/config/xx/yy/<build key>: `root` (content key)
  and `encoding` (content + encoded key).
  Data/data/*.idx: local index, first 9 bytes of an encoded key -> (data.NNN, offset, size).
  encoding file: content key -> encoded key (paged, sorted; we binary-search the page index).
  root file (TSFM/MFST): fileDataID -> content key, per locale/content-flag block.
  Each stored blob is BLTE: chunks that are raw ('N') or zlib ('Z'); encrypted ('E') chunks
  are skipped (needs keys we don't have; interface art isn't encrypted).
Only the standard library is used. Reads are local: nothing goes over the network.
"""
import bisect
import os
import struct
import sys
import zlib

from char import WOW  # noqa: E402  (the _forever_ folder; its parent holds Data/ and .build.info)
WOW_ROOT = os.path.dirname(WOW.rstrip('/'))
PRODUCT = 'wowf'
LOCALE_ENUS = 0x2
CF_LOW_VIOLENCE = 0x80
CF_NO_NAME_HASH = 0x10000000


class EncryptedError(Exception):
    pass


def blte_decode(data):
    if data[:4] != b'BLTE':
        raise ValueError('not BLTE')
    header_size = struct.unpack('>I', data[4:8])[0]
    if header_size == 0:
        return _blte_chunk(data[8:])
    count = struct.unpack('>I', b'\0' + data[9:12])[0]
    pos = 12
    sizes = []
    for _ in range(count):
        comp, _decomp = struct.unpack('>II', data[pos:pos + 8])
        sizes.append(comp)
        pos += 24
    pos = header_size
    out = []
    for comp in sizes:
        out.append(_blte_chunk(data[pos:pos + comp]))
        pos += comp
    return b''.join(out)


def _blte_chunk(chunk):
    mode = chunk[:1]
    if mode == b'N':
        return chunk[1:]
    if mode == b'Z':
        return zlib.decompress(chunk[1:])
    if mode == b'F':
        return blte_decode(chunk[1:])
    if mode == b'E':
        raise EncryptedError('encrypted BLTE chunk')
    raise ValueError(f'unsupported BLTE chunk mode {mode!r}')


class Storage:
    def __init__(self, wow_root=WOW_ROOT, product=PRODUCT):
        self.wow_root = wow_root
        self.data_dir = os.path.join(wow_root, 'Data')
        self.build_key, self.version = self._build_info(product)
        self.config = self._read_config(self.build_key)
        self._index = None
        self._encoding = None
        self._files = {}

    # --- config ---
    def _build_info(self, product):
        lines = open(os.path.join(self.wow_root, '.build.info'), encoding='utf-8').read().splitlines()
        cols = [c.split('!')[0] for c in lines[0].split('|')]
        for line in lines[1:]:
            row = dict(zip(cols, line.split('|')))
            if row.get('Product') == product and row.get('Active') == '1':
                return row['Build Key'], row.get('Version')
        raise SystemExit(f'no active {product} build in .build.info')

    def _read_config(self, key):
        p = os.path.join(self.data_dir, 'config', key[:2], key[2:4], key)
        out = {}
        for line in open(p, encoding='utf-8'):
            if ' = ' in line:
                k, v = line.rstrip('\n').split(' = ', 1)
                out[k] = v.split()
        return out

    # --- local index: ekey[:9] -> (archive, offset, size) ---
    def _load_index(self):
        d = os.path.join(self.data_dir, 'data')
        latest = {}
        for name in os.listdir(d):
            if name.endswith('.idx') and len(name) == 14:
                bucket, ver = name[:2], int(name[2:10], 16)
                if bucket not in latest or ver > latest[bucket][0]:
                    latest[bucket] = (ver, name)
        index = {}
        for _, name in latest.values():
            raw = open(os.path.join(d, name), 'rb').read()
            size = struct.unpack('<I', raw[0x20:0x24])[0]
            pos, end = 0x28, 0x28 + size
            while pos + 18 <= end:
                key = raw[pos:pos + 9]
                hi = raw[pos + 9]
                lo = struct.unpack('>I', raw[pos + 10:pos + 14])[0]
                length = struct.unpack('<I', raw[pos + 14:pos + 18])[0]
                val = (hi << 32) | lo
                index.setdefault(key, (val >> 30, val & 0x3FFFFFFF, length))
                pos += 18
        self._index = index

    def read_ekey(self, ekey):
        if self._index is None:
            self._load_index()
        ent = self._index.get(ekey[:9])
        if ent is None:
            raise KeyError(f'ekey {ekey.hex()} not in local storage')
        archive, offset, length = ent
        f = self._files.get(archive)
        if f is None:
            f = self._files[archive] = open(os.path.join(self.data_dir, 'data', f'data.{archive:03d}'), 'rb')
        f.seek(offset)
        blob = f.read(length)
        return blte_decode(blob[30:])

    # --- encoding: ckey -> ekey ---
    def _load_encoding(self):
        raw = self.read_ekey(bytes.fromhex(self.config['encoding'][1]))
        if raw[:2] != b'EN':
            raise ValueError('bad encoding header')
        ckey_size, ekey_size = raw[3], raw[4]
        ce_page_kb = struct.unpack('>H', raw[5:7])[0]
        ce_pages = struct.unpack('>I', raw[9:13])[0]
        espec_size = struct.unpack('>I', raw[18:22])[0]
        pos = 22 + espec_size
        firsts = []
        for i in range(ce_pages):
            firsts.append(raw[pos:pos + ckey_size])
            pos += ckey_size + 16
        self._encoding = (raw, pos, ce_page_kb * 1024, firsts, ckey_size, ekey_size)
        self._enc_pages = {}

    def _enc_page(self, i):
        page = self._enc_pages.get(i)
        if page is None:
            raw, base, psize, _, cks, eks = self._encoding
            page = {}
            pos, end = base + i * psize, base + (i + 1) * psize
            while pos + 6 + cks <= end:
                n = raw[pos]
                if n == 0:
                    break
                ckey = raw[pos + 6:pos + 6 + cks]
                page[ckey] = raw[pos + 6 + cks:pos + 6 + cks + eks]
                pos += 6 + cks + eks * n
            self._enc_pages[i] = page
        return page

    def ekey_for(self, ckey):
        if self._encoding is None:
            self._load_encoding()
        firsts = self._encoding[3]
        i = bisect.bisect_right(firsts, ckey) - 1
        if i < 0:
            raise KeyError(f'ckey {ckey.hex()} not in encoding')
        ekey = self._enc_page(i).get(ckey)
        if ekey is None:
            raise KeyError(f'ckey {ckey.hex()} not in encoding')
        return ekey

    def read_ckey(self, ckey):
        return self.read_ekey(self.ekey_for(ckey))

    # --- root: fdid -> ckey ---
    def root_ckeys(self, wanted=None):
        """{fdid: ckey} for enUS/all-locale, non-low-violence entries (restricted to `wanted`)."""
        raw = self.read_ckey(bytes.fromhex(self.config['root'][0]))
        wanted = set(wanted) if wanted is not None else None
        out = {}
        pos = 0
        version = 0
        if raw[:4] == b'TSFM':
            a, b = struct.unpack('<II', raw[4:12])
            if a == 0x18 and b in (1, 2):
                version = b
                total, named = struct.unpack('<II', raw[12:20])
                pos = a
            else:
                total, named = a, b
                pos = 12
            allow_unnamed = total != named
        else:
            raise ValueError('legacy root format not supported')
        n_raw = len(raw)
        while pos < n_raw:
            count = struct.unpack('<I', raw[pos:pos + 4])[0]
            if version == 2:
                locale, f1, f2 = struct.unpack('<III', raw[pos + 4:pos + 16])
                content = f1 | f2 | (raw[pos + 16] << 17)
                pos += 17
            else:
                content, locale = struct.unpack('<II', raw[pos + 4:pos + 12])
                pos += 12
            deltas = struct.unpack(f'<{count}i', raw[pos:pos + 4 * count])
            pos += 4 * count
            ck_base = pos
            pos += 16 * count
            if not (allow_unnamed and content & CF_NO_NAME_HASH):
                pos += 8 * count
            if not (locale & LOCALE_ENUS) or content & CF_LOW_VIOLENCE:
                continue
            fdid = -1
            for i, d in enumerate(deltas):
                fdid += 1 + d
                if (wanted is None or fdid in wanted) and fdid not in out:
                    out[fdid] = raw[ck_base + 16 * i:ck_base + 16 * i + 16]
        return out

    def read_fdid(self, fdid):
        ck = self.root_ckeys([fdid]).get(fdid)
        if ck is None:
            raise KeyError(f'fileDataID {fdid} not in root')
        return self.read_ckey(ck)

    def read_many(self, fdids):
        """Yield (fdid, bytes or Exception) for each fdid, sharing one root/encoding pass."""
        roots = self.root_ckeys(fdids)
        for fdid in fdids:
            ck = roots.get(fdid)
            if ck is None:
                yield fdid, KeyError('not in root')
                continue
            try:
                yield fdid, self.read_ckey(ck)
            except (KeyError, ValueError, EncryptedError, zlib.error) as e:
                yield fdid, e


def main(argv):
    st = Storage()
    if not argv or argv[0] == 'info':
        print(f'build {st.version}  key {st.build_key}')
        print(f"root ckey {st.config['root'][0]}  encoding ekey {st.config['encoding'][1]}")
        return
    if argv[0] == 'get':
        data = st.read_fdid(int(argv[1]))
        out = argv[2] if len(argv) > 2 else f'{argv[1]}.bin'
        open(out, 'wb').write(data)
        print(f'{out}: {len(data)} bytes')
        return
    print(__doc__)


if __name__ == '__main__':
    main(sys.argv[1:])
