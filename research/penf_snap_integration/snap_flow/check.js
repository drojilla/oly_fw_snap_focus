// Injected into a temporary copy. All interactions go through the page's controls.
async function checkSnapFlow(labels) {
  const report = document.createElement('pre');
  report.id = 'snap-flow-check';
  const views = {Off: 0, Focusing: 0, Ready: 0, Unavailable: 0};
  const get = id => document.getElementById(id);
  const all = selector => [...document.querySelectorAll(selector)];
  const rect = node => node.getBoundingClientRect();
  const shown = node => node.checkVisibility({checkOpacity: true, checkVisibilityCSS: true}) &&
                        rect(node).width > 0 && rect(node).height > 0;
  const inside = (a, b) => a.left >= b.left && a.right <= b.right &&
                           a.top >= b.top && a.bottom <= b.bottom;
  const check = (ok, message) => { if (!ok) throw Error(message); };
  const centreY = box => box.top + box.height / 2;
  const menu = all('#startingDistance button');
  const entries = all('#strip span:not(.arrow, #stripUnit)');
  const ticks = all('#scale .tick');
  let action = 'startup';
  let lens = '17';

  function layout(active) {
    const screen = get('screen');
    const frame = rect(screen);
    const live = rect(screen.querySelector('.scene'));
    check(document.documentElement.scrollWidth <= innerWidth, 'Horizontal overflow');
    check(inside(frame, {left: 0, top: 0, right: innerWidth, bottom: innerHeight}) &&
          inside(live, frame) && shown(screen), 'Live view outside viewport');
    const panel = rect(document.querySelector('.panel'));
    for (const control of all('.panel button, .panel input, .panel select')) {
      check(shown(control) && inside(rect(control), panel) && control.scrollWidth <= control.clientWidth,
            'Clipped control ' + (control.id || control.textContent));
    }
    // The scene and grid fill the frame. Only ordinary AF gets a central target.
    for (const node of all('#screen *:not(.scene, .scene *, .grid)')) {
      if (!shown(node)) continue;
      const box = rect(node);
      const name = node.id || node.className || node.textContent;
      check(inside(box, live), 'Outside live view ' + name);
      if (!active && node === get('target')) continue;
      check(box.right <= live.left + live.width / 3 || box.left >= live.right - live.width / 3 ||
            box.bottom <= live.top + live.height / 3 || box.top >= live.bottom - live.height / 3,
            'Overlay in centre ' + name);
    }
    for (const row of all('.top, .bottom, #strip')) {
      if (!shown(row)) continue;
      let edge = rect(row).left;
      for (const node of [...row.children].filter(shown)) {
        const box = rect(node);
        check(inside(box, rect(row)) && box.left >= edge, 'Row bounds ' + row.className);
        edge = box.right;
      }
    }
    return live;
  }

  function scale(live, index, active, ready) {
    const bar = get('scale');
    const zone = get('zone');
    check(shown(bar) === active && shown(get('mark')) === active, 'Scale and target visibility');
    check(shown(zone) === ready && zone.hidden === !ready, 'Ready zone visibility');
    if (!active) return;
    const rail = rect(bar);
    check(rail.right <= live.left + live.width * .08 && rail.height >= live.height * .45 &&
          rail.height > rail.width * 10, 'Left vertical scale');
    check(shown(get('scaleUnit')) && get('scaleUnit').textContent === labels.unit, 'Scale unit');
    for (const [i, tick] of ticks.entries()) {
      const box = rect(tick);
      check(shown(tick) && tick.textContent === labels.strip[i] &&
            box.right <= live.left + live.width * .18 && box.left >= rail.right &&
            (!i || box.bottom <= rect(ticks[i - 1]).top), 'Scale tick ' + i);
    }
    const mark = rect(get('mark'));
    check(Math.abs(centreY(mark) - centreY(rect(ticks[index]))) < 1 &&
          mark.left < rail.left && mark.right > rail.right, 'Target alignment');
    if (!ready) return;
    const paint = rect(zone);
    const [r, g, b, alpha = 1] = getComputedStyle(zone).backgroundColor.match(/[\d.]+/g).map(Number);
    check(inside(paint, rail) && paint.height >= 1 && g > r && g > b && alpha > 0,
          'Green zone inside scale');
    check(document.elementFromPoint(paint.left + paint.width / 2, centreY(paint)) === zone,
          'Depth-of-field zone covered');
    check(paint.top <= centreY(mark) + .1 && paint.bottom >= centreY(mark) - .1,
          'Zone excludes target');
  }

  function presets(index, open, sd) {
    const preview = lens === '14';
    const visible = open || preview;
    const strip = get('strip');
    check(shown(strip) === visible && strip.classList.contains('preview') === preview &&
          get('fn2').getAttribute('aria-expanded') === String(open), 'Fn2 strip');
    check(shown(get('stripUnit')) === visible && get('stripUnit').textContent === labels.unit,
          'Strip unit');
    check(shown(get('menuSource')) === sd && shown(get('stripSource')) === (sd && visible) &&
          get('stripSource').textContent === 'TEST', 'SD marks');
    for (const [i, entry] of entries.entries()) {
      const label = labels.strip[i];
      const grey = preview || (lens === 'partial' && ['0.3', '0.5', '3'].includes(label));
      const current = open && index === i;
      check(entry.textContent === label && menu[i].textContent === label, 'Preset label ' + i);
      check(menu[i].getAttribute('aria-pressed') === String(index === i) &&
            entry.getAttribute('aria-current') === String(current), 'Selection ' + label);
      check(entry.getAttribute('aria-disabled') === String(grey) &&
            menu[i].getAttribute('aria-disabled') === String(grey) && !(grey && current),
            'Availability ' + label);
      check(shown(entry) === visible, 'Strip entry visibility ' + label);
      if (visible) {
        const style = getComputedStyle(entry);
        const colour = grey ? 'rgb(146, 148, 146)' : current ? 'rgb(17, 17, 17)' : 'rgb(238, 238, 238)';
        check(style.color === colour && (style.backgroundColor === 'rgb(178, 235, 80)') === current,
              'Strip colour ' + label);
      }
    }
  }

  function view(state, value, open = false, warning = '') {
    const index = labels.strip.indexOf(value);
    const active = state === 'Focusing' || state === 'Ready';
    const sd = lens === 'partial';
    const on = state !== 'Off';
    const live = layout(active);
    check(index >= 0 && get('lens').value === lens && get('screen').dataset.state === state,
          'Expected ' + state + ' at ' + value + ', got ' + get('screen').getAttribute('aria-label'));
    check(get('fn1').getAttribute('aria-pressed') === String(active) &&
          get('af').textContent === (active ? 'MF' : 'S-AF') && shown(get('target')) === !active,
          'Focus mode');
    const tag = get('snap');
    const distance = get('distance');
    const status = get('status');
    check(shown(tag) === on && shown(distance) === on && shown(status) === on, 'Status visibility');
    check(distance.textContent === (on ? labels.status[index] : '') &&
          status.textContent === (on ? warning || state : ''), 'Distance or status text');
    if (on) {
      const row = document.querySelector('.top');
      check(row.contains(tag) && rect(row).top === live.top && tag.textContent === (sd ? 'SNAP TEST' : 'SNAP'),
            'SNAP in status row');
      const d = rect(distance), s = rect(status);
      check(d.left >= live.left + live.width * (active ? .6 : .4) && d.top >= rect(tag).bottom &&
            d.right <= s.left && s.right >= live.right - live.width * .06 &&
            Math.max(d.bottom, s.bottom) <= live.top + live.height * .2, 'Top-right distance');
      if (active) {
        const colour = state === 'Ready' ? 'rgb(148, 229, 165)' : 'rgb(255, 206, 86)';
        check([tag, status].every(n => getComputedStyle(n).color === colour), 'Confirmation colour');
      }
    }
    scale(live, index, active, state === 'Ready');
    presets(index, open, sd);
    views[state]++;
  }

  function click(id, ...expected) {
    action = id;
    get(id).click();
    view(...expected);
  }
  function mount(value, selected) {
    action = 'mount ' + value;
    lens = get('lens').value = value;
    get('lens').dispatchEvent(new Event('change'));
    view('Off', selected);
  }
  async function wait(...expected) {
    action += ' after 950 ms';
    await new Promise(resolve => setTimeout(resolve, 950));
    view(...expected);
  }

  try {
    await document.fonts.ready;
    check([...document.fonts].every(font => font.status === 'loaded'), 'Embedded fonts');
    check([menu, entries, ticks, labels.strip].every(list => list.length === 7), 'Seven presets');
    view('Off', '2');
    click('fn1', 'Focusing', '2');
    await wait('Ready', '2');
    const initial = rect(get('zone')).height;
    click('frontUp', 'Ready', '2');
    check(get('aperture').textContent === 'F11' && rect(get('zone')).height > initial, 'Wider at f/11');
    click('frontDown', 'Ready', '2');
    check(get('aperture').textContent === 'F8.0' && rect(get('zone')).height === initial, 'Back at f/8');
    click('fn2', 'Ready', '2', true);
    for (const value of ['1', '0.5', '0.3']) {
      click('rearDown', 'Focusing', value, true);
      await wait('Ready', value, true);
    }
    click('rearDown', 'Ready', '0.3', true);
    click('fn2', 'Ready', '0.3');
    // At the nearest tick the marker can cover the entire zone at wide apertures.
    for (const f of ['1.8', '2', '2.8', '8']) {
      action = 'f/' + f;
      document.querySelector('#numbers [aria-label="' + action + '"]').click();
      view('Ready', '0.3');
      check(get('aperture').textContent === 'F' + Number(f).toFixed(1), action);
    }
    click('fn2', 'Ready', '0.3', true);
    for (const value of ['0.5', '1', '2', '3', '5', 'INF']) {
      click('rearUp', 'Focusing', value, true);
      await wait('Ready', value, true);
    }
    click('rearUp', 'Ready', 'INF', true);
    click('ok', 'Ready', 'INF');
    click('fn1', 'Off', 'INF');

    mount('partial', 'INF');
    click('fn1', 'Focusing', 'INF');
    click('fn2', 'Focusing', 'INF', true);
    for (const value of ['5', '2', '1']) click('rearDown', 'Focusing', value, true);
    await wait('Ready', '1', true);
    click('rearDown', 'Ready', '1', true);
    click('rearUp', 'Focusing', '2', true);
    click('rearUp', 'Focusing', '5', true);
    click('menu', 'Focusing', '5');
    await wait('Ready', '5');
    for (const value of ['0.3', '0.5', '3']) {
      click('fn2', 'Ready', '5', true);
      action = 'grey AF/MF ' + value;
      menu[labels.strip.indexOf(value)].click();
      view('Unavailable', '5');
      click('fn1', 'Off', '5');
      click('fn1', 'Focusing', '5');
      await wait('Ready', '5');
    }
    click('fn2', 'Ready', '5', true);
    click('rearDown', 'Focusing', '2', true);
    click('touch', 'Unavailable', '2', false, 'Turn off touch shutter');
    click('bracket', 'Unavailable', '2', false, 'Turn off touch shutter');
    click('touch', 'Unavailable', '2', false, 'Turn off focus bracketing');
    click('bracket', 'Off', '2');
    await wait('Off', '2');
    click('fn1', 'Focusing', '2');
    await wait('Ready', '2');
    click('touchAF', 'Unavailable', '2', false, 'Turn off touch shutter');
    click('touchAF', 'Off', '2');

    mount('14', '2');
    click('fn2', 'Off', '2');
    click('rearUp', 'Off', '2');
    click('fn1', 'Unavailable', '2', false, 'Lens not supported');
    click('fn2', 'Unavailable', '2', false, 'Lens not supported');
    mount('17', '2');
    report.textContent = JSON.stringify({width: innerWidth, views});
  } catch (error) {
    report.textContent = 'FAIL ' + action + ' / ' + lens + ' / ' + error.message;
  }
  document.body.append(report);
}
