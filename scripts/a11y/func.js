const { chromium } = require('playwright');
const fs = require('fs'); const path = require('path');
const sess = JSON.parse(fs.readFileSync(path.join(__dirname, 'sess.json')));
const S = sess.sid, B = 'http://127.0.0.1:8765';
(async () => {
  const b = await chromium.launch();
  const p = await b.newPage({ viewport: { width: 1440, height: 900 } });
  const errs = []; p.on('pageerror', e => errs.push(String(e)));
  await p.goto(`${B}/stats/nil/${S}/`);
  // skip link is first tab stop
  await p.keyboard.press('Tab');
  console.log('first tab:', await p.evaluate(() => document.activeElement.textContent.trim()));
  await p.keyboard.press('Enter');
  console.log('after skip focus:', await p.evaluate(() => document.activeElement.tagName + '#' + document.activeElement.id));
  // theme menu
  await p.click('#theme-btn');
  console.log('theme expanded:', await p.getAttribute('#theme-btn', 'aria-expanded'), 'focus', await p.evaluate(() => document.activeElement.textContent.trim()));
  await p.keyboard.press('Escape');
  console.log('after esc:', await p.getAttribute('#theme-btn', 'aria-expanded'));
  await p.click('#theme-btn'); await p.click('.theme-menu button[data-theme="bloomberg"]');
  console.log('theme now', await p.evaluate(() => document.documentElement.dataset.theme), await p.getAttribute('.theme-menu button[data-theme="bloomberg"]', 'aria-pressed'));
  // sorting
  const th = await p.$('table th.sortable:nth-child(2) .th-sort');
  if (th) {
    const before = await p.evaluate(() => [...document.querySelector('table tbody').rows].slice(0, 3).map(r => r.cells[1] && r.cells[1].textContent.trim()).join('|'));
    await th.focus(); await p.keyboard.press('Enter');
    const after = await p.evaluate(() => [...document.querySelector('table tbody').rows].slice(0, 3).map(r => r.cells[1] && r.cells[1].textContent.trim()).join('|'));
    console.log('sort', before, '=>', after, await p.evaluate(() => document.querySelector('table th.sortable:nth-child(2)').getAttribute('aria-sort')));
  }
  console.log('breadcrumb nav:', await p.evaluate(() => !!document.querySelector('nav[aria-label=Breadcrumb] .breadcrumb')));
  // week no-script path
  const r = await p.goto(`${B}/stats/college/${S}/week?week=1`);
  console.log('week redirect', r.status(), p.url());
  // portal filter
  await p.goto(`${B}/stats/nil/${S}/portal`);
  console.log('portal crest names', await p.evaluate(() => [...document.querySelectorAll('.tp-crest')].slice(0, 3).map(a => a.getAttribute('aria-label') + ' ink=' + getComputedStyle(a).color)));
  console.log('errors', errs);
  await b.close();
})();
