"""Exercise the file-free console, display projection and report safeguards."""

from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import verify

from evidence import hsl_sources, summary
from lab import DEMO, Lab, describe
from preview import REVISION, SOURCE, display_checks, original, replace_once
from verify import compare, write_report


class Console(unittest.TestCase):
    def test_demo_covers_all_display_states(self):
        lab = Lab()
        for command in DEMO:
            lab.step(command)
        self.assertEqual(len(lab.frames), len(DEMO) + 1)
        self.assertEqual(set(frame["status"] for frame in lab.frames),
                         {"Off", "Focusing", "Unavailable", "Ready", "Timed out",
                          "Focus error", "Out of tolerance"})
        self.assertEqual((lab.body.distance, lab.body.assigned, lab.body.status), (2000, False, "off"))
        self.assertEqual(lab.replay(), {"Interactive session": lab.frames})

    def test_first_sample_after_stop(self):
        lab = Lab()
        states = [lab.step(cmd)["status"] for cmd in ("fn1", "ack", "sample", "stop", "sample")]
        self.assertEqual(states, ["Focusing"] * 4 + ["Ready"])

    def test_unavailable_lens_needs_fresh_clearance(self):
        lab = Lab()
        lab.step("fn1")
        self.assertEqual(lab.step("remove")["status"], "Unavailable")
        with self.assertRaises(ValueError):
            lab.step("clear")
        lab.step("attach")
        self.assertEqual(lab.step("fn1")["status"], "Unavailable")
        lab.step("clear")
        self.assertEqual(lab.step("fn1")["status"], "Off")
        self.assertEqual(lab.step("fn1")["status"], "Focusing")
        self.assertEqual(lab.step("manual")["status"], "Unavailable")

    def test_setup_after_restart(self):
        lab = Lab()
        lab.step("restart")
        self.assertIn("passed through", lab.step("fn1")["event"])
        self.assertIn("Editing", lab.step("setup")["event"])
        for command in ("up", "right", "ok"):
            lab.step(command)
        # The grey default distance is unchanged. Shortcut edits work in both directions.
        self.assertTrue(lab.body.assigned)
        self.assertFalse(lab.body.store.record)
        self.assertEqual(lab.body.status, "off")
        for command in ("setup", "up", "right", "ok"):
            lab.step(command)
        self.assertFalse(lab.body.assigned)
        self.assertFalse(lab.body.store.record)
        self.assertEqual(lab.body.status, "off")
        for key in ("fn1", "fn2"):
            self.assertIn("passed through", lab.step(key)["event"])
        for command in ("attach", "setup", "up", "right", "ok"):
            lab.step(command)
        self.assertTrue(lab.body.assigned)
        lab.step("clear")
        self.assertEqual(lab.step("fn1")["status"], "Focusing")

    def test_invalid_steps_are_not_recorded(self):
        lab = Lab()
        for cmd in ("ack", "retry", "move", "miss", "bad", ""):
            with self.assertRaises(ValueError):
                lab.step(cmd)
        self.assertEqual(len(lab.frames), 1)
        lab.step("fn1")
        with self.assertRaises(ValueError):
            lab.step("sample")
        lab.step("ack")
        with self.assertRaises(ValueError):
            lab.step("ack")
        self.assertEqual(len(lab.frames), 3)

    def test_infinity_description(self):
        lab = Lab()
        self.assertIn("2.0 m", describe(lab.frames[0]))
        for _ in range(3):
            row = lab.step("fn2")
        self.assertIsNone(row["mm"])
        self.assertIn("INF", describe(row))

    def test_lens_swap_closes_strip_and_greys_menu(self):
        lab = Lab()
        for cmd in ("strip", "fn1", "fn2"):
            frame = lab.step(cmd)
        self.assertEqual((frame["picker"], frame["cursor"]), ("strip", 2000))
        swapped = lab.step("unknown")
        self.assertNotIn("picker", swapped)
        self.assertEqual(swapped["status"], "Unavailable")
        self.assertFalse(any(swapped["available"]))
        lab.step("clear")
        self.assertEqual(lab.step("distance")["picker"], "menu")
        self.assertIn("grey", lab.step("right")["event"])
        self.assertEqual(lab.step("ok")["status"], "Unavailable")

    def test_non_photo_inputs_pass_through(self):
        lab = Lab()
        for ctx in ("hsl", "playback", "video", "sleep"):
            lab.step(ctx)
            self.assertIn("passed through", lab.step("fn1")["event"])
            self.assertFalse(lab.body.active)


