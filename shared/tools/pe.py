"""Read the resources of a Windows PE file (a .dll or .msstyles): {(type, name): bytes}.

Used for luna.msstyles (XP-Luna) and user32.dll (XP-Pointers)."""
import struct


class PE:
    def __init__(self, path):
        self.data = open(path, "rb").read()
        d = self.data
        assert d[:2] == b"MZ", "not a PE file"
        pe = struct.unpack_from("<I", d, 0x3C)[0]
        assert d[pe:pe + 4] == b"PE\0\0", "not a PE file"
        nsec, = struct.unpack_from("<H", d, pe + 6)
        opt_size, = struct.unpack_from("<H", d, pe + 20)
        opt = pe + 24
        magic, = struct.unpack_from("<H", d, opt)
        dirs = opt + (96 if magic == 0x10B else 112)
        self.res_rva, _ = struct.unpack_from("<II", d, dirs + 2 * 8)
        self.sections = []
        for i in range(nsec):
            s = opt + opt_size + 40 * i
            vsize, va, rawsize, rawptr = struct.unpack_from("<IIII", d, s + 8)
            self.sections.append((va, max(vsize, rawsize), rawptr))
        self.res_off = self.offset(self.res_rva)

    def offset(self, rva):
        for va, size, raw in self.sections:
            if va <= rva < va + size:
                return rva - va + raw
        raise ValueError(f"rva {rva:#x} not in any section")

    def _name(self, entry_name):
        if entry_name & 0x80000000:
            o = self.res_off + (entry_name & 0x7FFFFFFF)
            n, = struct.unpack_from("<H", self.data, o)
            return self.data[o + 2:o + 2 + 2 * n].decode("utf-16-le")
        return entry_name

    def _dir(self, off):
        named, ids = struct.unpack_from("<HH", self.data, self.res_off + off + 12)
        for i in range(named + ids):
            name, target = struct.unpack_from("<II", self.data, self.res_off + off + 16 + 8 * i)
            yield self._name(name), target

    def resources(self):
        """{(type, name): bytes} for the first language of every resource."""
        out = {}
        for rtype, t in self._dir(0):
            for rname, n in self._dir(t & 0x7FFFFFFF):
                lang_target = next(self._dir(n & 0x7FFFFFFF))[1] if n & 0x80000000 else n
                rva, size = struct.unpack_from("<II", self.data, self.res_off + lang_target)
                o = self.offset(rva)
                out[(rtype, rname)] = self.data[o:o + size]
        return out
