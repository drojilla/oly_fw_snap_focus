"""Finite alphabets and seeded extensions for the PEN-F 3101 readiness checks."""

from itertools import permutations, product
from random import Random

from calibration_loading.file_cases import BIN_FILES, FAR_FILES, REJECTED_FILES, SD_FILES, SD_ONLY_FILES
from protocol import Event, Op
from readiness.oracle import navigation

SEED = 3101
SETUP = ("attach", "off", "clear", "start")
PATH = ("ack", "stop", "query", "copy", "callback")
QUEUED = (*PATH[:-1], "enqueue", "callback")
BREAKS = ("mode_dial", "bank", "myset", "movie", "playback", "sleep", "lost", "attach", "manual")
# Ordered transport errors and malformed observations. Each starts from
# the same synthetic 2 m calibration with a one-pulse tolerance.
VARIANTS = {
    "clear": (Op.SWITCH, {}), "manual": (Op.SWITCH, dict(value=1)),
    "ack": (Op.ACK, dict(copied=2, echo=400)),
    "nack": (Op.ACK, dict(value=1, copied=2, echo=400)),
    "bad_echo": (Op.ACK, dict(copied=2, echo=399)),
    "short_ack": (Op.ACK, dict(copied=1, echo=400)),
    "stop": (Op.STOP, dict(value=1)), "busy": (Op.STOP, {}),
    "full": (Op.ENQUEUE, dict(value=1)), "error": (Op.CALLBACK, dict(value=1)),
    "missing": (Op.CALLBACK, {}),
    "foreign": (Op.CALLBACK, dict(session=65535)),
    "wrong_attempt": (Op.CALLBACK, dict(attempt=65535)),
    "wrong_query": (Op.CALLBACK, dict(query=65535)),
}
for name, changes in {
        "copy": {}, "short": dict(copied=3), "long": dict(copied=5),
        "zero": dict(copied=0), "upper": dict(upper_count=3), "conflict": dict(reply_pulse=99),
        "high": dict(pulse=101, reply_pulse=101), "low": dict(pulse=99, reply_pulse=99),
        "over": dict(pulse=102, reply_pulse=102), "under": dict(pulse=98, reply_pulse=98),
        "overflow": dict(pulse=65536, reply_pulse=65536)}.items():
    VARIANTS[name] = Op.COPY, dict(copied=4, upper_count=4, pulse=100, reply_pulse=100) | changes


# Numeric expectations independent of the model file. The partial lens is a test fixture.
PULSES = {300: 110, 500: 93, 1000: 104, 2000: 100, 3000: 107, 5000: 101, None: 98}
MOUNTS = {"attach": 127, "sd": 108, "partial": 108, "unknown": 0, "gap": 5, "single": 8}
# None vetoes BIN. Zero leaves BIN eligible, including when a whole file is ignored.
SD_MASKS = {"empty-sd": (127, 0), "filtered-sd": (127, 0),
            "empty-only": (0, 0), "filtered-only": (0, 0), "single-sd": (127, 8),
            "wrong-id-sd": (127, None), "bad-pulse-sd": (127, None), "duplicate-sd": (127, None),
            **dict.fromkeys(REJECTED_FILES, (127, None)), **dict.fromkeys(BIN_FILES, (127, 0)),
            **dict.fromkeys(FAR_FILES, (127, 96)),
            **dict.fromkeys(SD_FILES, (127, 8)), **dict.fromkeys(SD_ONLY_FILES, (0, 0))}
# Literal START expectations at the ABI, independent of host row lookup.
FAR = {5000: (410, 6), None: (414, 5)}
WINDOWS = {1000: (100, 0), 2000: (104, 0), 3000: (110, 2), **FAR}
WINDOW_MOUNTS = ("window-bin", "window-sd")
STEPS = ("left", "right", "cycle")


SAFETY = {
    "off": (0, 0), "touch": (1, 0), "af_frame": (2, 0), "master": (3, 0),
    "undrained": (12, 0), "bracket": (6, 0), "both": (10, 0), "pending_lens": (12, 2), "config": (0, 1),
    "touch57": (12, 57), "touch58": (12, 58), "touch59": (12, 59), "status69": (0, 69),
}


