"""Finite alphabets and seeded extensions for the PEN-F 3101 readiness checks."""

from itertools import permutations, product
from random import Random

from protocol import Event, Op
from readiness.oracle import navigation

SEED = 3101
SETUP = ("attach", "clear", "start")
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
STEPS = ("left", "right", "cycle")


SAFETY = {
    "off": (0, 0), "touch": (1, 0), "af_frame": (2, 0), "master": (3, 0),
    "bracket": (6, 0), "both": (10, 0), "pending_lens": (12, 2), "config": (0, 1),
    "touch57": (12, 57), "touch58": (12, 58), "touch59": (12, 59), "status69": (0, 69),
}


def protection_histories():
    for token in SAFETY:
        for i in range(len(QUEUED) + 1):
            yield "withdrawal", SETUP + QUEUED[:i] + (token,) + QUEUED[i:] + ("callback",), 2000
        yield "eligibility", ("attach", token, "disable", "clear", "start", "retry") + PATH, 2000
        yield "drain", (SETUP + PATH + (token, "disable", "off", "focus_clear", "clear",
                                        "start", "previous") + PATH), 2000
    for mm in PULSES:
        yield "override", ("sd", "clear", "start") + PATH, mm
        yield "swap-source", SETUP + PATH + ("sd", "disable", "clear", "start", "previous") + PATH, mm


def lens_histories():
    for mm in PULSES:
        for lens in ("attach", "partial", "unknown"):
            yield "lens", (lens, "clear", "start") + PATH, mm
        for lens in ("partial", "unknown"):
            for prefix in ((), PATH[:-1], PATH):
                # Fn2 opens a strip on the old mount. The next lens needs
                # its own clearance, distance check and transport evidence.
                yield "swap", (SETUP + prefix + ("strip", lens, "callback", "disable",
                               "clear", "start", "previous") + PATH), mm
    for lens, distances in (("partial", (1000, 2000, 5000, None)),
                            ("gap", (300, 1000)), ("single", (2000,))):
        for mm, action, prefix in product(distances, STEPS, ((), PATH)):
            editor = () if action == "cycle" else ("strip",)
            yield "navigation", ((lens, "clear", "start") + prefix + editor
                                 + (action, action, "previous") + PATH), mm


def events(words, mm=2000):
    """Stamp the offered inputs without consulting any implementation.

    A pair overrides the next source sequence. Identity follows the
    submitted descriptors, even when confirmation has been withdrawn.
    """
    mount = owner = attempt = query = last = now = deadline = 0
    previous = retired = (0, 0, 0)
    mask = offset = 0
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
        if word in STEPS:
            chosen = navigation(mm, mask, word)
            # A stationary control sends no request. Check the clock separately.
            word = "start" if chosen != mm else "tick"
            mm = chosen
        if word in MOUNTS:
            mask = MOUNTS[word]
            offset = 200 if word in ("partial", "sd") else 0
            op, args = Op.ATTACH, dict(value=mask)
            if word == "sd":
                args["sd"] = 1
        elif word in SAFETY:
            levels, message = SAFETY[word]
            op, args = Op.SAFETY, dict(levels=levels, value=message)
        elif word == "strip":
            op, args = Op.TICK, {}
        elif word == "start":
            distance = 0xffffffff if mm is None else mm
            previous = retired = owner, attempt, query
            deadline = now + 100
            op, args = Op.START, dict(mm=distance, value=1, calibration_session=mount, calibration_mm=distance,
                                     target=PULSES[mm] + offset, tolerance=1, deadline=deadline)
        elif word == "previous":
            op, args = Op.CALLBACK, dict(zip(ids, previous))
        elif word == "retired":
            op, args = Op.CALLBACK, dict(zip(ids, retired))
        elif word == "copy":
            pulse = PULSES[mm] + offset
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


