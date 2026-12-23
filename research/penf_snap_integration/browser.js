// Injected only into a disposable local browser check.
(() => {
  const report = document.createElement('pre');
  report.id = 'integration-check';
  const check = (ok, what) => {
    if (!ok) throw Error(what + ' in ' + scenario.value + ' at ' + progress.value);
  };
  const onscreen = element => {
    const {left, top, right, bottom} = element.getBoundingClientRect();
    const screen = document.querySelector('.screen').getBoundingClientRect();
    return left >= screen.left && top >= screen.top && right <= screen.right && bottom <= screen.bottom;
  };
  try {
    let count = 0;
    check(saved && !find('replay').hidden && find('manual').hidden, 'Initial mode');
    const replayStyle = getComputedStyle(find('run'));
    check(replayStyle.backgroundColor === 'rgb(47, 74, 53)' &&
          replayStyle.color === 'rgb(148, 229, 165)', 'Expanded replay colours');
    for (const name of names) {
      scenario.value = name;
      scenario.dispatchEvent(new Event('change'));
      for (let i = 0; i < frames.length; ++i) {
        const f = frames[i];
        if (i) find('forward').click();
        check(Number(progress.value) === i, 'Next frame');
        for (const view of ['lcd', 'evf']) {
          if (preview.dataset.view !== view) find('view').click();
          check(preview.dataset.view === view, 'View selection');
          check(picker.hidden === !f.picker, 'Distance controls');
          if (f.picker) {
            check(pickerSource.textContent === (f.source==='SD'?'TEST':''), 'Source mark');
            check(pickerSource.hidden || onscreen(pickerSource), 'TEST bounds');
            check(picker.dataset.kind === f.picker && onscreen(picker), 'Picker bounds');
            if (f.picker === 'strip') {
              check(f.cursor === f.mm && f.available[millimeters.indexOf(f.cursor)], 'Live distance');
            }
            for (const [j, item] of pickerValues.entries()) {
              check(onscreen(item) && item.getAttribute('aria-current') === String(millimeters[j]===f.cursor),
                    'Distance cursor');
              const grey = !f.available[j];
              check(item.getAttribute('aria-disabled') === String(grey), 'Lens row');
              if (grey) {
                const [r,g,b] = getComputedStyle(item).color.match(/\d+/g).map(Number);
                check(Math.max(r,g,b)-Math.min(r,g,b) <= 10 && r < 190, 'Grey distance');
              }
            }
          }
          check(out.hidden === (f.status === 'Off'), 'Indicator visibility');
          check(out.dataset.ready === String(f.status === 'Ready'), 'Ready flag');
          const colour = f.status === 'Ready' ? 'rgb(135, 244, 170)' :
                         f.status === 'Focusing' || f.status === 'Off' ? 'rgb(255, 212, 124)' :
                         'rgb(255, 173, 152)';
          check(getComputedStyle(out).color === colour, 'Status colour');
          const notice = f.notice || '';
          const icon = notice.startsWith('icon-');
          check(lockNotice.hidden === !notice && lockNotice.dataset.asset === notice, 'Notice');
          check(out.textContent === (out.hidden ? '' : f.label + f.status + (icon ? '' : notice)), 'Status');
          if (notice) {
            check(out.contains(lockNotice) && onscreen(lockNotice), 'SNAP notice bounds');
            if (icon) {
              check(getComputedStyle(lockNotice,'::before').borderStyle === 'solid', 'Icon');
              check(getComputedStyle(lockNotice,'::after').transform !== 'none', 'Slash');
            }
          }
          check(out.hidden || onscreen(out), 'Label bounds');
          check(find('scale').hidden === ['Off','Unavailable','Turn off touch shutter','Turn off focus bracketing','Lens not supported'].includes(f.status), 'Scale');
          check(find('scale').dataset.ready === out.dataset.ready, 'Range confirmation');
          check(find('bank').textContent === (f.bank || 'A'), 'Bank');
          check(find('event').textContent === f.event, 'Event');
          const expectedMode = out.hidden || warnings.includes(f.status) ? f.mode : 'SN';
          check(find('mode').textContent === expectedMode && onscreen(find('mode')), 'Mode');
          check(find('history').children.length === f.history.length, 'History');
          if (!find('scale').hidden) {
            check(onscreen(find('scale')), 'Scale bounds');
            const tick = find('ticks').children[millimeters.indexOf(f.mm)];
            check(onscreen(tick) && tick.style.left === find('pin').style.left, 'Distance mark');
            check(out.getBoundingClientRect().bottom <= find('scale').getBoundingClientRect().top,
                  'Indicator overlaps scale');
          }
          check(document.documentElement.scrollWidth <= window.innerWidth, 'Viewport width');
          count++;
        }
        find('view').click();
      }
      if (frames.length > 1) {
        find('back').click();
        check(Number(progress.value) === frames.length - 2, 'Back');
      }
    }
    find('run').click();
    check(!saved && find('replay').hidden && !find('manual').hidden, 'Sandbox mode');
    for (const value of ['Damaged SD', 'Bad file only']) {
      lens.value = value;
      lens.onchange();
      find('toggle').click();
      check(out.textContent === 'SNAP 2.0 mLens not supported' && onscreen(out), 'Unsupported lens refusal');
      check(buttons.every(b => b.getAttribute('aria-disabled') === 'true'), 'All distances disabled');
    }
    for (const fixture of ['Empty SD', 'Filtered SD', 'Bad file']) {
      lens.value = fixture;
      lens.onchange();
      find('toggle').click();
      check(out.textContent === 'SNAP 2.0 mFocusing' && onscreen(out), 'BIN after SD filtering');
      check(!find('menuSource').textContent && pickerSource.hidden, 'No SD mark');
      check(buttons.every(b => b.getAttribute('aria-disabled') === 'false'), 'All BIN rows');
      find('toggle').click();
    }
    lens.value = 'Attached';
    lens.onchange();
    check(lens.value === 'Attached' && state.value === 'Off' &&
          find('condition').textContent === 'Photo mode · Lens available', 'Nominal lens after SD fixtures');
    pendingLens.click();
    find('sampleId').click();
    lens.value = 'Synthetic partial';
    lens.onchange();
    check(state.value === 'Unavailable' && find('sampleId').disabled, 'Fault survives remount');
    pendingLens.click();
    check(state.value === 'Unavailable' && find('toggle').disabled, 'Fault needs fresh clearance');
    find('sampleId').click();
    check(state.value === 'Off', 'Fresh check');
    find('toggle').click();
    find('expire').click();
    lens.value = 'Attached';
    lens.onchange();
    check(state.value === 'Unavailable' && find('condition').textContent === 'Lens changed', 'Timeout remount');
    find('run').click();
    check(!find('condition').textContent.includes('Lens changed'), 'Replay isolates manual notices');
    find('run').click();
    check(find('condition').textContent === 'Lens changed', 'Restored manual notice');
    find('toggle').click();
    find('toggle').click();
    check(state.value === 'Focusing', 'Fn1');
    const toggleStyle = getComputedStyle(find('toggle'));
    const numberStyle = getComputedStyle(buttons[distance]);
    check(toggleStyle.backgroundColor === 'rgb(47, 74, 53)' &&
          toggleStyle.borderTopColor === 'rgb(148, 229, 165)', 'Pressed Fn1 colours');
    check(numberStyle.backgroundColor === 'rgb(148, 229, 165)' &&
          numberStyle.color === 'rgb(17, 17, 17)', 'Selected preset colours');
    find('blockFocus').click();
    check(lockNotice.textContent === 'AFL blocked', 'Focus notice');
    const until = noticeUntil;
    find('view').click();
    check(!lockNotice.hidden && noticeUntil === until, 'Output switch');
    find('blockButton').click();
    check(lockNotice.textContent === 'Button blocked', 'Button notice');
    find('next').click();
    check(lockNotice.hidden, 'Selection cancels notice');
    check(out.textContent === 'SNAP 3.0 mFocusing', 'Fn2');
    clutch.value = 'Engaged';
    clutch.onchange();
    const beforeNext = request;
    find('next').click();
    check(out.textContent === 'SNAP 5.0 mUnavailable' && request === beforeNext,
          'Fn2 keeps Unavailable without a request');
    clutch.value = 'Released';
    clutch.onchange();
    check(find('toggle').textContent === 'Fn1 · Dismiss notice', 'Notice action');
    const beforeDismiss = request;
    find('toggle').click();
    check(state.value === 'Off' && request === beforeDismiss, 'Dismiss without retry');
    find('toggle').click();
    check(state.value === 'Focusing' && request === beforeDismiss + 1, 'Separate activation');
    find('run').click();
    check(saved && find('manual').hidden, 'Return to controller');
    report.textContent = JSON.stringify({count, width: innerWidth});
  } catch (error) {
    report.textContent = 'FAIL ' + error.message;
  }
  document.body.append(report);
})();