class Projection(unittest.TestCase):
    @unittest.skipUnless(shutil.which("node"), "Node.js required for the standalone DOM")
    def test_strip_mockup_skips_gaps_and_keeps_stock_controls_after_withdrawal(self):
        page = (verify.ROOT / SOURCE).with_name("snap-flow.html")
        html = page.read_text()
        self.assertIn('<option value="14">Panasonic Lumix G 14 mm f/2.5 II (H-H014A)</option>', html)
        script = html.split("<script>")[1].split("</script>")[0]
        setup = """
const assert = require('node:assert/strict');
document.getElementById = id => document.querySelector('#' + id);
document.createElement = () => ({...makeElement(), classList: {toggle(){}}});
const strip = document.getElementById('strip');
strip.insertBefore = item => strip.append(item);
strip.classList = {toggle(){}};
let lastLog;
document.getElementById('log').prepend = item => { lastLog = item.textContent };
document.getElementById('numbers').replaceChildren = function(...items){this.children = items};
document.getElementById('lens').value = 'partial';
let pending;
const setTimeout = fn => pending = fn;
const clearTimeout = fn => {if (pending === fn) pending = null};
"""
        checks = """
assert.equal(lastLog, 'Snap off at 2.0 m. Press Fn1 to start.');
assert.deepEqual(choices.map(c => c.textContent), ['0.3','0.5','1','2','3','5','INF']);
assert.deepEqual(menuEntries.map(c => c.textContent), cameraLabels.strip);
assert.equal(byId('stripUnit').textContent, 'm');
for (const [value, heading] of [['17', 'SNAP'], ['17sd', 'SNAP TEST']]) {
  byId('lens').onchange({target:{value}});
  for (const [i, expected] of ['0.3 m','0.5 m','1.0 m','2.0 m','3.0 m','5.0 m','INF'].entries()) {
    menuEntries[i].click();
    byId('fn1').click();
    byId('fn2').click();
    assert.equal(byId('snap').textContent, heading);
    assert.equal(byId('distance').textContent, expected);
    assert.equal(choices[i].attributes['aria-current'], true);
    byId('fn1').click();
  }
}
byId('lens').onchange({target:{value:'partial'}});
menuEntries[5].click();
byId('fn1').click();
assert.deepEqual([state, selected], ['Focusing', 5]);
menuEntries[4].click();
assert.equal(byId('range').textContent, 'Unavailable · No calibration at 3.0 m');
byId('lens').onchange({target:{value:'17'}});
assert.deepEqual([state, selected, notice, pending], ['Off', 5, '', null]);
assert(byId('snap').hidden && byId('zone').hidden);
assert.equal(byId('status').textContent, '');
for (const status of ['Focusing', 'Ready']) {
  byId('fn1').click();
  if (status === 'Ready') pending();
  assert.equal(state, status);
  byId('lens').onchange({target:{value:'partial'}});
  assert.deepEqual([state, notice, pending], ['Unavailable', 'Lens changed', null]);
  byId('lens').onchange({target:{value:'17'}});
  assert.equal(state, 'Off');
}
byId('lens').onchange({target:{value:'partial'}});
menuEntries[3].click();
byId('fn1').click();
byId('fn2').click();
assert.equal(byId('snap').textContent,'SNAP TEST');
assert(!byId('menuSource').hidden && !byId('stripSource').hidden);
for (const [direction, expected] of [['Up',5], ['Down',2], ['Down',1]]) {
  byId('rear' + direction).click();
  assert.deepEqual([state, selected, stripOpen], ['Focusing', expected, true]);
  assert.equal(choices[cursor].attributes['aria-disabled'], false);
}
const timer = pending;
for (let i=0; i<3; ++i) {
  render();
  assert.equal(pending, timer);
  assert.deepEqual([state, selected, stripOpen], ['Focusing', 1, true]);
}
byId('rearDown').click();
assert.equal(pending, timer);
timer();
byId('rearDown').click();
assert.deepEqual([state, selected, stripOpen], ['Ready', 1, true]);
byId('rearUp').click();
menuEntries[4].click();
assert.deepEqual([state, selected, stripOpen, pending], ['Unavailable', 2, false, null]);
const evBefore = evTenths;
byId('rearUp').click();
assert.equal(evTenths, evBefore + 3);
byId('lens').onchange({target:{value:'14'}});
byId('fn2').click();
byId('rearDown').click();
assert.deepEqual([state, selected, stripOpen, pending], ['Off', 2, false, null]);
assert(!strip.hidden && choices.every(c => c.attributes['aria-disabled'] && !c.attributes['aria-current']));
byId('fn1').click();
assert.equal(byId('status').textContent,'Lens not supported');
for (const value of ['17damaged', 'badfileonly']) {
  byId('lens').onchange({target:{value}});
  byId('fn1').click();
  assert.equal(byId('status').textContent,'Lens not supported');
  assert.deepEqual([lens.presets.size, active(), pending], [0, false, null]);
  assert(byId('menuSource').hidden && byId('stripSource').hidden);
  assert([...choices, ...menuEntries].every(row => row.attributes['aria-disabled']));
}
for (const value of ['17empty', '17filtered', '17badfile']) {
  byId('lens').onchange({target:{value}});
  assert.equal(state,'Off');
  byId('fn1').click();
  byId('fn2').click();
  assert.deepEqual([state, selected, stripOpen, lens.source], ['Focusing', 2, true, 'BIN']);
  assert.equal(byId('snap').textContent,'SNAP');
  assert(byId('menuSource').hidden && byId('stripSource').hidden);
  assert([...choices, ...menuEntries].every(row => !row.attributes['aria-disabled']));
  byId('fn1').click();
}
byId('lens').onchange({target:{value:'17'}});
assert.equal(state, 'Off');
assert.equal(byId('status').textContent, '');
for (const id of ['missingSafety', 'pendingLens']) {
  byId(id).checked = true;
  byId(id).onchange();
  byId('fn1').click();
  assert.equal(state, 'Unavailable');
  byId('lens').onchange({target:{value:'partial'}});
  assert.equal(state, 'Off');
  byId('sampleId').click();
  byId('lens').onchange({target:{value:'17'}});
  byId('fn1').click();
  assert.deepEqual([state, notice, pending], ['Unavailable', 'Missing input ID', null]);
  assert(byId('sampleId').disabled && byId('fn1').disabled && byId('fn2').disabled);
  byId(id).checked = false;
  byId(id).onchange();
  assert.equal(state, 'Unavailable');
  byId('sampleId').click();
  assert.equal(state, 'Off');
  byId('fn1').click();
  assert.equal(state, 'Focusing');
  byId('fn1').click();
}
byId('missingSafety').checked = true;
byId('missingSafety').onchange();
assert.equal(state, 'Off');
byId('missingSafety').checked = false;
byId('missingSafety').onchange();
byId('fn1').click();
assert.equal(state, 'Focusing');
byId('fn1').click();
assert(byId('menuSource').hidden && byId('stripSource').hidden);
byId('lens').onchange({target:{value:'17sd'}});
assert.equal(byId('snap').textContent,'SNAP TEST');
assert.equal(lens.presets.size,7);
assert(!byId('menuSource').hidden && !byId('stripSource').hidden);
menuEntries[5].click();
byId('lens').onchange({target:{value:'14'}});
byId('restart').click();
assert.deepEqual([state, selected, pendingRestore], ['Off', 2, 5]);
byId('restart').click();
byId('lens').onchange({target:{value:'17sd'}});
assert.deepEqual([state, selected, pendingRestore], ['Off', 5, undefined]);
menuEntries[4].click();
byId('lens').onchange({target:{value:'partial'}});
byId('restart').click();
assert.equal(lastLog, 'Restarted at 2.0 m. Waiting for a profile with 3.0 m.');
menuEntries[4].click();
assert.deepEqual([state, selected, pendingRestore], ['Unavailable', 2, 3]);
byId('fn1').click();
byId('fn1').click();
pending();
assert.deepEqual([state, selected, pendingRestore], ['Ready', 2, 3]);
byId('fn1').click();
byId('lens').onchange({target:{value:'17'}});
assert.deepEqual([state, selected, pendingRestore], ['Off', 3, undefined]);
byId('lens').onchange({target:{value:'partial'}});
byId('restart').click();
menuEntries[3].click();
assert.deepEqual([state, selected, pendingRestore], ['Off', 2, 3]);
byId('fn1').click();
const fallbackTimer = pending;
menuEntries[3].click();
assert.equal(pending, fallbackTimer);
pending();
menuEntries[3].click();
assert.deepEqual([state, selected, pendingRestore], ['Ready', 2, 3]);
byId('fn1').click();
byId('lens').onchange({target:{value:'17'}});
assert.deepEqual([state, selected, pendingRestore], ['Off', 3, undefined]);
byId('lens').onchange({target:{value:'partial'}});
byId('restart').click();
menuEntries[2].click();
byId('lens').onchange({target:{value:'17'}});
assert.deepEqual([state, selected, pendingRestore], ['Off', 1, undefined]);
for (const id of ['touch', 'touchAF', 'bracket']) {
  menuEntries[3].click();
  byId('lens').onchange({target:{value:'14'}});
  byId(id).checked=true;
  menuEntries[3].click();
  assert.equal(byId('status').textContent,'Unavailable');
  assert(!active() && byId(id).checked);
  byId(id).checked=false;
  byId('fn1').click();
  byId('lens').onchange({target:{value:'17'}});
}
for(const [id, text] of [['touch','Turn off touch shutter'], ['touchAF','Turn off touch shutter'],
                       ['missingSafety','Unavailable'], ['bracket','Turn off focus bracketing'],
                       ['pendingLens','Unavailable']]){
  byId(id).checked=true;
  byId('fn1').click();
  assert.equal(byId('status').textContent,text);
  assert(byId(id).checked && !active());
  byId(id).checked=false;
  byId(id).onchange();
  assert.equal(state,text==='Unavailable'?'Unavailable':'Off');
  if (text==='Unavailable') byId('fn1').click();
  assert.equal(byId('fn1Action').textContent,'Snap on/off');
  byId('fn1').click();
  assert.equal(state,'Focusing');
  pending();
  byId(id).checked=true;
  byId(id).onchange();
  assert(!active() && byId('zone').hidden && byId('scale').hidden);
  assert.equal(byId('status').textContent,text);
  byId(id).checked=false;
  byId(id).onchange();
  assert.equal(state,text==='Unavailable'?'Unavailable':'Off');
  if (text==='Unavailable') byId('fn1').click();
}
for (const [id,warning] of [['touch','Turn off touch shutter'],['bracket','Turn off focus bracketing']]) {
  byId('lens').onchange({target:{value:'17'}});
  menuEntries[4].click();
  byId('lens').onchange({target:{value:'partial'}});
  byId(id).checked=true;
  byId(id).onchange();
  byId('fn1').click();
  assert.equal(byId('status').textContent,warning);
  byId(id).checked=false;
  byId(id).onchange();
  assert.deepEqual([state, notice, selected, pending], ['Off', '', 3, null]);
  assert.equal(byId('fn1Action').textContent,'Snap on/off');
  byId('fn1').click();
  assert.equal(byId('range').textContent,'Unavailable · No calibration at 3.0 m');
  byId('lens').onchange({target:{value:'14'}});
  byId(id).checked=true;
  byId(id).onchange();
  byId('fn1').click();
  assert.equal(byId('status').textContent,'Lens not supported');
  // Model the initial non-Fn1 refusal on the same empty mount.
  unavailable(warning);
  byId(id).checked=false;
  byId(id).onchange();
  assert.equal(byId('status').textContent,'Lens not supported');
  assert(!active() && !pending && byId('zone').hidden);
}
byId('lens').onchange({target:{value:'17'}});
for (const other of ['bracket','touchAF','missingSafety','pendingLens']) {
  byId('fn1').click();
  for (const id of ['touch',other,'touch']) {
    byId(id).checked=!byId(id).checked;
    byId(id).onchange();
  }
  const sticky=['missingSafety','pendingLens'].includes(other);
  assert.equal(byId('status').textContent,sticky?'Unavailable':
    other==='bracket'?'Turn off focus bracketing':'Turn off touch shutter');
  byId(other).checked=false;
  byId(other).onchange();
  assert.equal(state,sticky?'Unavailable':'Off');
  if (sticky) byId('fn1').click();
}
for (const id of ['touchEvent', 'touchIcon', 'touchEnd']) {
  byId(id).click();
  assert.equal(state, 'Off');
  assert(byId('missingSafety').checked);
  byId('missingSafety').checked=false;
  for (const ready of [false, true]) {
    byId('fn1').click();
    if (ready) pending();
    byId(id).click();
    assert(!active() && !pending && byId('zone').hidden && byId('scale').hidden);
    assert.equal(byId('status').textContent, 'Unavailable');
    byId('missingSafety').checked=false;
    byId('missingSafety').onchange();
    assert.equal(state,'Unavailable');
    byId('fn1').click();
  }
}
"""
        code = "\n".join([(verify.HERE / "dom.js").read_text(), setup, script, checks])
        subprocess.run(["node", "-"], input=code, text=True, check=True, timeout=20)

    @unittest.skipUnless(shutil.which("node"), "Node.js required for the standalone DOM")
    def test_standalone_fn1_dismisses_without_preview_substitutions(self):
        if not (verify.ROOT / SOURCE).exists():
            self.skipTest("Local prototype absent")
        script = original().split("<script>")[1].split("</script>")[0]
        checks = """
const assert = require('node:assert/strict');
for (const released of [false, true]) {
  find('restart').click();
  clutch.value = 'Engaged';
  clutch.onchange();
  find('toggle').click();
  if (released) {
    clutch.value = 'Released';
    clutch.onchange();
  }
  assert.equal(state.value, 'Unavailable');
  assert.equal(find('toggle').textContent, 'Fn1 · Dismiss notice');
  const before = request;
  find('toggle').click();
  assert.equal(state.value, 'Off');
  assert.equal(request, before);
  find('toggle').click();
  assert.equal(state.value, released ? 'Focusing' : 'Unavailable');
  assert.equal(request, before + 1);
}
for (const control of [touch, bracket]) {
  find('restart').click();
  lens.value='Removed';
  lens.onchange();
  control.checked=true;
  control.onchange();
  find('toggle').click();
  assert.equal(state.value,'Unavailable');
  control.checked=false;
  control.onchange();
  assert.equal(state.value,'Unavailable');
  assert.equal(find('toggle').textContent,'Fn1 · Dismiss notice');
}
// An input pending delivery must not become a state transition on repaint.
touch.checked = bracket.checked = false;
lens.value = 'Attached';
find('restart').click();
find('toggle').click();
const before = request;
clutch.value = 'Engaged';
render();
assert.deepEqual([state.value, request], ['Focusing', before]);
clutch.onchange();
assert.deepEqual([state.value, request], ['Unavailable', before+1]);
"""
        code = "\n".join([(verify.HERE / "dom.js").read_text(), script, checks])
        subprocess.run(["node", "-"], input=code, text=True, check=True, timeout=20)

    def test_embedded_session_replay(self):
        page = verify.ROOT / SOURCE
        if not page.exists():
            self.skipTest("Local prototype absent")
        subprocess.run([sys.executable, "-B", page.with_name("replay.py"), verify.FOCUS],
                       check=True, capture_output=True)

    def test_all_presets_and_statuses(self):
        screens = display_checks()
        self.assertEqual(len(screens), 7)
        for group in screens.values():
            self.assertEqual(len(group), 10)
            self.assertEqual(sum(f["status"] == "Ready" for f in group), 1)
            self.assertEqual(group[0]["label"], "")
            self.assertEqual(len({f["label"] for f in group[1:]}), 1)
            self.assertEqual(group[-1]["status"], "Unavailable")

    def test_default_page_comes_from_the_checkout_without_git(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / SOURCE
            path.parent.mkdir(parents=True)
            data = b"<html>Local preview</html>"
            path.write_bytes(data)
            with patch("preview.ROOT", Path(temp)), patch("preview.UI_HASH", verify.digest(data)):
                self.assertEqual(original(), data.decode())
                path.write_bytes(data + b"\n")
                with self.assertRaisesRegex(ValueError, "Expected"):
                    original()
                path.unlink()
                with self.assertRaisesRegex(ValueError, "Missing local UI"):
                    original()

    def test_ui_rejects_modified_source_before_rendering(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "local.html"
            path.write_text("<html>Different UI</html>")
            with self.assertRaises(ValueError):
                original(path)

    def test_unique_template_replacement(self):
        self.assertEqual(replace_once("abc", "b", "B"), "aBc")
        for text in ("aa", "abb"):
            with self.assertRaises(ValueError):
                replace_once(text, "b", "B")


class Reports(unittest.TestCase):
    def test_requested_browser_requires_the_page(self):
        with patch("verify.render", side_effect=verify.MissingUI()), patch("verify.check_page") as browser:
            with self.assertRaisesRegex(ValueError, "--browser"):
                verify.run(browser=Path("unused"), log=lambda _: None)
        browser.assert_not_called()

    def test_missing_local_ui_skips_only_rendering(self):
        messages = []
        with tempfile.TemporaryDirectory() as temp, patch("preview.ROOT", Path(temp)), \
                patch("verify.check_dom") as dom, patch("verify.check_page") as browser:
            result = verify.run(log=messages.append)["offline"]
        dom.assert_not_called()
        browser.assert_not_called()
        screen = result["display"]
        self.assertEqual(screen["status"], "skipped")
        self.assertIn(REVISION, screen["reason"])
        self.assertTrue(any("skipped" in message and "--source" in message for message in messages))
        self.assertNotIn("views", screen)
        self.assertNotIn("sha256", screen)
        self.assertGreater(screen["frames"], 0)
        self.assertEqual(screen["scenarios"], summary(verify.all_scenarios()))
        self.assertGreater(result["traces"]["events"], 0)
        self.assertTrue(result["routing"])

    def test_skip_preserves_frame_and_controller_checks(self):
        with tempfile.TemporaryDirectory() as temp, patch("preview.ROOT", Path(temp)):
            display, page = verify.check_screen({"session": [1]}, False, None)
        self.assertIsNone(page)
        expected = dict(display=dict(frames=1, scenarios=summary({"session": [1]}),
                                     views=2, sha256="unavailable"), traces=12)
        actual = dict(display=display, traces=12)
        verify.compare_section(actual, expected, "model")
        with self.assertRaisesRegex(AssertionError, "model.display.scenarios"):
            verify.compare_section(dict(actual, display=dict(display, scenarios={})), expected, "model")
        with self.assertRaisesRegex(AssertionError, "model.traces"):
            verify.compare_section(dict(actual, traces=11), expected, "model")

    def test_page_read_error_does_not_skip_rendering(self):
        with patch("preview.Path.read_bytes", side_effect=PermissionError), self.assertRaises(PermissionError):
            verify.check_screen({}, False, None)

    def test_explicit_missing_or_modified_ui_is_still_an_error(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "missing.html"
            with self.assertRaises(FileNotFoundError):
                verify.check_screen({}, False, path)
            path.write_text("<html>Different UI</html>")
            with self.assertRaisesRegex(ValueError, "Expected"):
                verify.check_screen({}, False, path)

    def test_preserve_existing_output(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "test.json"
            write_report(path, {"a": 1})
            before = path.read_bytes()
            with self.assertRaises(FileExistsError):
                write_report(path, {"b": 2})
            self.assertEqual(path.read_bytes(), before)

    def test_compare_reports_names_mismatched_paths(self):
        with self.assertRaisesRegex(AssertionError, r"case\.data\.x"):
            compare({"data": {"x": 1}}, {"data": {"x": 2}}, "case")
        with self.assertRaisesRegex(AssertionError, "missing"):
            compare({}, {"missing": 1}, "case")

    def test_canonical_rows(self):
        self.assertEqual(summary([{"b": 1, "a": 2}]), summary([{"a": 2, "b": 1}]))
        self.assertNotEqual(summary([1, 2]), summary([2, 1]))
        with self.assertRaises(ValueError):
            summary([float("nan")])

    def test_hsl_manifest(self):
        self.assertEqual(len(hsl_sources()), 24)


if __name__ == "__main__":
    unittest.main()
