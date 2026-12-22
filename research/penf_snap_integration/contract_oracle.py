"""C1-C5, PEN-F 3101 host experiment. No firmware or adapter dependencies.

The fixture starts in photo mode with a cleared synthetic lens. Both shutter
stages preserve focus. Dials have explicit edges and turn one step on down.
Only complete inputs advance the clock. Setup changes the draft, while
live presses retain their owners until up, sleep or an input fault.
"""

LIMIT = 0xffffffff
DISTANCES = (1000, 1500, 2000, 2500, 3500, 5000, None)
ARROWS = ("UP", "DOWN", "LEFT", "RIGHT")
SETUP = (*ARROWS, "OK", "MENU", "MAIN", "SUB")
FN = ("FN1", "FN2")
KEYS = (*SETUP, *FN, "HALF", "FULL", "AEL", "AFL", "MOVIE")


def valid(value):
    return type(value) is int and 1 <= value <= LIMIT


class Contract:
    def __init__(self, state="off", assigned=True, clock=0):
        self.state, self.assigned, self.clock = state, assigned, clock
        self.preset, self.draft = 2, None
        self.cleared, self.notice, self.needs_witness = True, False, False
        self.fault, self.photo = False, True
        self.live = {}  # key -> (down sequence, Snap owns press)

    def setup(self):
        if self.fault or not self.photo or self.draft is not None:
            return
        self.draft = [self.state != "off", self.preset, self.assigned]
        self.row = 0

    def close(self):
        self.draft = None

    def sleep(self):
        self.close()
        self.live.clear()
        self.state, self.cleared, self.photo = "off", False, False
        self.notice = self.fault

    def manual_clear(self, sequence):
        if not valid(sequence) or sequence <= self.clock:
            self.withdraw(anomaly=True)
            return
        self.clock = sequence
        self.cleared = self.photo and not self.needs_witness
        if self.fault and self.cleared:
            self.fault = self.notice = False

    def withdraw(self, *, anomaly):
        self.notice |= anomaly or self.state != "off"
        self.state, self.cleared = "off", False
        self.close()
        if anomaly:
            self.fault = True
            self.live.clear()

    def select(self, enabled):
        self.notice = enabled and not self.cleared
        self.state = "pending" if enabled and not self.notice else "off"

    def bind(self, action):
        """Change an idle stock key. Only the new focus risk matters here."""
        if self.state != "off" and action in ("afl", "mixed", "split", "unknown"):
            self.needs_witness = True
            self.withdraw(anomaly=False)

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
        if (not valid(sequence) or sequence <= self.clock or not valid(generation)
                or kind not in ("down", "repeat", "long", "up")
                or (down and held is not None)
                or generation != (sequence if down else held)):
            self.needs_witness |= key == "AFL" and down
            self.withdraw(anomaly=True)
            return False

        self.clock = sequence
        if not down:
            if kind == "up":
                del self.live[key]
            return owner

        editing = self.draft is not None
        active = self.state != "off"
        shortcut = key in FN and self.assigned and self.photo and not self.fault
        owner = key in SETUP if editing else shortcut or (key == "AFL" and active)
        self.live[key] = (sequence, owner)
        if key == "MOVIE":
            # Stock keeps this press and all other presses keep their owners.
            self.close()
            self.state, self.cleared, self.photo = "off", False, False
            self.notice = self.fault
        elif key == "AFL" and not owner:
            # Release alone cannot prove focus reconciliation.
            self.needs_witness = True
            self.withdraw(anomaly=False)
        elif editing and owner:
            self.edit(key)
        elif owner and key == "FN1":
            self.select(not active and not self.notice)
        elif owner and key == "FN2":
            self.preset = (self.preset + 1) % len(DISTANCES)
            self.notice = False
            if active:
                self.select(True)
        return owner
