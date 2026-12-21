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
      assert.equal(out.hidden, frame.status === 'Off');
      assert.equal(out.textContent, out.hidden ? '' : frame.label + frame.status);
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
find('toggle').click();
assert.equal(state.value, 'Focusing');
find('next').click();
assert.equal(out.textContent, 'SNAP 2.5 mFocusing');
clutch.value = 'Engaged';
clutch.onchange();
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
find('run').click();
assert(saved && find('manual').hidden);
console.log(JSON.stringify({count}));
