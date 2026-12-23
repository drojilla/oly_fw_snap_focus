"""Measure the same corpus against the original Python interfaces on 2271631."""

from collections import Counter, defaultdict
from functools import lru_cache
from hashlib import sha256
from pathlib import Path
import sys

LAB = Path(__file__).resolve().parents[1]
BASE = Path(__file__).with_name("base_2271631").resolve()
# Original project modules from 2271631f7c3714857fb0714033719161251fb3e3.
MODULES = {
    "body": "34aab9ab1f55a3e04b811d87a3c2c8bbf73ddb83979f1c053eeebede0a6c2b17",
    "native_controller": "d0cbcb083cae86e3b424dacaffb2cfba4217cd034cbdf66f2b34e26e08374798",
    "protocol": "4a256fe903d42869e489f12040368f8acc66b100113dc1c745c115bfcf7cbb25",
    "reference": "85c277c39c3077a421b939c3fa9b589be457965d15d98df29b58283d87c70c1f",
    "traces": "ff6d909769fec14195a1d147fd57d8178e2d4a4111ce5c634de9069ddd915ad4",
    "snap_focus_controller": "b11b50888b4628db3db282e019f25c80a2d927783d3b8e3ed2327c20431643c3",
    "snap_focus_model": "1c2292fcea874db39eebe43e550ae92197a94a6182c32eba0a5ec2b5d3b080bf",
    "snap_focus_locks": "46a25a6bc41d3c1070ae55a57035d78fbd6acb6e08d1d1aeb17fc1ff451ce016",
    "snap_focus_session": "dd2aa484311a44622039b39cdbaecab6745ca20172b52538e24fc354bab5b3ce",
}


def verify_base():
    for name, expected in MODULES.items():
        path = BASE / f"{name}.py"
        if sha256(path.read_bytes()).hexdigest() != expected:
            raise ValueError(f"Unexpected historical source for {name}")


def load_base():
    """Run in a separate interpreter to keep the historical modules isolated."""
    verify_base()
    sys.path.insert(0, str(LAB))
    from lab_paths import add_inputs
    add_inputs()
    sys.path.insert(0, str(BASE))
    import test_readiness as test
    from native_controller import run_event
    for name in MODULES:
        if Path(sys.modules[name].__file__).parent != BASE:
            raise RuntimeError(f"Incorrect source for {name}")
    return test, run_event


def measure(test, native):
    op = test.Op

    def direct(adapter, e):
        # Original direct clients had only disable on manual takeover.
        # Ticks, ignored stops and unknown copies could only check the clock.
        s, c = adapter.session, adapter.c
        if e.op == op.SWITCH:
            if s:
                s.manual_switch(s.session, e.seq, bool(e.value))
            elif e.value:
                c.disable(unavailable=c._target is not None or c._inactive == "unavailable")
            else:
                c.manual_clearance(str(e.session))
        elif not (e.op == op.TICK or (e.op == op.STOP and not e.value)
                  or (e.op == op.COPY and (e.session, e.attempt, e.query) not in adapter.queries)):
            return adapter.send(e)[0]
        if s:
            s.display(e.now)
            if s.notice:
                return s.notice
        return c.state(e.now)

    counts, affected, unsafe = Counter(), defaultdict(set), defaultdict(set)
    excluded = 0
    for index, (_, words) in enumerate(test.histories(historical=True)):
        oracle, controller = test.Oracle(historical=True), test.Direct(historical=True)
        session = test.Direct(test.SnapFocusSession("C-AF", assigned=True), historical=True)
        body, ref, state = test.Body(mode="C-AF", assigned=True), test.Reference(), test.State()
        events = list(test.events(words))
        # The old record ABI has no representation for a missing ID.
        # Exclude an incompatible history in full rather than substituting
        # an ordered record or silently dropping a terminal event.
        compatible = all(e.seq not in (None, 0) for e in events)
        excluded += not compatible
        for e in events:
            oracle.update(e)
            results = {"controller": direct(controller, e), "session": direct(session, e)}
            if compatible:
                if e.op == op.SWITCH:
                    body.manual(e.session, bool(e.value), sequence=e.seq)
                    results["body"] = body.status
                else:
                    results["body"] = test.body_step(body, e)[0]
                results["reference"] = ref.update(e)
                if native:
                    state = native(state, e)
                    results["GNU"] = state.name
            for name, actual in results.items():
                if actual != oracle.status:
                    counts[name] += 1
                    affected[name].add(index)
                    if actual == "ready":
                        unsafe[name].add(index)
    print(f"Excluded {excluded} of {index + 1} histories from the old record ABI (missing IDs)")
    for name in ("controller", "session", "body", "reference", "GNU"):
        if name == "GNU" and not native:
            continue
        print(name, counts[name], "mismatching steps,", len(affected[name]),
              "histories,", len(unsafe[name]), "histories with false Ready")


if __name__ == "__main__":
    test, run_event = load_base()
    native = None
    if "--native" in sys.argv:
        from evidence import verify_stock
        from penf_emulator import ENGINE, IMAGE
        if ENGINE.is_file() and IMAGE.is_file():
            verify_stock()
            native = lru_cache(maxsize=None)(run_event)
    if not native:
        print("SKIP GNU baseline (requires --native, pinned GNU and stock 3101)")
    measure(test, native)
