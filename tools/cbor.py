"""Minimal CBOR decoder (RFC 8949), enough for WoW's C_EncodingUtil.SerializeCBOR output.

Maps whose keys are 1..n integers are returned as dicts (callers normalise as needed).
"""
import struct


class _Dec:
    def __init__(self, b):
        self.b = b
        self.i = 0

    def take(self, n):
        v = self.b[self.i : self.i + n]
        self.i += n
        return v

    def arg(self, info):
        if info < 24:
            return info
        n = {24: 1, 25: 2, 26: 4, 27: 8}.get(info)
        if n is None:
            return None  # indefinite length
        return int.from_bytes(self.take(n), "big")

    def item(self):
        ib = self.b[self.i]
        self.i += 1
        major, info = ib >> 5, ib & 31
        if major == 7:
            if info == 20:
                return False
            if info == 21:
                return True
            if info in (22, 23):
                return None
            if info == 25:
                return _half(self.take(2))
            if info == 26:
                return struct.unpack(">f", self.take(4))[0]
            if info == 27:
                return struct.unpack(">d", self.take(8))[0]
            if info == 31:
                return _BREAK
            return info
        a = self.arg(info)
        if major == 0:
            return a
        if major == 1:
            return -1 - a
        if major in (2, 3):
            if a is None:
                parts = []
                while (p := self.item()) is not _BREAK:
                    parts.append(p)
                raw = b"".join(p if isinstance(p, bytes) else p.encode() for p in parts)
            else:
                raw = self.take(a)
            return raw if major == 2 else raw.decode("utf-8", "replace")
        if major == 4:
            out = []
            if a is None:
                while (v := self.item()) is not _BREAK:
                    out.append(v)
            else:
                out = [self.item() for _ in range(a)]
            return out
        if major == 5:
            out = {}
            if a is None:
                while (k := self.item()) is not _BREAK:
                    out[k] = self.item()
            else:
                for _ in range(a):
                    k = self.item()
                    out[k] = self.item()
            return out
        if major == 6:
            return self.item()  # ignore tags
        raise ValueError(f"bad CBOR major type {major}")


_BREAK = object()


def _half(b):
    h = int.from_bytes(b, "big")
    s, e, f = h >> 15, (h >> 10) & 31, h & 1023
    if e == 0:
        v = f * 2.0**-24
    elif e == 31:
        v = float("inf") if f == 0 else float("nan")
    else:
        v = (1 + f / 1024) * 2.0 ** (e - 15)
    return -v if s else v


def loads(b):
    return _Dec(b).item()


def loads_all(b):
    """Decode a concatenated sequence of CBOR items."""
    d = _Dec(b)
    out = []
    while d.i < len(b):
        out.append(d.item())
    return out
