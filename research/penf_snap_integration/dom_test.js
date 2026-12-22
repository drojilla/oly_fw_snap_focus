const assert = require('node:assert/strict');
let count = 0;
assert(saved && !find('replay').hidden && find('manual').hidden);
for (const name of names) {
  scenario.value = name;
  scenario.onchange();
  for (const [index, frame] of frames.entries()) {
    if (index) find('forward').click();
    assert.equal(Number(progress.value), index);
    for (const view of ['lcd', 'evf']) {
      if (preview.dataset.view !== view) find('view').click();
      assert.equal(preview.dataset.view, view);
      assert.equal(picker.hidden, !frame.picker);
      assert.equal(frame.available.length, 7);
      assert.equal(picker.dataset.kind, frame.picker || '');
      if (frame.picker === 'strip') {
        assert.equal(frame.cursor, frame.mm);
        assert(frame.available[millimeters.indexOf(frame.cursor)]);
      }
      for (let i=0; i<7; ++i) {
        for (const node of [pickerValues[i],buttons[i],find('preset').options[i]]) {
          assert.equal(node.attributes['aria-disabled'], String(!frame.available[i]));
        }
        assert.equal(pickerValues[i].attributes['aria-current'],
                     String(!!frame.picker && frame.cursor===millimeters[i]));
      }
      assert.equal(out.hidden, frame.status === 'Off');
      const notice = frame.notice || '';
      assert.equal(lockNotice.hidden, !notice);
      assert.equal(lockNotice.dataset.asset, notice);
      assert.equal(out.textContent, out.hidden ? '' : frame.label + frame.status +
                   (notice.startsWith('icon-') ? '' : notice));
      assert.equal(out.dataset.ready, String(frame.status === 'Ready'));
      assert.equal(find('scale').dataset.ready, out.dataset.ready);
      assert.equal(find('scale').hidden, ['Off', 'Unavailable'].includes(frame.status));
      assert.equal(find('event').textContent, frame.event);
      assert.equal(find('bank').textContent, frame.bank || 'A');
      assert.equal(find('history').children.length, frame.history.length);
      assert.equal(find('mode').textContent, out.hidden || frame.status === 'Unavailable' ? frame.mode : 'SN');
      count++;
    }
    find('view').click();
  }
  if (frames.length > 1) {
    find('back').click();
    assert.equal(Number(progress.value), frames.length - 2);
  }
}
find('run').click();
assert(!saved && !find('manual').hidden && find('replay').hidden);
assert.deepEqual(millimeters, [300, 500, 1000, 2000, 3000, 5000, null]);
assert.deepEqual(buttons.map(b => b.textContent), ['0.3 m','0.5 m','1.0 m','2.0 m','3.0 m','5.0 m','∞']);
assert.equal(millimeters[distance], 2000);
for (const mm of [3000, 5000, null, 300, 500, 1000, 2000]) {
  find('next').click();
  find('restart').click();
  assert.equal(state.value, 'Off');
  assert.equal(millimeters[distance], mm);
}
for (const mm of [1500, 2500, 3500]) {
  restore({version: 1, distance_mm: mm});
  assert.equal(millimeters[distance], 2000);
}
find('toggle').click();
assert.equal(state.value, 'Focusing');
assert.equal(lockLanguage.options.length, 34);
let uiMs = 100;
Object.defineProperty(performance, 'now', {value: () => uiMs});
find('blockFocus').click();
assert.equal(lockNotice.textContent, 'AFL blocked');
const old = noticeGeneration;
uiMs += 900;
find('view').click();
assert.equal(noticeUntil, 1100);
uiMs += 100;
checkNotice(old);
assert(lockNotice.hidden);
find('blockButton').click();
checkNotice(old);
assert.equal(lockNotice.textContent, 'Button blocked');
assert.deepEqual(Object.keys(lockCatalogue).sort(), ['enu', 'esp', 'jpn']);
for (let mode = 0; mode < 34; ++mode) {
  lockLanguage.value = String(mode);
  lockLanguage.onchange();
  assert(lockNotice.hidden);
  const [focus, button] = mode === 0 ? ['AFL無効', 'ボタン無効'] :
                          mode === 4 ? ['AFL bloqueado', 'Botón bloqueado'] :
                                       ['AFL blocked', 'Button blocked'];
  find('blockFocus').click();
  assert.equal(lockNotice.textContent, focus);
  find('blockButton').click();
  assert.equal(lockNotice.textContent, button);
}
const spanish = lockMenus[4];
lockMenus[4] = {...spanish, tag: 'enu'};
for (const mode of ['34', '4']) {
  lockLanguage.value = mode;
  lockLanguage.onchange();
  assert(lockNotice.hidden);
  find('blockFocus').click();
  assert(!lockNotice.hidden);
  assert.equal(lockNotice.textContent, 'AFL blocked');
  find('blockButton').click();
  assert(!lockNotice.hidden);
  assert.equal(lockNotice.textContent, 'Button blocked');
}
lockMenus[4] = spanish;
lockLanguage.value = '1';
find('blockFocus').click();
find('next').click();
assert(lockNotice.hidden);
assert.equal(out.textContent, 'SNAP 3.0 mFocusing');
clutch.value = 'Engaged';
clutch.onchange();
const beforeNext = request;
find('next').click();
assert.equal(out.textContent, 'SNAP 5.0 mUnavailable');
assert.equal(request, beforeNext);
clutch.value = 'Released';
clutch.onchange();
assert.equal(state.value, 'Unavailable');
const beforeDismiss = request;
find('toggle').click();
assert.equal(state.value, 'Off');
assert.equal(request, beforeDismiss);
find('toggle').click();
assert.equal(state.value, 'Focusing');
assert.equal(request, beforeDismiss + 1);
clutch.value = 'Engaged';
clutch.onchange();
assert.equal(find('toggle').textContent, 'Fn1 · Dismiss notice');
find('toggle').click();
assert.equal(state.value, 'Off');
assert.equal(request, beforeDismiss + 2);
restore({version:1,distance_mm:2000});
find('toggle').click();
find('hold').click();
lens.value='Synthetic partial';
lens.onchange();
find('deliver').click();
assert.equal(state.value,'Unavailable');
find('toggle').click();
find('toggle').click();
for (const mm of [5000, null, 1000, 2000]) {
  const before = request;
  find('next').click();
  assert.equal(state.value,'Focusing');
  assert.equal(millimeters[distance],mm);
  assert.equal(request,before + 1);
}
find('menu').click();
find('preset').value='0';
find('preferences').onsubmit({preventDefault(){}});
assert.equal(state.value,'Unavailable');
assert.equal(millimeters[distance],2000);
lens.value='Removed';
lens.onchange();
const noRows = request;
find('next').click();
assert.equal(state.value,'Unavailable');
assert.equal(millimeters[distance],2000);
assert.equal(request,noRows);
find('run').click();
assert(saved && find('manual').hidden);
console.log(JSON.stringify({count}));
