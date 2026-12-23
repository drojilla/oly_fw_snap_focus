"""C1-C5, PEN-F 3101 host experiment. No firmware or adapter dependencies.

The fixture starts in photo mode with a cleared synthetic lens. Both shutter
stages preserve focus. Dials have explicit edges and turn one step on down.
Only complete inputs advance the clock. Setup changes the draft, while
live presses retain their owners until up, sleep or an input fault.
"""

LIMIT = 0xffffffff
DISTANCES = (300, 500, 1000, 2000, 3000, 5000, None)
ARROWS = ("UP", "DOWN", "LEFT", "RIGHT")
SETUP = (*ARROWS, "OK", "MENU", "MAIN", "SUB")
FN = ("FN1", "FN2")
KEYS = (*SETUP, *FN, "HALF", "FULL", "AEL", "AFL", "MOVIE")
FOCUS = ("afl", "mixed", "split", "unknown")
EXPOSURE = ("ael", "toggle", "mixed", "split", "unknown")
LOCKS = {"AEL": "ael", "AFL": "afl", "FN3": "toggle", "CUSTOM5": "toggle"}


def valid(value):
    return type(value) is int and 1 <= value <= LIMIT


class Contract:
    def __init__(self, state="off", assigned=True, clock=0):
        self.state, self.assigned, self.clock = state, assigned, clock
        self.available = DISTANCES
        self.reason = None
        self.source = "BIN"
        self.levels = 0  # Initial fixture has already observed drained Off.
        self.saved = None
        self.strip_mode = False
        self.picker = None
        self.preset, self.draft = DISTANCES.index(2000), None
        self.cleared, self.notice, self.needs_witness = True, False, False
        self.fault, self.photo, self.mounted = False, True, True
        self.live = {}  # key -> (down sequence, Snap owns press, service)
        self.movie = None
        self.rec_generation = None
        self.warnings = set()
        self.stock_photo = set()  # Live presses eligible for R4 cleanup.
        self.level, self.hold = False, None  # R3. One AEL level and one release owner.
        self.ael_calls = ()

    def setup(self):
        if self.fault or not self.photo or self.draft is not None:
            return
        self.draft = [self.state != "off", self.preset, self.assigned]
        self.row = 0

    def close(self):
        self.picker = self.draft = None

    def distance_menu(self):
        if self.photo and not self.fault and not self.draft:
            self.picker = ("menu", self.preset)

    def choose(self, key):
        kind, highlight = self.picker
        if key in ("OK", "MENU"):
            self.picker = None
            if key == "MENU" or kind == "strip":
                return
        else:
            step = -1 if key in ("LEFT", "UP") else 1
            for index in range(highlight + step, -1 if step < 0 else len(DISTANCES), step):
                if kind == "menu" or DISTANCES[index] in self.available:
                    highlight = index
                    break
            else:
                return
            self.picker = (kind, highlight)
            if kind == "menu":
                return
        if DISTANCES[highlight] not in self.available:
            self.close()
            self.reason = None
            self.state, self.notice = "off", True
        elif self.preset != highlight:
            self.preset, self.saved = highlight, None
            if self.state != "off":
                self.select(True)

    def safety(self, sequence, levels, message, phase=None, generation=None):
        self.ael_calls = ()  # A sample cannot repeat the previous edge's lock service.
        ordered = (valid(sequence) and sequence > self.clock and phase is None and
                   (generation is None or valid(generation) and generation == sequence))
        work = message not in (0, 1, 69)
        hazard = not ordered or not self.mounted or not self.photo or levels == 12 or work
        if ordered:
            self.clock = sequence
        if hazard:
            self.level = self.hold = None
            if work or self.state != "off":
                self.needs_witness = True
        if hazard or message or levels != self.levels:
            self.levels = 12 if hazard or message == 69 else levels
            active = self.state != "off"
            self.withdraw(anomaly=not ordered)
            if self.levels == 12:
                self.reason = None
            elif active:
                self.select(True)
            elif self.reason in ("touch_shutter", "focus_bracketing"):
                # The last restriction can disappear without a button edge.
                if levels in (0, 3):
                    self.reason, self.notice = None, False
                else:
                    self.reason = "focus_bracketing" if levels in (6, 9) else "touch_shutter"
        return False

    def return_to_photo(self):
        self.close()
        self.photo = True

    def restart(self):
        if self.saved is None:
            self.saved = self.preset
        self.sleep()
        self.preset, self.assigned = DISTANCES.index(2000), False
        self.return_to_photo()

    def lens_change(self, mounted, available=DISTANCES, *, sd=()):
        """Only an interrupted live selection leaves a new ordinary notice."""
        self.close()
        self.reason = None
        # A damaged record (None) vetoes BIN. A valid empty set permits it.
        self.available = (sd or available) if mounted and sd is not None else ()
        self.source = ("SD" if sd else "BIN") if self.available else None
        self.notice = self.fault or self.state != "off"
        self.levels = 12
        if self.saved is not None and DISTANCES[self.saved] in self.available:
            self.preset, self.saved = self.saved, None
        self.state, self.cleared, self.mounted = "off", False, mounted

    def sleep(self):
        self.close()
        self.live.clear()
        self.rec_generation = None
        self.stock_photo.clear()
        self.warnings.clear()
        self.level, self.hold = False, None
        self.state, self.cleared, self.photo = "off", False, False
        self.mounted = False
        self.levels = 12
        self.source = self.reason = None
        self.available = ()
        self.notice = self.fault

    def manual_switch(self, sequence, engaged):
        if not valid(sequence) or sequence <= self.clock:
            self.withdraw(anomaly=True)
            return
        self.clock = sequence
        if not self.mounted:
            return
        if engaged:
            self.withdraw(anomaly=False)
            return
        self.cleared = self.photo and not self.needs_witness and self.levels != 12
        if self.fault and self.cleared:
            self.fault = self.notice = False

    def withdraw(self, *, anomaly):
        self.notice |= anomaly or self.state != "off"
        self.state, self.cleared = "off", False
        self.close()
        if anomaly:
            self.reason = None
            if self.hold is not None:
                self.level = self.hold = None
            self.fault = True
            self.live.clear()
            self.stock_photo.clear()

    def clock_failure(self):
        # A controller rollback retires the request, preserving the switch level
        # and the owners of live presses on the independent input clock.
        if self.state != "off":
            self.close()
            self.state, self.notice = "off", True

    def select(self, enabled):
        self.notice = enabled and (not self.cleared or DISTANCES[self.preset] not in self.available
                                   or self.levels not in (0, 3))
        self.reason = None
        if enabled and self.mounted and self.levels != 12 and not self.needs_witness:
            if not self.available:
                self.reason = "unsupported"
            elif self.levels in (1, 2, 4, 5, 7, 8, 10, 11):
                self.reason = "touch_shutter"
            elif self.levels in (6, 9):
                self.reason = "focus_bracketing"
        self.state = "pending" if enabled and not self.notice else "off"

    def stock_focus(self, key):
        self.warnings.add(key)
        self.needs_witness = True
        self.reason = None  # A competing focus job supersedes a visible refusal.
        self.withdraw(anomaly=False)

    def bind(self, action, key="GRIP"):
        """A default REC indication leaves no live shortcut to reassign."""
        assert key not in self.live
        if key == "MOVIE":
            self.movie = action
        if action in FOCUS and self.state != "off":
            self.stock_focus(key)

    def reconcile(self):
        # R4 separates a matching stock up, the witness and fresh MF clearance.
        if not self.warnings and self.levels != 12:
            self.needs_witness = False

    def exposure(self, key, action, active):
        """R1–R3. Predict a successful photo request, or block an unsafe toggle."""
        if action in ("ael", "split"):
            self.level, self.hold = True, key
            self.ael_calls = ("AEL1",)
        elif action == "toggle":
            # The getter may not reflect an outstanding hold yet.
            if self.hold is not None or self.level is None:
                if active:
                    self.needs_witness = True
                    self.withdraw(anomaly=False)
                    return True
                self.level = self.hold = None
            else:
                self.level = not self.level
                self.ael_calls = ("AEL1" if self.level else "AEL0",)
        elif action == "unknown" or (action == "mixed" and not active):
            self.level = self.hold = None
        return False

    def edit(self, key):
        step = -1 if key in ("UP", "LEFT") else 1
        if key in ("OK", "MENU"):
            if key == "OK":
                previous = self.preset
                enabled, proposed, assigned = self.draft
                if DISTANCES[proposed] not in self.available:
                    if proposed == previous:
                        self.assigned = assigned
                    self.close()
                    self.state, self.notice, self.reason = "off", enabled or proposed != previous, None
                    return
                self.assigned = assigned
                if proposed != previous:
                    self.preset, self.saved = proposed, None
                if not enabled or self.state == "off" or previous != self.preset:
                    self.select(enabled)
            self.close()
        elif key in ("UP", "DOWN"):
            self.row = (self.row + step) % 3
        elif self.row == 1:
            self.draft[1] = (self.draft[1] + step) % len(DISTANCES)
        else:
            self.draft[self.row] = not self.draft[self.row]

    def edge(self, key, kind, sequence, generation, caller=None):
        """Return True only for an edge consumed by Snap."""
        self.ael_calls = ()
        ordered = valid(sequence) and sequence > self.clock
        held, owner, service = self.live.get(key, (None, False, None))
        action = LOCKS.get(key, caller)
        if key == "MOVIE":
            if kind is None:
                kind = "down"
            # A caller lookup is authoritative only without a registered assignment.
            action = self.movie if self.movie is not None else caller
            if kind == "down":
                self.rec_generation = None
            elif (kind in ("repeat", "long", "up") and valid(generation)
                  and generation == self.rec_generation):
                # This stock edge predates any new shortcut assignment.
                action = None
            if action is None and kind == "down":
                # The mode warning survives a C1 fault on a recognizable down.
                self.close()
                self.state, self.cleared, self.photo = "off", False, False
                self.levels = 12
                self.notice = self.fault
                self.reason = None
            if action is None and held is None:
                # REC never requires a generation or a release.
                if ordered and kind in ("down", "repeat", "long", "up"):
                    self.clock = sequence
                    if kind == "down" and valid(generation):
                        self.rec_generation = generation
                else:
                    self.withdraw(anomaly=True)
                return False
        down = kind == "down"
        if (not ordered or not valid(generation)
                or kind not in ("down", "repeat", "long", "up")
                or (down and held is not None)
                or generation != (sequence if down else held)):
            # C4 must account for the service that might reach stock.
            risk = service if action is None else action
            if risk in EXPOSURE:
                self.level = self.hold = None
            if down and risk in FOCUS:
                self.stock_focus(key)
            self.withdraw(anomaly=True)
            return False

        self.clock = sequence
        if not down:
            if kind == "up":
                del self.live[key]
                if self.hold == key:
                    self.level, self.hold = False, None
                    self.ael_calls = ("AEL0",)
                if key in self.stock_photo:
                    self.stock_photo.remove(key)
                    self.warnings.discard(key)
            return owner

        if key in ("HALF", "FULL", "FN1") and self.picker and self.picker[0] == "strip":
            self.picker = None
        if self.picker and key in (*ARROWS, "MAIN", "OK", "MENU"):
            self.live[key] = (sequence, True, None)
            self.choose(key)
            return True
        editing = self.draft is not None or (self.picker is not None and self.picker[0] == "menu")
        active = self.state != "off"
        focus = action in FOCUS
        shortcut = key in FN and self.assigned and self.photo and not self.fault
        known = action != "unknown"
        if editing or not self.photo:
            # No qualified photo service or release in this context.
            if action in EXPOSURE:
                self.level = self.hold = None
            owner = self.draft is not None and key in SETUP
        else:
            blocked = self.exposure(key, action, active)
            owner = shortcut or blocked or (active and (action == "denied" or (focus and known)))
        self.live[key] = (sequence, owner, action)
        if focus and not owner and self.photo:
            if known and not editing:
                self.stock_photo.add(key)
            self.stock_focus(key)
        elif editing and owner:
            self.edit(key)
        elif owner and key == "FN1":
            self.select(not active and not self.notice)
        elif owner and key == "FN2" and self.strip_mode:
            self.picker = ("strip", self.preset) if active and not self.picker else None
        elif owner and key == "FN2":
            for offset in range(1, len(DISTANCES)):
                index = (self.preset + offset) % len(DISTANCES)
                if DISTANCES[index] in self.available:
                    self.preset, self.saved = index, None
                    if active:
                        self.select(True)
                    break
        return owner