def histories():
    # Give the next actual observation the very next number. Exercise
    # missing identity, retired handles and a terminal rejection before
    # the next activation, with and without a producer.
    for path in (PATH, QUEUED):
        for token in ("foreign", "wrong_attempt", "wrong_query", "retired", "error", "callback"):
            for pos in range(len(path) + 1):
                for group, stamp in (("unsequenced", None), ("zero_callback", 0)):
                    yield group, SETUP + path[:pos] + ((token, stamp),) + path[pos:] + PATH[2:]
        yield "unsequenced", SETUP + path[:-1] + ("missing",) + PATH[2:]
        yield "unsequenced", SETUP + path[:-1] + ("query", "copy", ("retired", None), "callback")
    for length in range(6):
        for suffix in product(PATH, repeat=length):
            yield "short", SETUP + suffix
    for order in permutations(range(4, 9)):
        yield "source_order", SETUP + tuple(zip(PATH, order))
    for pos, event in product(range(len(QUEUED) + 1), (
            *sorted(VARIANTS.keys() - {"manual"}), "movement", "expire", "query", "tick",
            "late_callback", "tied_callback", "late_error", "tied_error")):
        yield "insertion", SETUP + QUEUED[:pos] + (event,) + QUEUED[pos:]
    for pos, event in product(range(len(QUEUED) + 1), ("before", "deadline", "after", "rollback")):
        yield "clock", SETUP + QUEUED[:pos] + (event,) + QUEUED[pos:] + ("deadline", "rollback")
    for pos, event in product(range(len(QUEUED) + 2), BREAKS):
        path = ("start",) + QUEUED
        resume = ("disable", "photo") + (("attach",) if event in ("sleep", "lost") else ())
        yield "interrupt", (SETUP[:2] + path[:pos] + (event,) + path[max(pos, 1):]
                            + ("callback",) + resume + ("clear", "start", "retired") + PATH)
    for count in range(1, 4):
        yield "retry", SETUP + ("retry",) * count + ("retired",) + QUEUED
    for token in ("missing", "full", "error", "expire", "movement", "short", "copy"):
        yield "recovery", SETUP + PATH[:-1] + (token, "callback", "callback", "stop") + PATH[2:]
    for extra in ("clear", "tick", "stop", "ack", "foreign", "wrong_attempt", "wrong_query"):
        for callback in ("tied_callback", "late_callback", "tied_error", "late_error"):
            yield "watermark", SETUP + PATH[:-1] + (extra, callback, "callback")
    for pos in range(len(PATH)):
        for kind in ("late_", "tied_"):
            yield "watermark", SETUP + PATH[:pos] + ("tick", kind + PATH[pos]) + PATH[pos + 1:]
    for token in ("short", "zero", "long", "upper", "overflow", "conflict", "low", "high",
                  "over", "under", "copy"):
        yield "copy", SETUP + PATH[:3] + (token, "callback")
    for pos in range(len(PATH) + 1):
        for token in ("lost", "manual", "sleep", "attach"):
            reset = ("disable", "photo") + (("attach",) if token in ("lost", "sleep") else ())
            yield "restart", (SETUP + PATH[:pos] + (token,) + reset + ("clear", "start")
                              + PATH[:-1] + ("previous", "callback"))
    for seq in (12, 13):
        for name in ("error", "callback"):
            yield "switch", SETUP + ("ack", "stop", ("query", 10), "copy", ("clear", 13),
                                     (name, seq), "callback")
    for seq in (4, 5, 6, 7, 8):
        yield "delivery", SETUP + tuple((op, n) for n, op in enumerate(PATH, 4)
                                        if n != seq) + ((PATH[seq - 4], seq),)
    yield "delivery", SETUP + (("stop", 5), ("ack", 4)) + PATH[1:]
    yield "delivery", SETUP + ("ack", ("query", 6), ("stop", 5), "copy", "callback")
    yield "manual", SETUP + ("manual", "disable", "start") + PATH
    rng = Random(SEED)
    alphabet = (*PATH, *QUEUED, *VARIANTS, "expire", "movement", "retired",
                "tick", "tied_callback", "late_error", "tied_query", "late_stop", "late_copy")
    for _ in range(192):
        words = SETUP + PATH[:rng.randrange(6)]
        for _ in range(4):
            words += tuple(rng.choice(alphabet) for _ in range(rng.randrange(2, 8)))
            words += rng.choice((PATH, QUEUED, ("movement", "stop"), ("query", "retired"),
                                 ("clear", "tied_callback"), ("disable", "start", "retired")))
        yield "seeded", words + ("deadline",)
