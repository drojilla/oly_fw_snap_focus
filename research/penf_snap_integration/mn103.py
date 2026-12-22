"""Small MN10300 instruction emitter for a single isolated GNU simulator call.

d0 and d1 are scratch. a0 points to state and a1 to a read-only event.
Offsets come from dataclass order. Only forward labels are permitted.
"""

from dataclasses import fields
from struct import pack, pack_into

from protocol import Event, State, UINT_MAX

# cmp d1,d0. Unsigned branch opcodes are inverted to skip a three-byte
# PC-relative jump. This also handles destinations beyond a short branch.
INVERSE = {"==": 0xC9, "!=": 0xC8, "<": 0xC6, ">=": 0xC4, ">": 0xC7, "<=": 0xC5}
OFFSETS = {f"{base}.{item.name}": (reg, 4 * index)
           for reg, (base, cls) in enumerate((("s", State), ("e", Event)))
           for index, item in enumerate(fields(cls))}


class Program:
    def __init__(self):
        self.code = bytearray()
        self.labels = {}
        self.jumps = []

    def label(self, name):
        if name in self.labels:
            raise ValueError(f"Duplicate label {name}")
        self.labels[name] = len(self.code)

    def jump(self, name):
        self.jumps.append((len(self.code), name))
        self.code.extend(b"\xcc\0\0")

    def load(self, value, reg):
        if reg not in (0, 1):
            raise ValueError("Expected scratch register")
        if isinstance(value, int):
            if not 0 <= value <= UINT_MAX:
                raise ValueError("Immediate outside word range")
            if value <= 127:
                self.code.extend((0x80 + reg * 5, value))
            else:
                self.code.extend((0xFC, 0xCC + reg))
                self.code.extend(pack("<I", value))
        else:
            base, offset = OFFSETS[value]
            if offset > 127:
                raise ValueError("Field outside signed byte range")
            self.code.extend((0xF8, 4 * reg + base, offset))

    def store(self, destination):
        base, offset = OFFSETS[destination]
        if base != 0 or offset > 127:
            raise ValueError("Expected writable state field")
        self.code.extend((0xF8, 0x10, offset))

    def set(self, destination, value):
        self.load(value, 0)
        self.store(destination)

    def clear(self, *destinations):
        self.load(0, 0)
        for destination in destinations:
            self.store(destination)

    def add(self, destination, left, right):
        self.load(left, 0)
        self.load(right, 1)
        self.code.append(0xE4)  # add d1,d0. Do not consume carry from the previous comparison.
        self.store(destination)

    def branch(self, left, operator, right, destination):
        self.load(left, 0)
        self.load(right, 1)
        self.code.extend((0xA4, INVERSE[operator], 5))
        self.jump(destination)

    def require_available(self):
        """d1 holds the bit for the matched distance. Test the mount snapshot."""
        self.load("s.available", 0)
        self.code.extend((0xF2, 0x04, 0xC9, 5))  # and d1,d0; bne past rejection
        self.jump("unavailable")

    def sum_below(self, left, right, threshold, destination):
        self.load(left, 0)
        self.load(right, 1)
        self.code.append(0xE4)
        self.load(threshold, 1)
        self.code.extend((0xA4, INVERSE["<"], 5))
        self.jump(destination)

    def finish(self):
        for pc, name in self.jumps:
            distance = self.labels[name] - pc
            if not 3 <= distance <= 32767:
                raise ValueError(f"Expected bounded forward jump to {name}")
            pack_into("<h", self.code, pc + 1, distance)
        # Expose the result in d0 as well as RAM, then RET [],4.
        self.load("s.status", 0)
        self.code.extend(b"\xdf\0\4")
        return bytes(self.code)
