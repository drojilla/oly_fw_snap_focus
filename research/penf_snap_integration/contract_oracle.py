"""C1-C5, PEN-F 3101 host experiment. No firmware or adapter dependencies.

The fixture starts in photo mode with a cleared synthetic lens. Both shutter
stages preserve focus. Dials have explicit edges and turn one step on down.
Only accepted edges advance the input clock. A fresh down replaces a lost
hold. Closing setup retires even the closing key (literal C5).
"""

LIMIT = 0xffffffff
DISTANCES = (1000, 1500, 2000, 2500, 3500, 5000, None)
ARROWS = ("UP", "DOWN", "LEFT", "RIGHT")
SETUP = (*ARROWS, "OK", "MENU", "MAIN", "SUB")
FN = ("FN1", "FN2")
KEYS = (*SETUP, *FN, "HALF", "FULL", "AEL", "AFL")


def valid(value):
    return type(value) is int and 1 <= value <= LIMIT


class Contract:
    def __init__(self, state="off", assigned=True, clock=0):
        self.state, self.assigned, self.clock = state, assigned, clock
        self.preset, self.draft = 2, None
        self.cleared, self.notice, self.needs_witness = True, False, False
        self.live = {}  # key -> (down sequence, Snap owns press)

    def setup(self):
        self.live.clear()
        self.draft = [self.state != "off", self.preset, self.assigned]
        self.row = 0

    def close(self):
        self.live.clear()
        self.draft = None

    def sleep(self):
        self.close()
        self.state, self.cleared, self.notice = "off", False, False

    def manual_clear(self, sequence):
        if valid(sequence) and sequence > self.clock:
            self.clock, self.cleared = sequence, not self.needs_witness

    def withdraw(self, *, anomaly):
        self.notice |= self.state != "off"
        self.state, self.cleared = "off", False
        if self.draft is not None:
            self.close()
        elif anomaly:
            self.live = {k: (n, False) for k, (n, _) in self.live.items()}

    def select(self, enabled):
        self.notice = enabled and not self.cleared
        self.state = "pending" if enabled and not self.notice else "off"

    def edit(self, key):
        step = -1 if key in ("UP", "LEFT") else 1
        if key in ("OK", "MENU"):
            if key == "OK":
                previous = self.preset
                enabled, self.preset, self.assigned = self.draft
                if not enabled or self.state == "off" or previous != self.preset:
                    self.select(enabled)
            self.close()
        elif key in ("UP", "DOWN"):
            self.row = (self.row + step) % 3
        elif self.row == 1:
            self.draft[1] = (self.draft[1] + step) % len(DISTANCES)
        else:
            self.draft[self.row] = not self.draft[self.row]

    def edge(self, key, kind, sequence, generation):
        """Return True only for an edge consumed by Snap."""
        down = kind == "down"
        held, owner = self.live.get(key, (None, False))
        if kind == "up":
            self.live.pop(key, None)
        if (not valid(sequence) or sequence <= self.clock or not valid(generation)
                or generation != (sequence if down else held)):
            self.needs_witness |= key == "AFL"
            self.withdraw(anomaly=True)
            return False

        self.clock = sequence
        if not down:
            return owner

        editing = self.draft is not None
        active = self.state != "off"
        # R2 makes a second lock down before release ambiguous. Stock can
        # engage AFL even when the first down was successfully suppressed.
        owner = (key in SETUP if editing else
                 (key in FN and self.assigned) or (key == "AFL" and active and held is None))
        self.live[key] = (sequence, owner)
        if key == "AFL" and not owner:
            # Release alone cannot prove focus reconciliation.
            self.needs_witness = True
            self.withdraw(anomaly=False)
        elif editing and owner:
            self.edit(key)
        elif owner and key == "FN1":
            self.select(not active and not self.notice)
        elif owner and key == "FN2":
            self.preset = (self.preset + 1) % len(DISTANCES)
            if active:
                self.select(True)
        return owner