def protection_histories():
    for setting in ("touch", "af_frame", "bracket", "both"):
        for sample in ("off", "master"):
            # A direct non-Fn1 START reaches the ABI even on an empty mount.
            # The setup editor would reject the grey row before that point.
            yield "notice-unsupported", ("unknown", setting, "direct", sample), 2000
            yield "notice-grey", ("gap", setting, "start", sample, "clear", "start"), 2000
        for prefix in (("attach", setting, "start"), SETUP + (setting,), SETUP + PATH + (setting,)):
            for sample in ("off", "master", "config"):
                yield "notice-clear", prefix + (sample, "clear", "start") + PATH, 2000
            yield "notice-no-clearance", prefix + ("off", "start"), 2000
            for other in ("touch", "af_frame", "bracket", "both"):
                yield "notice-change", prefix + (other, "off", "clear", "start") + PATH, 2000
            for hazard in ("pending_lens", "touch57", "touch58", "touch59", "status69", "undrained"):
                yield "notice-hazard", prefix + (hazard, "off", "focus_clear", "clear"), 2000
        yield "notice-sticky", ("unknown", setting, "start", "off", "clear"), 2000
        yield "notice-sticky", ("gap", setting, "setup", "off", "clear"), 2000
    for lens, mm in product(WINDOW_MOUNTS, WINDOWS):
        pulses = ((403, 404, 408, 409, 410, 414, 416, 417, 419, 420) if mm in FAR else
                  (98, 99, 100, 101, 102, 103, 104, 105, 106, 107, 108, 110, 112, 113))
        for pulse in pulses:
            yield "row-window", (lens, "off", "clear", "start", *PATH[:3], f"pulse-{pulse}", "callback"), mm
        retry = "pulse-417" if mm in FAR else "pulse-104"
        yield "row-window", (lens, "off", "clear", "start", "retry", *PATH[:3], retry, "callback"), mm
    for lens, mm in product(SD_MASKS, PULSES):
        yield "sd-qualification", (lens, "off", "clear", "start") + PATH, mm
    for first, lens in (("sd", "empty-sd"), ("sd", "filtered-sd"), ("sd", "duplicate-sd"),
                        ("file-single", "file-overflow"), ("file-single", "file-overlap"),
                        ("file-single", "file-absent"),
                        ("file-single", "file-crc"), ("file-single", "file-crc-sd-only")):
        yield "sd-remount", ((first, "off", "clear", "start") + PATH +
                             (lens, "disable", "off", "clear", "start", "previous") + PATH), 2000
    for result in (("nack",), ("deadline",), ("ack", "stop", "query", "over", "callback")):
        yield "error-remount", SETUP + result + ("attach",), 2000
    for token in ("touch", "af_frame", "bracket", "both"):
        for lens in ("gap", "unknown", "partial"):
            yield "setup-blocked", (lens, token, "setup") + PATH, 2000
    # Cold host fixtures have a deferred 3 m record. The partial mount
    # admits 2 m. The final request must use 3 m on the complete profile.
    for lens, action in product(("partial", "sd"), ("setup", "picker")):
        edit = ("setup",) + PATH + ("disable",) if action == "setup" else ("picker",)
        yield "fallback", ((lens, "off", "clear") + edit +
                           ("restore", "off", "clear", "start") + PATH), 2000
    # No focus job was submitted. A new complete sample and a subsequent
    # clear switch must suffice, without an artificial FOCUS_CLEAR.
    for prefix in (("off", "attach"), ("undrained", "attach"),
                   ("attach", "off", "clear", "undrained"),
                   ("attach", "mode_dial", "off", "photo")):
        yield "idle-recovery", prefix + ("off", "clear", "start") + PATH, 2000
    for prefix in (SETUP, SETUP + PATH, ("attach", "pending_lens"),
                   ("attach", "touch57"), ("attach", "touch58"), ("attach", "touch59")):
        yield "work-recovery", (prefix + ("undrained", "disable", "off", "clear", "start",
                                          "disable", "focus_clear", "clear", "start") + PATH), 2000
    for lens in MOUNTS:
        yield "cold", (lens, "clear", "start", "disable", "off", "start",
                       "disable", "clear", "start") + PATH, 2000
    for token in ("pending_lens", "touch57", "touch58", "touch59", "status69", "undrained"):
        for initial in ((), ("touch", "start")):
            yield "idle", (("attach", "off", "clear") + initial + (token,) +
                           (("disable",) if initial else ()) +
                           ("off", "focus_clear", "clear", "start") + PATH), 2000
    for token in SAFETY:
        for i in range(len(QUEUED) + 1):
            yield "withdrawal", SETUP + QUEUED[:i] + (token,) + QUEUED[i:] + ("callback",), 2000
        yield "eligibility", ("attach", token, "disable", "clear", "start", "retry") + PATH, 2000
        yield "drain", (SETUP + PATH + (token, "disable", "off", "focus_clear", "clear",
                                        "start", "previous") + PATH), 2000
    for mm in PULSES:
        yield "override", ("sd", "off", "clear", "start") + PATH, mm
        yield "swap-source", SETUP + PATH + ("sd", "disable", "off", "clear", "start", "previous") + PATH, mm


