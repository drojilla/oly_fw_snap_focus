"""Measure the same corpus against the original Python interfaces on 2271631."""

from collections import Counter, defaultdict
from dataclasses import replace
from functools import lru_cache
from pathlib import Path
import subprocess
import sys
import tempfile

REVISION = "2271631f7c3714857fb0714033719161251fb3e3"
LAB = Path(__file__).resolve().parents[1]
ROOT = LAB.parents[1]
MODULES = ("body", "native_controller", "protocol", "reference", "traces",
           "snap_focus_controller", "snap_focus_locks", "snap_focus_session")


def load_base(directory):
    """Use only the original local Python sources that differ in this comparison."""
    sys.path.insert(0, str(LAB))
    from lab_paths import add_inputs
    add_inputs()
    for module in MODULES:
        folder = "penf_snap_focus" if module.startswith("snap_focus_") else LAB.name
        name = f"research/{folder}/{module}.py"
        data = subprocess.check_output(["git", "show", f"{REVISION}:{name}"], cwd=ROOT)
        (directory / f"{module}.py").write_bytes(data)
    sys.path.insert(0, str(directory))
    import test_readiness as test
    from native_controller import run_event
    for name in MODULES:
        if Path(sys.modules[name].__file__).parent != directory:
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
    for index, (_, words) in enumerate(test.histories()):
        oracle, controller = test.Oracle(), test.Direct()
        session = test.Direct(test.SnapFocusSession("C-AF", assigned=True))
        body, ref, state = test.Body(mode="C-AF", assigned=True), test.Reference(), test.State()
        for e in test.events(words):
            oracle.update(e)
            results = {"controller": direct(controller, e), "session": direct(session, e)}
            if e.seq is None:
                # The old ABI rejects None. Give it the same ordered error report.
                e = replace(e, seq=ref.last_seq + 1, value=1)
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
    for name in results:
        print(name, counts[name], "mismatching steps,", len(affected[name]),
              "histories,", len(unsafe[name]), "histories with false Ready")


if __name__ == "__main__":
    generated = LAB / "generated"
    generated.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=generated) as tmp:
        test, run_event = load_base(Path(tmp))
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
