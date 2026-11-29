#!/usr/bin/env python3
"""Export WoW Forever icons as PNGs (for the Stream Deck, etc.), straight from the local install.

    tools/icons.py macro [--out DIR] [--size N] [--crop] [--force]
        every icon the in-game macro icon picker offers (the list ClaudeSnapshot records once
        per client build from GetMacroIcons & co.; needs one /snap with the current addon)
    tools/icons.py search <text>           # icon names matching text ([macro] = in the picker)
    tools/icons.py get <what> [...] [--out DIR] [--size N] [--crop]
        <what> = icon name (ability_hunter_aimedshot), fileDataID, spell:<id|name>, item:<id|name>

Defaults: native size (almost all 64x64), full icon including the baked-in border, PNG with
alpha, named after the icon file (lowercase), into OUT_DIR below. Existing files are skipped
unless --force. --size 144 upscales (Lanczos); --crop trims the border (7% a side), which looks
cleaner on a Stream Deck key. An index.csv (fileDataID, name, which picker lists) is written
next to the macro export.

Sources: pixels from the local CASC storage (tools/casc.py, same build as the client);
icon names from Forever's ManifestInterfaceData DB2, spell/item -> icon from SpellName,
SpellMisc and Item DB2s (wago.tools CSVs for the installed build, cached in data/wago/<build>/).
"""
import argparse
import csv
import io
import os
import sqlite3
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import boats  # noqa: E402  (wago.tools DB2 CSV cache)
import casc  # noqa: E402
import char  # noqa: E402

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
OUT_DIR = (os.path.expanduser('~/Pictures/WoW Forever Icons') if sys.platform == 'darwin'
           else '/mnt/c/Users/jbassin/Pictures/WoW Forever Icons')
CROP = 0.07
LISTS = ('looseSpell', 'spell', 'looseItem', 'item')


def decode_blp(data):
    """BLP -> RGBA image. Pillow 9.5 lacks BLP2 encoding 3 (uncompressed BGRA): decode that here."""
    from PIL import Image
    if data[:4] == b'BLP2' and data[8] == 3:
        w, h = struct.unpack('<II', data[12:20])
        off, size = struct.unpack('<I', data[20:24])[0], struct.unpack('<I', data[84:88])[0]
        return Image.frombuffer('RGBA', (w, h), data[off:off + size], 'raw', 'BGRA', 0, 1)
    return Image.open(io.BytesIO(data)).convert('RGBA')


class Icons:
    def __init__(self):
        self.st = casc.Storage()
        self.build = self.st.version
        self.names = {}    # fdid -> lowercase stem
        self.by_name = {}  # lowercase stem -> fdid
        for r in boats.table(self.build, 'ManifestInterfaceData'):
            if r['FilePath'].lower() == 'interface\\icons\\':
                stem = os.path.splitext(r['FileName'])[0].strip().lower()
                fdid = int(r['ID'])
                self.names[fdid] = stem
                self.by_name.setdefault(stem, fdid)

    def name(self, fdid):
        return self.names.get(fdid, f'fdid_{fdid}')

    # --- what the macro picker offers ---
    def macro_lists(self):
        data, _ = char.load()
        mi = data.get('_macroIcons')
        if not mi:
            sys.exit('No macro icon list in the snapshot yet: type /snap in game (needs the current '
                     'ClaudeSnapshot; run tools/install-addon.sh first if you have not).')
        built = data.get('_macroIconsBuild')
        if built and str(built) != self.build.split('.')[-1]:
            print(f'note: list captured on client build {built}, local files are {self.build}', file=sys.stderr)
        out = {}
        for key in LISTS:
            vals = mi.get(key) or []
            if isinstance(vals, dict):
                vals = [vals[k] for k in sorted(vals)]
            ids = []
            for v in vals:
                if isinstance(v, (int, float)) or (isinstance(v, str) and v.isdigit()):
                    ids.append(int(v))
                else:
                    stem = os.path.splitext(str(v).replace('/', '\\').split('\\')[-1])[0].lower()
                    if stem in self.by_name:
                        ids.append(self.by_name[stem])
                    else:
                        print(f'note: picker entry {v!r} is not in the icon manifest', file=sys.stderr)
            out[key] = ids
        return out

    # --- resolve get targets ---
    def resolve(self, what):
        w = what.strip()
        if w.isdigit():
            return [int(w)]
        kind, _, arg = w.partition(':')
        if kind.lower() == 'spell' and arg:
            return self._spell_icons(arg)
        if kind.lower() == 'item' and arg:
            return self._item_icons(arg)
        stem = os.path.splitext(w)[0].lower()
        if stem in self.by_name:
            return [self.by_name[stem]]
        sys.exit(f'{what!r}: no icon by that name (try: tools/icons.py search {stem})')

    def _spell_icons(self, arg):
        if arg.isdigit():
            ids = {int(arg)}
        else:
            ids = {int(r['ID']) for r in boats.table(self.build, 'SpellName')
                   if r['Name_lang'].lower() == arg.lower()}
            if not ids:
                sys.exit(f'no spell named {arg!r} in SpellName')
        icons = []
        for r in boats.table(self.build, 'SpellMisc'):
            if int(r['SpellID']) in ids:
                f = int(r['SpellIconFileDataID'] or 0)
                if f and f not in icons:
                    icons.append(f)
        if not icons:
            sys.exit(f'spell {arg!r}: no icon in SpellMisc')
        return icons

    def _item_icons(self, arg):
        if arg.isdigit():
            ids = {int(arg)}
        else:
            con = sqlite3.connect(os.path.join(ROOT, 'data', 'wow.sqlite'))
            ids = {r[0] for r in con.execute('SELECT id FROM items WHERE name = ? COLLATE NOCASE', (arg,))}
            if not ids:
                sys.exit(f'no item named {arg!r} in data/wow.sqlite (use the item ID)')
        icons = [int(r['IconFileDataID']) for r in boats.table(self.build, 'Item')
                 if int(r['ID']) in ids and int(r['IconFileDataID'] or 0)]
        if not icons:
            sys.exit(f'item {arg!r}: no icon in Item DB2')
        return sorted(set(icons))

    # --- export ---
    def export(self, fdids, out, size=None, crop=False, force=False):
        from PIL import Image
        os.makedirs(out, exist_ok=True)
        used, todo, skipped = {}, [], 0
        for f in fdids:
            stem = self.name(f)
            if used.get(stem, f) != f:
                stem = f'{stem}_{f}'
            used[stem] = f
            path = os.path.join(out, stem + '.png')
            if not force and os.path.exists(path):
                skipped += 1
                continue
            todo.append((f, path))
        paths = dict(todo)
        written, failed = 0, []
        for n, (f, data) in enumerate(self.st.read_many([f for f, _ in todo]), 1):
            if isinstance(data, Exception):
                failed.append((f, repr(data)))
                continue
            try:
                im = decode_blp(data)
                if crop:
                    w, h = im.size
                    im = im.crop((round(w * CROP), round(h * CROP), round(w * (1 - CROP)), round(h * (1 - CROP))))
                if size:
                    im = im.resize((size, size), Image.LANCZOS)
                im.save(paths[f])
                written += 1
            except Exception as e:  # noqa: BLE001  (bad/unsupported BLP: report, keep going)
                failed.append((f, repr(e)))
            if n % 2000 == 0:
                print(f'  {n}/{len(todo)}', file=sys.stderr)
        return used, written, skipped, failed


