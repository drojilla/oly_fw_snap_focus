"""Differential replay. Run directly with --native for the pinned GNU comparison."""

from collections import Counter
from dataclasses import replace
from functools import lru_cache
from itertools import chain
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

from body import Body, DistanceStore, SUPPORTED
from calibration_loading.calibration_file import sd_profile
from calibration_loading.file_cases import FILES, IDS, REJECTED_FILES, SD_ONLY_FILES, fixture, record
from controls import KEYS
from protocol import MODE_INDICATIONS, Op, State
from readiness.adapter_inputs import check_adapters, exercise_inputs, sd_tables
from readiness.histories import PATH, QUEUED, SETUP, events, histories, lens_histories, protection_histories
from readiness.oracle import Oracle
from reference import Reference
from snap_focus_calibration import Calibration, LensProfile, mount_profile, preset_mask
from snap_focus_controller import SnapFocusController
from snap_focus_session import SnapFocusSession
from workflow import PROFILES, synthetic_lenses

# Preserve the original one-pulse transport experiment explicitly on its rows.
TABLE = tuple(replace(lens, rows=tuple(replace(row, observed_deviation=1) for row in lens.rows))
              for lens in synthetic_lenses())
SD_TABLES = sd_tables(TABLE)
WINDOW_KEY = IDS[0].hex()
# The host must produce the same five eligible distances as the clean SD
# file below. Infinity comes first, 500 mm is ambiguous and the first
# 1 m row has an invalid pulse. The oracle independently expects mask 0x7c.
WINDOW_BIN = LensProfile(WINDOW_KEY, (Calibration(WINDOW_KEY, None, 414, 5),
                                     Calibration(WINDOW_KEY, 500, 60, 1),
                                     Calibration(WINDOW_KEY, 1000, -1, 0),
                                     Calibration(WINDOW_KEY, 1000, 100, 0),
                                     Calibration(WINDOW_KEY, 2000, 104, 0),
                                     Calibration(WINDOW_KEY, 3000, 110, 2),
                                     Calibration(WINDOW_KEY, 5000, 410, 6),
                                     Calibration(WINDOW_KEY, 500, 65, 1)))
WINDOW_FILE = fixture(record(IDS[0], ((0, 0), (0, 0), (100, 0), (104, 0), (110, 2), (410, 6), (414, 5))))
SD_TABLES["window-bin"] = (WINDOW_BIN,)
SD_TABLES["window-sd"] = (sd_profile(WINDOW_FILE, IDS[0], firmware_ids=frozenset()),)