def lens_histories():
    for mm in PULSES:
        for lens in ("attach", "partial", "unknown"):
            yield "lens", (lens, "off", "clear", "start") + PATH, mm
        for lens in ("partial", "unknown"):
            for prefix in ((), PATH[:-1], PATH):
                # Fn2 opens a strip on the old mount. The next lens needs
                # its own clearance, distance check and transport evidence.
                yield "swap", (SETUP + prefix + ("strip", lens, "callback", "disable",
                               "off", "clear", "start", "previous") + PATH), mm
    for lens, distances in (("partial", (1000, 2000, 5000, None)),
                            ("gap", (300, 1000)), ("single", (2000,))):
        for mm, action, prefix in product(distances, STEPS, ((), PATH)):
            editor = () if action == "cycle" else ("strip",)
            yield "navigation", ((lens, "off", "clear", "start") + prefix + editor
                                 + (action, action, "previous") + PATH), mm


def events(words, mm=2000):
    """Stamp the offered inputs without consulting any implementation.

    A pair overrides the next source sequence. Identity follows the
    submitted descriptors, even when confirmation has been withdrawn.
    """
    mount = owner = attempt = query = last = now = deadline = 0
    previous = retired = (0, 0, 0)
    mask = offset = 0
    lens = None
    for word in words:
        seq = last + 1
        if isinstance(word, tuple):
            word, seq = word
        if word.startswith("tied_"):
            word, seq = word[5:], last
        elif word.startswith("late_"):
            word, seq = word[5:], last - 1
        now += 1
        if word in ("before", "deadline", "after", "rollback"):
            now = dict(before=deadline - 1, deadline=deadline, after=deadline + 1, rollback=now - 2)[word]
            word = "tick"
        ids = dict(session=mount, attempt=attempt, query=query)
        if word == "restore":
            word, mm = "attach", 3000
        if word in STEPS:
            chosen = navigation(mm, mask, word)
            # A stationary control sends no request. Check the clock separately.
            word = "start" if chosen != mm else "tick"
            mm = chosen
        if word in WINDOW_MOUNTS or word in SD_MASKS or word in MOUNTS:
            lens = word
        if word in WINDOW_MOUNTS:
            mask = 124
            op, args = Op.ATTACH, dict(value=mask, sd=int(word == "window-sd"))
        elif word in SD_MASKS:
            builtin, sd = SD_MASKS[word]
            mask = 0 if sd is None else sd or builtin
            offset = 200 if sd else 0
            op, args = Op.ATTACH, dict(value=mask, sd=int(bool(sd)))
        elif word in MOUNTS:
            mask = MOUNTS[word]
            offset = 200 if word in ("partial", "sd") else 0
            op, args = Op.ATTACH, dict(value=mask)
            if word == "sd":
                args["sd"] = 1
        elif word in SAFETY:
            levels, message = SAFETY[word]
            op, args = Op.SAFETY, dict(levels=levels, value=message)
        elif word in ("strip", "picker"):
            op, args = Op.TICK, {}
        elif word in ("start", "setup", "direct"):
            distance = 0xffffffff if mm is None else mm
            previous = retired = owner, attempt, query
            deadline = now + 100
            if lens in WINDOW_MOUNTS:
                target, tolerance = WINDOWS[mm]
            elif lens in FAR_FILES:
                target, tolerance = FAR.get(mm, (0, 0))
            else:
                target, tolerance = PULSES[mm] + offset, 0 if lens in SD_FILES else 1
            op, args = Op.START, dict(mm=distance, value=1, calibration_session=mount, calibration_mm=distance,
                                     target=target, tolerance=tolerance, deadline=deadline)
            if word == "direct":
                args.update(value=0, calibration_session=0, target=0, tolerance=0)
            elif word == "setup":
                args["value"] = 0
                if not mask & (1 << tuple(PULSES).index(mm)):
                    args.update(value=2, calibration_session=0, target=0)
        elif word == "previous":
            op, args = Op.CALLBACK, dict(zip(ids, previous))
        elif word == "retired":
            op, args = Op.CALLBACK, dict(zip(ids, retired))
        elif word == "copy" or word.startswith("pulse-"):
            nominal = FAR.get(mm, (0, 0))[0] if lens in FAR_FILES else PULSES[mm] + offset
            pulse = nominal if word == "copy" else int(word[6:])
            op, args = Op.COPY, dict(copied=4, upper_count=4, pulse=pulse, reply_pulse=pulse)
        elif word == "ack":
            op, args = Op.ACK, dict(copied=2, echo=65535 if mm is None else mm // 5)
        elif word in VARIANTS:
            op, args = VARIANTS[word]
        else:
            op, args = Op[word.upper()], {}
        if word == "missing":
            seq = None
        yield Event(op, seq, now, **(ids | args))
        if seq is not None and seq > last:
            last = seq
            if op == Op.ATTACH:
                mount = seq
            elif op == Op.START:
                owner, attempt, query = mount, seq, 0
            elif op == Op.RETRY:
                retired = mount, attempt, query
                attempt, query = seq, 0
            elif op == Op.QUERY:
                retired = mount, attempt, query
                query = seq


def histories(*, historical=False):
    # The archived controller predates SAFETY. Keep its original stamps.
    setup = ("attach", "clear", "start") if historical else SETUP
    first = len(setup) + 1
    sample = () if historical else ("off",)
    # Give the next actual observation the very next number. Exercise
    # missing identity, retired handles and a terminal rejection before
    # the next activation, with and without a producer.
    for path in (PATH, QUEUED):
        for token in ("foreign", "wrong_attempt", "wrong_query", "retired", "error", "callback"):
            for pos in range(len(path) + 1):
                for group, stamp in (("unsequenced", None), ("zero_callback", 0)):
                    yield group, setup + path[:pos] + ((token, stamp),) + path[pos:] + PATH[2:]
        yield "unsequenced", setup + path[:-1] + ("missing",) + PATH[2:]
        yield "unsequenced", setup + path[:-1] + ("query", "copy", ("retired", None), "callback")
    for length in range(6):
        for suffix in product(PATH, repeat=length):
            yield "short", setup + suffix
    for order in permutations(range(first, first + 5)):
        yield "source_order", setup + tuple(zip(PATH, order))
    for pos, event in product(range(len(QUEUED) + 1), (
            *sorted(VARIANTS.keys() - {"manual"}), "movement", "expire", "query", "tick",
            "late_callback", "tied_callback", "late_error", "tied_error")):
        yield "insertion", setup + QUEUED[:pos] + (event,) + QUEUED[pos:]
    for pos, event in product(range(len(QUEUED) + 1), ("before", "deadline", "after", "rollback")):
        yield "clock", setup + QUEUED[:pos] + (event,) + QUEUED[pos:] + ("deadline", "rollback")
    for pos, event in product(range(len(QUEUED) + 2), BREAKS):
        path = ("start",) + QUEUED
        resume = ("disable", "photo") + (("attach",) if event in ("sleep", "lost") else ())
        yield "interrupt", (setup[:-1] + path[:pos] + (event,) + path[max(pos, 1):]
                            + ("callback",) + resume + sample + ("clear", "start", "retired") + PATH)
    for count in range(1, 4):
        yield "retry", setup + ("retry",) * count + ("retired",) + QUEUED
    for token in ("missing", "full", "error", "expire", "movement", "short", "copy"):
        yield "recovery", setup + PATH[:-1] + (token, "callback", "callback", "stop") + PATH[2:]
    for extra in ("clear", "tick", "stop", "ack", "foreign", "wrong_attempt", "wrong_query"):
        for callback in ("tied_callback", "late_callback", "tied_error", "late_error"):
            yield "watermark", setup + PATH[:-1] + (extra, callback, "callback")
    for pos in range(len(PATH)):
        for kind in ("late_", "tied_"):
            yield "watermark", setup + PATH[:pos] + ("tick", kind + PATH[pos]) + PATH[pos + 1:]
    for token in ("short", "zero", "long", "upper", "overflow", "conflict", "low", "high",
                  "over", "under", "copy"):
        yield "copy", setup + PATH[:3] + (token, "callback")
    for pos in range(len(PATH) + 1):
        for token in ("lost", "manual", "sleep", "attach"):
            reset = ("disable", "photo") + (("attach",) if token in ("lost", "sleep") else ())
            yield "restart", (setup + PATH[:pos] + (token,) + reset + sample + ("clear", "start")
                              + PATH[:-1] + ("previous", "callback"))
    for seq in (12, 13):
        for name in ("error", "callback"):
            yield "switch", setup + ("ack", "stop", ("query", 10), "copy", ("clear", 13),
                                     (name, seq), "callback")
    for seq in range(first, first + 5):
        yield "delivery", setup + tuple((op, n) for n, op in enumerate(PATH, first)
                                        if n != seq) + ((PATH[seq - first], seq),)
    yield "delivery", setup + (("stop", first + 1), ("ack", first)) + PATH[1:]
    yield "delivery", setup + ("ack", ("query", first + 2), ("stop", first + 1), "copy", "callback")
    yield "manual", setup + ("manual", "disable", "start") + PATH
    rng = Random(SEED)
    alphabet = (*PATH, *QUEUED, *VARIANTS, "expire", "movement", "retired",
                "tick", "tied_callback", "late_error", "tied_query", "late_stop", "late_copy")
    for _ in range(192):
        words = setup + PATH[:rng.randrange(6)]
        for _ in range(4):
            words += tuple(rng.choice(alphabet) for _ in range(rng.randrange(2, 8)))
            words += rng.choice((PATH, QUEUED, ("movement", "stop"), ("query", "retired"),
                                 ("clear", "tied_callback"), ("disable", "start", "retired")))
        yield "seeded", words + ("deadline",)
