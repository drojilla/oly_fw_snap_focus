// Shared SNAP label. Switching output keeps the original monotonic deadline.
const lockNotice = document.createElement('span');
lockNotice.id = 'lockNotice';
let noticeGeneration = 0, noticeUntil = 0, noticeTimer = null;
const uiTime = () => performance.now();

function clearNotice() {
  clearTimeout(noticeTimer);
  ++noticeGeneration;
  lockNotice.hidden = true;
  lockNotice.textContent = '';
  lockNotice.dataset.asset = '';
}

function checkNotice(generation) {
  if (generation !== noticeGeneration || lockNotice.hidden) return;
  clearTimeout(noticeTimer);
  const remaining = noticeUntil - uiTime();
  if (!Number.isFinite(remaining) || remaining <= 0 || remaining > 1000) {
    clearNotice();
    return;
  }
  noticeTimer = setTimeout(() => checkNotice(generation), remaining);
}

function showNotice(asset, lifetime) {
  clearNotice();
  if (!asset || !['Ready', 'Focusing'].includes(state.value) || document.hidden) return;
  const icon = asset === 'icon-focus' || asset === 'icon-button';
  lockNotice.textContent = icon ? '' : asset;
  lockNotice.dataset.asset = asset;
  lockNotice.hidden = false;
  out.append(lockNotice);
  noticeUntil = uiTime() + lifetime;
  checkNotice(noticeGeneration);
}

function tryBlock(kind) {
  if (saved) return;
  showNotice(lockCatalogue[kind], 1000);
}
find('blockFocus').onclick = () => tryBlock('focus');
find('blockButton').onclick = () => tryBlock('button');
document.addEventListener('visibilitychange', () => {
  if (document.hidden) clearNotice();
});