def observe_safety(adapter, e, stamp):
    from snap_focus_controller import SafetySnapshot
    levels = (e.levels % 3, (e.levels // 3) % 2, e.levels // 6)
    if e.levels == 12:
        levels = (0, 0, 0)
    snapshot = SafetySnapshot(adapter._mount_session, levels, levels, 0, True, e.levels < 12, True)
    adapter.observe_safety(snapshot, sequence=stamp, message=e.value)

MOUNTS = {"window-bin": WINDOW_KEY, "window-sd": WINDOW_KEY,
          "partial": "synthetic-partial", "unknown": "unidentified",
          "gap": "synthetic-gap", "single": "synthetic-single",
          **{name: inputs["identity"].hex() for name, inputs in FILES.items()}}
GESTURES = {"left": KEYS["LEFT_KEY"], "right": KEYS["RIGHT_KEY"],
            "cycle": KEYS["CUSTOM2_KEY"], "strip": KEYS["CUSTOM2_KEY"]}
PROFILE = Calibration(SUPPORTED, 2000, 100, 0)
RAW, KEY = KEYS["CUSTOM_KEY"]


class Direct:
    """Retain the actual immutable handles, including retired ones."""

    def __init__(self, session=None, *, historical=False):
        self.historical = historical
        self.profile = PROFILE
        self.mm = 2000
        self.session = session
        self.c = session.controller if session else SnapFocusController()
        self.targets, self.stops, self.queries, self.copies = {}, {}, {}, {}

    def send(self, e, *, input_id=None, lens_id=SUPPORTED, table=TABLE, start_key=KEY):
        c, s, op, seq, now = self.c, self.session, e.op, e.seq, e.now
        stamp = seq if input_id is None else input_id
        attempt = e.session, e.attempt
        key = *attempt, e.query
        target, query = self.targets.get(attempt), self.queries.get(key)
        if op in (Op.ATTACH, Op.LOST):
            lens = lens_id if op == Op.ATTACH else None
            source, self.rows = mount_profile(lens, table)
            if s:
                extra = {} if self.historical else {"profiles": table}
                s.observe_lens(lens, input_sequence=stamp, remount=True, **extra)
            else:
                extra = {} if self.historical else {"available": preset_mask(self.rows), "source": source}
                c.observe_lens(lens, str(seq) if lens else None, **extra)
        elif op.name == "SAFETY":
            if s:
                observe_safety(s, e, stamp)
            else:
                c.safety(e.levels, e.value)
        elif op.name == "FOCUS_CLEAR":
            s.reconcile_focus() if s else c.focus_reconciled()
        elif op == Op.SWITCH:
            if s:
                s.manual_switch(s.session, stamp, bool(e.value), controller_sequence=seq)
            elif e.value:
                c.manual_takeover()
            else:
                c.manual_clearance(str(e.session), sequence=seq)
        elif op in MODE_INDICATIONS:
            (s or c).mode_indication(op.name.lower())
        elif op == Op.PHOTO:
            if s:
                s.external_mode("C-AF")
            else:
                c.photo_mode()
        elif op == Op.DISABLE:
            (s or c).disable()
        elif op == Op.START:
            self.mm = None if e.mm == 0xffffffff else e.mm
            self.profile = self.rows.get(self.mm)
            # Offer a wider caller limit to both host APIs. The oracle and
            # isolated ABI independently receive the expected row window.
            args = dict(now=now, deadline=e.deadline, sequence=seq,
                        tolerance=e.tolerance if self.historical else 7)
            if s and start_key is None:
                result = s._start(fn1=False, calibration=self.profile, **args)
            elif s:
                if input_id is not None:
                    args.update(sequence=stamp, generation=stamp, controller_sequence=seq)
                result = s.key_event(start_key, calibration=self.profile, **args)
                if input_id is None:  # Frozen historical adapter
                    s.key_event(KEY + 1, now=now, deadline=e.deadline, sequence=None)
            elif e.value == 2:
                # The editor rejected the row before submitting any focus request.
                c.disable(unavailable=True)
                result = None
            else:
                try:
                    if not self.historical:
                        args["fn1"] = e.value == 1
                    result = c.begin(self.mm, self.profile, **args)
                except ValueError:
                    result = None
            self.targets[e.session, seq] = result[1] if result else None
        elif op == Op.RETRY:
            self.targets[e.session, seq] = c.observe_a3_retry(target, seq, now=now)
        elif op == Op.ACK:
            # The direct API takes the adapter's verified A3 result.
            expected = 65535 if self.mm is None else self.mm // 5
            status = e.value or int(e.copied != 2 or e.echo != expected)
            c.complete_a3(target, status, seq, now=now)
        elif op == Op.STOP and e.value:
            stop = c.observe_stop(target, seq, now=now)
            if stop:
                self.stops.setdefault(attempt, stop)
        elif op == Op.MOVEMENT:
            if (s or c).observe_movement(target, seq, now=now):
                self.stops.pop(attempt, None)
        elif op == Op.QUERY:
            activated = c.activate_query(target, seq, now=now)
            if activated:
                self.queries[*attempt, seq] = activated
        elif op == Op.COPY and query:
            reply = e.reply_pulse.to_bytes(4, "little")
            sample = query.response_copied(seq, e.copied, e.pulse, upper_count=e.upper_count, reply=reply)
            if sample:
                self.copies[key] = sample
        elif op == Op.ENQUEUE:
            c.observe_enqueue(query, seq, e.value, now=now)
        elif op == Op.EXPIRE:
            c.observe_timer_expiry(query, seq, now=now)
        elif op == Op.CALLBACK:
            c.complete_query(query, e.value, self.copies.get(key), now=now,
                             stop=self.stops.get(attempt), sequence=seq)
        else:
            c.observe_sequence(seq)
        # Ticks, ignored stops and copies also carry an event time.
        if not self.historical:
            (s or c).observe_time(now)
        if s:
            shown = s.display(now)
            return s.notice or c.state(now), bool(shown and shown.confirmed)
        status = c.state(now)
        return status, status == "ready"


def body_step(body, e, *, input_id=None, lens_id=SUPPORTED, table=TABLE, start_raw=RAW):
    stamp = e.seq if input_id is None else input_id
    if e.op == Op.ATTACH:
        # Preserve the frozen 2 m replay. The current paired inputs also cycle presets.
        rows = (PROFILE,) if input_id is None else table
        body.attach(lens_id, rows, input_sequence=stamp)
    elif e.op == Op.LOST:
        body.attach(None, input_sequence=stamp)
    elif e.op.name == "SAFETY":
        observe_safety(body, e, stamp)
    elif e.op == Op.SWITCH:
        body.manual(e.session, bool(e.value), sequence=stamp, controller_sequence=e.seq)
    elif e.op == Op.START and start_raw is None:
        body.start()
    elif e.op == Op.START:
        body.route(start_raw, sequence=stamp, generation=stamp)
        if input_id is None:  # Frozen historical adapter
            body.route(RAW + 0x10000, sequence=None)
    else:
        body.observe(**vars(e))
    shown = body.display(ui_ms=e.now)
    return body.status, bool(shown and shown.confirmed)


def editor_tap(body, session, name, stamp, now):
    """Navigation and a stationary AF/MF confirmation cannot submit a request."""
    raw, key = KEYS[name]
    before = len(body.trace.history), session.controller._target, body.store.record
    for up in (0, 1):
        args = dict(sequence=stamp + up, generation=stamp, now=now)
        assert body.route(raw + (up << 16), **args)
        session.key_event(key + up, deadline=now + 100, **args)
        assert session.last_consumed
        check_adapters(body, session)
    assert before == (len(body.trace.history), session.controller._target, body.store.record)


def replay(words, native=None, digest=None, inputs=None, mm=2000):
    oracle, controller = Oracle(), Direct()
    store = DistanceStore()
    if "restore" in words:
        store.save(3000)
    saved = store.record
    preference = json.loads(saved) if saved else None
    session = Direct(SnapFocusSession("C-AF", assigned=True, preference=preference))
    body, ref, state = Body(mode="C-AF", assigned=True, store=store), Reference(), State()

    body.distance = session.session.distance = mm

    def boundaries():
        return (oracle.last, body.trace.oracle.last_seq, ref.last_seq, state.last_seq,
                *(a.c._order.last if a.c._order else None for a in (controller, session)))

    down = 0
    for i, e in enumerate(events(words, mm)):
        if e.seq in (None, 0):
            before = boundaries()
        zero_closes = (e.op == Op.CALLBACK and e.seq == 0 and ref.matches_query(e)
                       and not ref.finished)
        oracle.update(e)
        expected = oracle.status, oracle.status == "ready"
        # Input delivery and controller evidence have independent order.
        # Reserve a second fresh input ID for each physical key release.
        down += 2
        lens_id = MOUNTS.get(words[i], SUPPORTED)
        table = SD_TABLES.get(words[i], TABLE)
        raw, key = GESTURES.get(words[i], (RAW, KEY))
        if words[i] == "direct":
            raw = key = None  # ABI injection has no press or release.
        elif words[i] == "setup":
            body.open_setup()
            session.session.open_setup()
            editor_tap(body, session.session, "RIGHT_KEY", down, e.now)
            down += 2
            raw, key = KEYS["OK_KEY"]
        elif words[i] == "picker":
            body.open_distance_menu()
            session.session.open_distance_menu()
            editor_tap(body, session.session, "OK_KEY", down, e.now)
        results = {"controller": controller.send(e, lens_id=lens_id, table=table),
                   "session": session.send(e, input_id=down, lens_id=lens_id, table=table, start_key=key),
                   "body": body_step(body, e, input_id=down, lens_id=lens_id, table=table, start_raw=raw),
                   "reference": (ref.update(e), ref.status == "ready")}
        if native:
            state = native(state, e)
            results["GNU"] = state.name, state.name == "ready"
        try:
            pending = [controller.c.focus_pending, session.c.focus_pending,
                       body.trace.oracle.focus_pending, ref.focus_pending]
            if native:
                pending.append(state.focus_pending)
            assert all(value == oracle.conflict for value in pending), (pending, oracle.conflict)
            if saved:
                assert store.record == saved
                if words[i] == "restore":
                    assert body.distance == session.session.distance == 3000
            if words[i] in GESTURES and e.op == Op.TICK:
                b, s = body, session.session
                if words[i] == "strip":
                    b.live_strip = s.live_strip = True
                before_input = b.trace.record(), s.controller._target, b.distance
                for up in (0, 1):
                    args = dict(sequence=down + up, generation=down)
                    assert b.route(raw + (up << 16), **args)
                    s.key_event(key + up, now=e.now, deadline=100, **args)
                    assert s.last_consumed
                assert before_input == (b.trace.record(), s.controller._target, b.distance)
                assert bool(s.picker) == (words[i] != "cycle")
            check_adapters(body, session.session)
            if e.op == Op.ATTACH:
                assert not body.picker and not session.session.picker
                assert body.trace.oracle.available == ref.available == controller.c.available == session.c.available
                source = ("SD" if oracle.sd else "BIN") if oracle.available else None
                assert body.source == controller.c.source == session.c.source == ref.engine.source == source
                assert oracle.sd == ref.sd == body.trace.oracle.sd
                if native:
                    assert (state.available, state.sd) == (ref.available, oracle.sd)
            if e.op == Op.START:
                assert body.distance == controller.mm
                if oracle.status == "pending":
                    for target in (body.trace.oracle.target, ref.target, controller.c._target, session.c._target):
                        assert (target.position, target.tolerance) == (e.target, max(1, e.tolerance))
                    if native:
                        assert (state.target, state.tolerance) == (e.target, max(1, e.tolerance))
                if words[i] in ("setup", "direct"):
                    submitted = body.trace.history[-1][0]
                    assert (submitted.op, submitted.value, submitted.mm) == (e.op, e.value, e.mm)
                    if words[i] == "direct":
                        assert submitted == e
                    assert store.record == saved
                if words[i] in GESTURES:
                    assert body.trace.history[-1][0].mm == e.mm
                    assert body.trace.oracle.attempt == e.seq
                    assert bool(body.picker) == (words[i] != "cycle")
                if raw is not None:
                    claimed = body.route(raw + 0x10000, sequence=down + 1, generation=down)
                    session.session.key_event(key + 1, now=e.now, deadline=e.deadline,
                                              sequence=down + 1, generation=down)
                    if claimed != session.session.last_consumed:
                        raise AssertionError("Selection release ownership differs")
                    check_adapters(body, session.session)
        except AssertionError as error:
            error.add_note(f"Readiness prefix: {words[:i+1]}")
            raise
        if zero_closes:
            if inputs is not None:
                inputs["zero_closures"] += 1
            engines = (controller.c, session.c, body.trace.oracle.engine, ref.engine)
            if (not all(c._query_finished and c.confirmation_sequence is None for c in engines)
                    or (native and (state.finished, state.callback, state.name) != (1, 0, "pending"))):
                raise AssertionError(words[:i+1], "Zero-ID callback did not reject the live query")
        if e.seq in (None, 0) and boundaries() != before:
            raise AssertionError(words[:i+1], "Missing ID moved a boundary", before, boundaries())
        if digest:
            digest.update(json.dumps([*vars(e).values(), oracle.status], separators=(",", ":")).encode())
        different = {k: v for k, v in results.items() if v != expected}
        if different:
            raise AssertionError(words[:i+1], e, expected, different)
    if inputs is not None:
        inputs["steps"] += exercise_inputs(body, session.session)
    return oracle.status


class Readiness(unittest.TestCase):
    def test_historical_replay_loads_pinned_sources_without_git(self):
        replay_script = REPORT.with_name("replay_base.py")
        # A fresh interpreter keeps the historical import names isolated.
        result = subprocess.run([sys.executable, "-B", str(replay_script)],
                                env=dict(os.environ, PATH=""), capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Excluded 230 of 4797 histories", result.stdout)
        self.assertIn("controller 462 mismatching steps, 123 histories", result.stdout)
        self.assertIn("body 2 mismatching steps, 2 histories", result.stdout)
        self.assertIn("reference 0 mismatching steps, 0 histories", result.stdout)

    def test_switch_with_a_gap_overtakes_success_and_error(self):
        for seq in (12, 13):
            for name in ("callback", "error"):
                with self.subTest(op=name, sequence=seq):
                    result = replay(SETUP + ("ack", "stop", ("query", 10), "copy", ("clear", 13),
                                             (name, seq), "callback"))
                    self.assertEqual(result, "ready")

    def test_manual_takeover_requires_fresh_clearance(self):
        self.assertEqual(replay(SETUP + ("manual", "disable", "start") + PATH), "unavailable")

    def test_idle_notice_checks_the_mount_before_the_selected_distance(self):
        for group, words, mm in protection_histories():
            if group in ("notice-unsupported", "notice-grey"):
                with self.subTest(path=words):
                    warning = "focus_bracketing" if words[1] == "bracket" else "touch_shutter"
                    self.assertEqual(replay(words[:3], mm=mm), warning)
                    if group == "notice-unsupported":
                        self.assertEqual(replay(words, mm=mm), "unsupported")
                    else:
                        self.assertEqual(replay(words[:4], mm=mm), "off")
                        self.assertEqual(replay(words, mm=mm), "unavailable")

    def test_fn2_preserves_unavailable_until_fn1(self):
        # Fn2 changes only the host preference. The next ABI event must be
        # the explicit Fn1 dismissal, with no intervening disable or start.
        if NATIVE:
            from evidence import verify_engine
            verify_engine()
        oracle, controller = Oracle(), Direct()
        body = Body(mode="C-AF", assigned=True, native=NATIVE)
        session = SnapFocusSession("C-AF", assigned=True)
        logical = Direct(session)
        attach, manual, start, disable = events(("attach", "manual", "start", "disable"))
        for e in (attach, manual, start):
            oracle.update(e)
            want = oracle.status, False
            self.assertEqual(controller.send(e), want)
            self.assertEqual(body_step(body, e, input_id=e.seq), want)
            self.assertEqual(logical.send(e, input_id=e.seq), want)
        self.assertEqual(oracle.status, "unavailable")
        before = body.trace.record()
        raw, key = KEYS["CUSTOM2_KEY"]
        for n, code, event, gen in ((4, RAW + 0x10000, KEY + 1, 3),
                                    (5, raw, key, 5), (6, raw + 0x10000, key + 1, 5),
                                    (7, RAW, KEY, 7), (8, RAW + 0x10000, KEY + 1, 7)):
            self.assertTrue(body.route(code, sequence=n, generation=gen))
            self.assertIsNone(session.key_event(event, sequence=n, generation=gen, now=n, deadline=100))
            self.assertTrue(session.last_consumed)
            if n == 7:
                oracle.update(disable)
                self.assertEqual(controller.send(disable), ("off", False))
                self.assertEqual(body.trace.history[-1][0].op, Op.DISABLE)
            if n < 7:
                self.assertEqual(body.trace.record(), before)
            check_adapters(body, session)
            self.assertEqual((body.distance, body.status), (2000 if n == 4 else 3000, oracle.status))
            self.assertEqual(body.trace.oracle.status, oracle.status)
            self.assertEqual(controller.c.state(n), oracle.status)
            self.assertFalse(body.active or body.trace.oracle.clear)
        self.assertEqual([e.op for e, _ in body.trace.history],
                         [Op.ATTACH, Op.SWITCH, Op.START, Op.DISABLE])

    def test_remount_interrupts_selection(self):
        self.assertEqual(replay(SETUP + ("attach",) + PATH), "unavailable")
        for group, words, mm in protection_histories():
            if group == "error-remount":
                with self.subTest(path=words):
                    expected = {"nack": "transfer_error", "deadline": "timeout", "callback": "out_of_tolerance"}
                    self.assertEqual(replay(words[:-1]), expected[words[-2]])
                    self.assertEqual(replay(words), "unavailable")

    def test_selected_row_limits_ready_even_on_retry(self):
        for group, words, mm in protection_histories():
            if group == "row-window":
                with self.subTest(path=words, mm=mm):
                    pulse = int(words[-2].split("-")[1])
                    accepted = {1000: 99 <= pulse <= 101, 2000: 103 <= pulse <= 105,
                                3000: 108 <= pulse <= 112, 5000: 404 <= pulse <= 416, None: 409 <= pulse <= 419}
                    want = "ready" if accepted[mm] else "out_of_tolerance"
                    self.assertEqual(replay(words, mm=mm), want)

    def test_bad_sd_disables_every_distance_including_usable_rows(self):
        # Load both consumers in one interpreter. The standalone evidence
        # script adds its parent to sys.path when run from the command line.
        from calibration_loading import calibration_file
        from readiness import adapter_inputs
        with patch.object(sys, "path", sys.path.copy()):
            from calibration_loading import test_evidence
        self.assertIs(test_evidence.sd_profile, adapter_inputs.sd_profile)
        self.assertIs(test_evidence.REJECTED, calibration_file.REJECTED)
        for name, inputs in REJECTED_FILES.items():
            with self.subTest(file=name):
                self.assertIs(test_evidence.select(**inputs), calibration_file.REJECTED)

        for group, words, mm in protection_histories():
            if group == "sd-qualification" and words[0] in (
                    "wrong-id-sd", "bad-pulse-sd", "duplicate-sd", *REJECTED_FILES, *SD_ONLY_FILES):
                with self.subTest(path=words, mm=mm):
                    self.assertEqual(replay(words, mm=mm), "unsupported")

    def test_idle_coverage_loss_and_pending_work_have_different_recovery(self):
        for group, words, mm in protection_histories():
            if group in ("idle-recovery", "work-recovery"):
                with self.subTest(path=words):
                    self.assertEqual(replay(words, mm=mm), "ready")
                    if group == "work-recovery":
                        self.assertEqual(replay(words[:words.index("focus_clear") - 1]), "unavailable")

    def test_stale_error_cannot_close_a_query_after_another_event(self):
        for op in ("clear", "tick", "stop", "ack", "foreign", "wrong_attempt", "wrong_query"):
            replay(SETUP + PATH[:-1] + (op, "tied_error", "callback"))

    def test_tick_ties_cannot_supply_positive_evidence(self):
        for pos, event in enumerate(PATH):
            with self.subTest(event=event):
                path = SETUP + PATH[:pos] + ("tick", "tied_" + event) + PATH[pos + 1:]
                self.assertEqual(replay(path), "pending")

    def test_tied_activation_cannot_replace_a_confirmed_query(self):
        self.assertEqual(replay(SETUP + PATH + ("short_ack", "tied_query")), "ready")

    def test_interleaved_switch_overtakes_callback(self):
        for callback in ("tied_callback", "late_callback"):
            replay(SETUP + PATH[:-1] + ("clear", callback, "callback"))

    def test_late_stop_after_activation(self):
        replay(SETUP + ("ack", ("query", 7), ("stop", 6), "copy", "callback"))

    def test_ack_overtaken_by_early_stop(self):
        replay(SETUP + (("stop", 6), ("ack", 5)) + PATH[1:])

    def test_multiple_copies_cannot_repair_the_query(self):
        for first in ("short", "copy", "under"):
            with self.subTest(first=first):
                self.assertEqual(replay(SETUP + PATH[:3] + (first, "copy", "callback")), "pending")

    def test_zero_id_callback_blocks_confirmation_until_a_new_query(self):
        for path in (PATH, QUEUED):
            with self.subTest(producer=path == QUEUED):
                rejected = SETUP + path[:-1] + (("callback", 0), "callback")
                self.assertEqual(replay(rejected), "pending")
                self.assertEqual(replay(rejected + PATH[2:]), "ready")

    def test_unsequenced_callback_is_terminal(self):
        for path in (PATH, QUEUED):
            with self.subTest(producer=path == QUEUED):
                rejected = SETUP + path[:-1] + ("missing", "callback")
                self.assertEqual(replay(rejected), "pending")
                self.assertEqual(replay(rejected + PATH[2:]), "ready")

    def test_unsequenced_callbacks_preserve_the_next_real_id(self):
        for path in (PATH, QUEUED):
            for token in ("foreign", "wrong_attempt", "wrong_query", "retired"):
                with self.subTest(path=path, token=token):
                    words = SETUP + path[:-1] + ((token, None), "callback")
                    self.assertEqual([e.seq for e in events(words)][-3:],
                                     [len(words) - 2, None, len(words) - 1])
                    self.assertEqual(replay(words), "ready")
            self.assertEqual(replay(SETUP + path[:-1] + ("missing",) + PATH[2:]), "ready")

    def test_third_retry_cannot_confirm(self):
        self.assertEqual(replay(SETUP + ("retry",) * 3 + PATH), "transfer_error")

    def test_generated(self):
        actual = run()
        self.assertEqual(actual, json.loads(REPORT.read_text()))

    def test_generated_gnu(self):
        if not NATIVE:
            reason = "use --native with the pinned GNU simulator and stock 3101"
            print(f"SKIP GNU readiness comparison ({reason})", flush=True)
            self.skipTest(reason)
        from evidence import verify_stock
        from native_controller import run_event
        from penf_emulator import ENGINE, IMAGE
        if not (ENGINE.is_file() and IMAGE.is_file()):
            reason = "missing GNU simulator or stock 3101"
            print(f"SKIP GNU readiness comparison ({reason})", flush=True)
            self.skipTest(reason)
        verify_stock()
        # A fresh simulator process has exactly these two variable inputs.
        # Cache only identical state/event pairs within this one build.
        cached = lru_cache(maxsize=None)(run_event)
        actual = run(cached)
        self.assertEqual(actual, json.loads(REPORT.read_text()))
        print(f"GNU rejected {actual['adapter_inputs']['zero_closures']} live zero-ID callbacks "
              "with finished=1, callback=0 and status pending.", flush=True)
        print(f"GNU readiness passed {cached.cache_info().misses} distinct calls.", flush=True)

        # Replay actual host inputs too. A malformed sample must reach
        # the controller before C4 discards the active request.
        from test_contract_oracle import Driver, compare_steps, editor_histories, recovery_histories, sd_histories
        driver = Driver(native=True)
        paths = steps = 0
        for base, group, events in chain(recovery_histories(), editor_histories(), sd_histories()):
            with self.subTest(group=group, base=base, path=events):
                paths += 1
                for want, actual in compare_steps(driver, base, events):
                    self.assertEqual(actual, (want, want))
                    steps += 1
        self.assertEqual((paths, steps), (613, 8032))
        print(f"GNU body passed {paths} recovery, editor and SD histories and {steps} host inputs.", flush=True)


REPORT = Path(__file__).with_name("readiness") / "coverage.json"
NATIVE = "--native" in sys.argv


def run(native=None):
    counts, results, digest = Counter(), Counter(), sha256()
    inputs = Counter()
    total = 0
    for group, words, mm in chain(((g, w, 2000) for g, w in histories()), lens_histories(),
                                  protection_histories()):
        counts[group] += 1
        total += len(words)
        results[replay(words, native, digest, inputs, mm)] += 1
    return dict(groups=dict(counts), histories=sum(counts.values()), events=total, adapter_inputs=dict(inputs),
                final=dict(results), sha256=digest.hexdigest())


if __name__ == "__main__":
    if NATIVE:
        sys.argv.remove("--native")
    unittest.main()
