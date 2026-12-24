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
      assert.equal(pickerSource.textContent, frame.source === 'SD' ? 'TEST' : '');
      assert.equal(find('menuSource').textContent, pickerSource.textContent);
      assert.equal(frame.label.startsWith('SNAP TEST '), frame.source === 'SD' && frame.status !== 'Off');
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
      assert.equal(find('scale').hidden, ['Off','Unavailable','Turn off touch shutter','Turn off focus bracketing','Lens not supported'].includes(frame.status));
      assert.equal(find('event').textContent, frame.event);
      assert.equal(find('bank').textContent, frame.bank || 'A');
      assert.equal(find('history').children.length, frame.history.length);
      assert.equal(find('mode').textContent, out.hidden || warnings.includes(frame.status) ? frame.mode : 'SN');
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
assert.deepEqual(buttons.map(b => b.textContent), ['0.3 m','0.5 m','1.0 m','2.0 m','3.0 m','5.0 m','INF']);
assert.deepEqual(pickerValues.map(b => b.textContent), ['0.3','0.5','1','2','3','5','INF']);
assert.deepEqual(find('ticks').children.map(t => t.textContent), cameraLabels.strip);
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
let uiMs = 100;
Object.defineProperty(performance, 'now', {value: () => uiMs});
find('blockFocus').click();
assert.equal(lockNotice.textContent, 'AFL blocked');
const old = noticeGeneration;
const originalTimer = noticeTimer;
for (let i=0; i<3; ++i) {
  render();
  assert.equal(noticeGeneration, old);
  assert.equal(noticeTimer, originalTimer);
  assert.equal(out.textContent, 'SNAP 2.0 mFocusingAFL blocked');
}
uiMs += 900;
find('view').click();
assert.equal(noticeUntil, 1100);
uiMs += 100;
checkNotice(old);
assert(lockNotice.hidden);
find('blockButton').click();
checkNotice(old);
assert.equal(lockNotice.textContent, 'Button blocked');
assert.deepEqual(lockCatalogue, {focus:'AFL blocked', button:'Button blocked'});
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
restore({version:1,distance_mm:5000});
lens.value='Synthetic partial';
lens.onchange();
find('toggle').click();
assert.equal(out.textContent,'SNAP TEST 5.0 mFocusing');
buttons[4].click();
assert.equal(out.textContent,'SNAP TEST 5.0 mUnavailable');
assert.match(find('condition').textContent,/No calibration at 3\.0 m/);
function checkReplayIsolation(notice) {
  const manual = find('condition').textContent;
  assert.match(manual, notice);
  find('run').click();
  for (const index of frames.keys()) {
    showFrame(index);
    assert.doesNotMatch(find('condition').textContent, notice);
    assert.equal(state.value,frames[index].status);
  }
  find('run').click();
  assert.equal(find('condition').textContent,manual);
}
checkReplayIsolation(/No calibration at 3\.0 m/);
lens.value='Attached';
lens.onchange();
assert.equal(state.value,'Off');
assert.equal(find('condition').textContent,'Photo mode · Lens available');
assert.equal(millimeters[distance],5000);
assert(out.hidden && find('scale').hidden);
assert.equal(find('toggle').textContent,'Fn1 · Snap on/off');
for (const status of ['Focusing','Ready','Focus error','Timed out','Out of tolerance']) {
  find('toggle').click();
  if (status==='Timed out') find('expire').click();
  else if (status!=='Focusing') {
    outcome.value=status;
    find('hold').click();
    find('deliver').click();
  }
  assert.equal(state.value,status);
  lens.value='Synthetic partial';
  lens.onchange();
  assert.equal(state.value,'Unavailable');
  assert.match(find('condition').textContent,/Lens changed/);
  assert(!snapActive() && find('scale').hidden);
  if (status==='Focus error') checkReplayIsolation(/Lens changed/);
  assert.equal(find('feedback').textContent,'');
  lens.value='Attached';
  lens.onchange();
  assert.equal(state.value,'Off');
}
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
find('binding').value='Fn2';
find('indicator').checked=false;
find('preferences').onsubmit({preventDefault(){}});
assert.equal(binding,'Fn1');
assert(find('show').checked);
assert.equal(state.value,'Unavailable');
assert.equal(millimeters[distance],2000);
lens.value='Removed';
lens.onchange();
assert.equal(state.value,'Off');
const noRows = request;
find('next').click();
assert.equal(state.value,'Off');
assert.equal(millimeters[distance],2000);
assert.equal(request,noRows);
lens.value='Uncalibrated';
lens.onchange();
find('toggle').click();
assert.equal(state.value,'Lens not supported');
for (const value of ['Damaged SD', 'Bad file only']) {
  lens.value=value;
  lens.onchange();
  find('toggle').click();
  assert.equal(out.textContent,'SNAP 2.0 mLens not supported');
  assert.equal(find('menuSource').textContent,'');
  assert(buttons.every(button=>button.attributes['aria-disabled']==='true'));
  assert(!snapActive() && find('hold').disabled);
}
for (const fixture of ['Empty SD', 'Filtered SD', 'Bad file']) {
  lens.value=fixture;
  lens.onchange();
  assert.equal(state.value,'Off');
  find('toggle').click();
  assert.equal(out.textContent,'SNAP 2.0 mFocusing');
  assert.equal(find('menuSource').textContent,'');
  assert(pickerSource.hidden);
  assert(buttons.every(button=>button.attributes['aria-disabled']==='false'));
  find('toggle').click();
}
lens.value='Synthetic partial';
lens.onchange();
assert.equal(state.value,'Off');
assert(out.hidden);
find('toggle').click();
assert.equal(state.value,'Focusing');
find('toggle').click();
for (const missing of ['Removed','Uncalibrated']) {
  lens.value=missing;
  lens.onchange();
  restore({version:1,distance_mm:5000});
  find('keys').checked=true;
  find('menu').click();
  find('binding').value='None';
  find('indicator').checked=false;
  find('preferences').onsubmit({preventDefault(){}});
  assert.equal(binding,'None');
  assert(find('toggle').hidden && find('next').hidden);
  for (const id of ['toggle','next']) assert.equal(find(id).attributes['aria-keyshortcuts'],'');
  assert(!find('show').checked);
  assert.equal(state.value,'Off');
  assert.equal(millimeters[distance],2000);
  lens.value='Attached';
  lens.onchange();
  assert.equal(millimeters[distance],5000);
}
lens.value='Synthetic partial';
lens.onchange();
choose(5);
restore({version:1,distance_mm:3000});
assert.equal(millimeters[distance],2000);
find('restart').click();
lens.value='Attached';
lens.onchange();
assert.equal(millimeters[distance],3000);
for (const edit of ['assignment', 'enable', 'picker', 'change']) {
  choose(4);
  lens.value='Synthetic partial';
  lens.onchange();
  find('restart').click();
  assert.equal(millimeters[distance],2000);
  if (edit==='picker') {
    buttons[3].click();
  } else {
    find('menu').click();
    find('binding').value='Fn2';
    find('enabled').checked=edit==='enable';
    if (edit==='change') find('preset').value='2';
    find('preferences').onsubmit({preventDefault(){}});
    assert.equal(binding,'Fn2');
  }
  if (edit==='enable') {
    assert.equal(state.value,'Focusing');
    const activeRequest=request;
    buttons[3].click();
    assert.equal(request,activeRequest);
    find('toggle').click();
  }
  assert.equal(pendingRestore,edit==='change'?-1:4);
  lens.value='Attached';
  lens.onchange();
  assert.equal(millimeters[distance],edit==='change'?1000:3000);
}
for (const control of [touch, touchAF, bracket]) {
  lens.value='Removed';
  lens.onchange();
  restore({version:1,distance_mm:3000});
  control.checked=true;
  control.onchange();
  find('menu').click();
  find('enabled').checked=true;
  find('binding').value='Fn2';
  find('preferences').onsubmit({preventDefault(){}});
  assert.equal(state.value,'Unavailable');
  assert.equal(binding,'Fn2');
  assert(control.checked && pendingRestore===4);
  control.checked=false;
  control.onchange();
  lens.value='Attached';
  lens.onchange();
  assert.equal(millimeters[distance],3000);
}
choose(5);
lens.value='Uncalibrated';
lens.onchange();
find('restart').click();
assert.equal(millimeters[distance],2000);
lens.value='Attached';
lens.onchange();
assert.equal(millimeters[distance],5000);
lens.value='Synthetic partial';
lens.onchange();
restore({version:1,distance_mm:2000});
find('touchEvent').click();
assert.equal(state.value,'Off');
assert(missingSafety.checked);
missingSafety.checked=false;
missingSafety.onchange();
find('toggle').click();
assert.equal(state.value,'Focusing');
find('toggle').click();
for (const control of [missingSafety,pendingLens]) {
  control.checked=true;
  control.onchange();
  find('toggle').click();
  assert.equal(state.value,'Unavailable');
  lens.value='Attached';
  lens.onchange();
  assert.equal(state.value,'Off');
  find('sampleId').click();
  lens.value='Synthetic partial';
  lens.onchange();
  find('toggle').click();
  assert.equal(state.value,'Unavailable');
  assert.match(find('condition').textContent,/Missing input ID/);
  assert(find('sampleId').disabled && find('toggle').disabled && find('next').disabled);
  control.checked=false;
  control.onchange();
  assert.equal(state.value,'Unavailable');
  find('sampleId').click();
  assert.equal(state.value,'Off');
  find('toggle').click();
  assert.equal(state.value,'Focusing');
  find('toggle').click();
}
for (const [control,message] of [[touch,'Turn off touch shutter'], [touchAF,'Turn off touch shutter'],
                                 [missingSafety,'Unavailable'], [bracket,'Turn off focus bracketing'],
                                 [pendingLens,'Unavailable']]) {
  control.checked=true;
  control.onchange();
  find('toggle').click();
  assert.equal(out.textContent,'SNAP TEST 2.0 m'+message);
  assert(control.checked);
  control.checked=false;
  control.onchange();
  assert.equal(state.value,message==='Unavailable'?'Unavailable':'Off');
  if(message==='Unavailable') find('toggle').click();
  assert.equal(find('toggle').textContent,binding+' · Snap on/off');
  find('toggle').click();
  assert.equal(state.value,'Focusing');
  find('hold').click();
  control.checked=true;
  control.onchange();
  find('deliver').click();
  assert.equal(state.value,message);
  control.checked=false;
  control.onchange();
  assert.equal(state.value,message==='Unavailable'?'Unavailable':'Off');
  if(message==='Unavailable') find('toggle').click();
}
for(const [control,warning] of [[touch,'Turn off touch shutter'],[bracket,'Turn off focus bracketing']]){
  for(const [mount,mm,position] of [['Synthetic partial',3000,'Released'],
                                    ['Attached',2000,'Engaged'],['Attached',2000,'Unknown']]){
    lens.value='Attached';
    lens.onchange();
    choose(millimeters.indexOf(mm));
    lens.value=mount;
    lens.onchange();
    clutch.value=position;
    clutch.onchange();
    control.checked=true;
    control.onchange();
    find('toggle').click();
    assert.equal(state.value,warning);
    control.checked=false;
    control.onchange();
    assert.equal(state.value,'Off');
    assert(out.hidden && find('scale').hidden);
    assert.equal(millimeters[distance],mm);
    find('toggle').click();
    assert.equal(state.value,'Unavailable');
  }
  clutch.value='Released';
  lens.value='Uncalibrated';
  lens.onchange();
  control.checked=true;
  control.onchange();
  find('toggle').click();
  assert.equal(state.value,'Lens not supported');
  // Reproduce the warning left by a direct, non-Fn1 request.
  state.value=warning;
  render();
  control.checked=false;
  control.onchange();
  assert.equal(state.value,'Lens not supported');
  assert.equal(out.textContent,'SNAP 2.0 mLens not supported');
  assert(!snapActive());
}
lens.value='Synthetic partial';
lens.onchange();
for(const other of [bracket,touchAF,pendingLens,missingSafety]){
  touch.checked=true;
  touch.onchange();
  find('toggle').click();
  other.checked=true;
  other.onchange();
  touch.checked=false;
  touch.onchange();
  const sticky=other===pendingLens || other===missingSafety;
  assert.equal(state.value,sticky?'Unavailable':other===bracket?'Turn off focus bracketing':'Turn off touch shutter');
  other.checked=false;
  other.onchange();
  assert.equal(state.value,sticky?'Unavailable':'Off');
  if(sticky) find('toggle').click();
}
find('toggle').click();
find('touchEvent').click();
assert.equal(state.value,'Unavailable');
find('run').click();
assert(saved && find('manual').hidden);
console.log(JSON.stringify({count}));