def report(out, written, skipped, failed, names):
    print(f'{written} written, {skipped} already there, {len(failed)} failed -> {out}')
    for f, err in failed[:20]:
        print(f'  FAILED {f} {names(f)}: {err}')
    if len(failed) > 20:
        print(f'  ... {len(failed) - 20} more')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('cmd', choices=['macro', 'search', 'get'])
    ap.add_argument('args', nargs='*')
    ap.add_argument('--out')
    ap.add_argument('--size', type=int)
    ap.add_argument('--crop', action='store_true')
    ap.add_argument('--force', action='store_true')
    a = ap.parse_args()
    ic = Icons()

    if a.cmd == 'search':
        text = ' '.join(a.args).lower().replace(' ', '_')
        try:
            in_picker = {f for ids in ic.macro_lists().values() for f in ids}
        except SystemExit:
            in_picker = None
        hits = sorted((s, f) for f, s in ic.names.items() if text in s)
        for s, f in hits:
            tag = '' if in_picker is None else ('  [macro]' if f in in_picker else '')
            print(f'{f:>9}  {s}{tag}')
        print(f'{len(hits)} match(es)' + ('' if in_picker is not None else ' (no macro list captured yet)'))
        return

    if a.cmd == 'get':
        if not a.args:
            sys.exit('get needs at least one icon name, fileDataID, spell:<x> or item:<x>')
        fdids = []
        for w in a.args:
            for f in ic.resolve(w):
                if f not in fdids:
                    fdids.append(f)
        out = a.out or OUT_DIR
        used, written, skipped, failed = ic.export(fdids, out, a.size, a.crop, a.force)
        for stem in used:
            print(f'  {stem}.png')
        report(out, written, skipped, failed, ic.name)
        return

    # macro
    lists = ic.macro_lists()
    order, member = [], {}
    for key in LISTS:
        for f in lists[key]:
            if f not in member:
                order.append(f)
                member[f] = []
            if key not in member[f]:
                member[f].append(key)
    out = a.out or os.path.join(OUT_DIR, 'macro')
    print(f'{len(order)} unique icons in the macro picker '
          f'({", ".join(f"{k} {len(lists[k])}" for k in LISTS)}); exporting to {out}', file=sys.stderr)
    used, written, skipped, failed = ic.export(order, out, a.size, a.crop, a.force)
    with open(os.path.join(out, 'index.csv'), 'w', newline='', encoding='utf-8') as fh:
        w = csv.writer(fh)
        w.writerow(['fileDataID', 'file', 'lists'])
        bad = {f for f, _ in failed}
        for stem, f in used.items():
            if f not in bad:
                w.writerow([f, stem + '.png', ' '.join(member[f])])
    report(out, written, skipped, failed, ic.name)


if __name__ == '__main__':
    main()
