// Usage: node audit.js <outfile> [pageFilter]
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');
const SP = __dirname;
const sess = JSON.parse(fs.readFileSync(path.join(SP, 'sess.json')));
const S = sess.sid;
const AXE = fs.readFileSync(path.join(SP, '..', 'axe', 'node_modules', 'axe-core', 'axe.min.js'), 'utf8');
const B = 'http://127.0.0.1:8765';
const pages = {
  home: '/stats/',
  season: `/stats/college/${S}/`,
  week: `/stats/college/${S}/week/1`,
  game: `/stats/college/${S}/game/1/0`,
  team: `/stats/college/${S}/team/Alabama`,
  player: `/stats/college/${S}/player/${encodeURIComponent(sess.pteam)}/${encodeURIComponent(sess.player)}`,
  coach: `/stats/college/${S}/coach/Alabama/head_coach`,
  nil: `/stats/nil/${S}/`,
  payroll: `/stats/nil/${S}/payroll/Alabama`,
  toppaid: `/stats/nil/${S}/top-paid`,
  portal: `/stats/nil/${S}/portal`,
  hub: `/stats/dynasty/${S}/`,
};
const out = process.argv[2] || path.join(SP, 'report.json');
const filt = process.argv[3];
const themes = (process.argv[4] || 'viperball,bloomberg').split(',');
const widths = (process.argv[5] || '1440,390').split(',').map(Number);

function custom() {
  const r = {};
  r.title = document.title;
  r.lang = document.documentElement.lang;
  r.main = document.querySelectorAll('main, [role=main]').length;
  r.h1 = [...document.querySelectorAll('h1')].map(h => h.textContent.trim().slice(0, 50));
  const hs = [...document.querySelectorAll('h1,h2,h3,h4,h5,h6')].filter(h => h.offsetParent !== null || h.getClientRects().length);
  r.skips = [];
  let prev = 0;
  for (const h of hs) { const l = +h.tagName[1]; if (prev && l > prev + 1) r.skips.push(`h${prev}->h${l} "${h.textContent.trim().slice(0, 40)}"`); prev = l; }
  r.skipLink = !!document.querySelector('a[href="#main"], a.skip-link');
  r.hscroll = document.documentElement.scrollWidth - window.innerWidth;
  // Elements that stick out past the viewport
  r.wide = [];
  if (r.hscroll > 0) {
    for (const el of document.querySelectorAll('body *')) {
      const b = el.getBoundingClientRect();
      if (b.right > window.innerWidth + 1 && b.width > 0) {
        let p = el.parentElement, clipped = false;
        while (p) { const o = getComputedStyle(p).overflowX; if (o === 'auto' || o === 'scroll' || o === 'hidden') { clipped = true; break; } p = p.parentElement; }
        if (!clipped) r.wide.push(el.tagName.toLowerCase() + (el.className && typeof el.className === 'string' ? '.' + el.className.split(' ')[0] : '') + ' ' + Math.round(b.right));
      }
      if (r.wide.length > 8) break;
    }
  }
  // Small targets (not inline links in running text)
  const small = [];
  for (const el of document.querySelectorAll('a[href], button, select, input:not([type=hidden]), summary, [role=button], [tabindex="0"]')) {
    const b = el.getBoundingClientRect();
    if (!b.width || !b.height) continue;
    const cs = getComputedStyle(el);
    if (cs.visibility === 'hidden') continue;
    const inline = el.tagName === 'A' && cs.display === 'inline' && el.closest('p, td, th, li, dd, span.vb-meta');
    if (b.width < 44 || b.height < 44) small.push({ t: el.tagName.toLowerCase() + (el.className && typeof el.className === 'string' ? '.' + el.className.split(' ').join('.') : ''), w: Math.round(b.width), h: Math.round(b.height), txt: (el.textContent || el.getAttribute('aria-label') || '').trim().slice(0, 24), inline: !!inline });
  }
  r.smallCount = small.length;
  r.smallNonInline = small.filter(s => !s.inline);
  // Selects that change the page on input
  r.autoSubmit = [...document.querySelectorAll('select[onchange]')].map(s => (s.name || s.id) + ': ' + s.getAttribute('onchange').slice(0, 40));
  // Unlabelled controls
  r.unlabelled = [...document.querySelectorAll('select, input:not([type=hidden]), textarea')].filter(el => {
    if (el.getAttribute('aria-label') || el.getAttribute('aria-labelledby') || el.title) return false;
    if (el.id && document.querySelector(`label[for="${CSS.escape(el.id)}"]`)) return false;
    if (el.closest('label')) return false;
    return true;
  }).map(el => el.outerHTML.slice(0, 80));
  r.tablesNoTh = [...document.querySelectorAll('table')].filter(t => !t.querySelector('th')).map(t => (t.className || t.id || 'table') + ' rows=' + t.rows.length);
  r.tablesNoCaption = [...document.querySelectorAll('table')].filter(t => !t.caption && !t.getAttribute('aria-label') && !t.getAttribute('aria-labelledby')).length;
  r.tables = document.querySelectorAll('table').length;
  r.imgNoAlt = [...document.querySelectorAll('img')].filter(i => !i.hasAttribute('alt')).map(i => i.src.slice(-50));
  r.svgNoName = [...document.querySelectorAll('svg')].filter(s => !s.closest('[aria-hidden=true]') && s.getAttribute('aria-hidden') !== 'true' && !s.getAttribute('aria-label') && !s.querySelector('title') && s.getAttribute('role') !== 'presentation').length;
  r.anims = [...document.querySelectorAll('*')].filter(e => { const cs = getComputedStyle(e); return cs.animationName !== 'none' && cs.animationIterationCount === 'infinite'; }).map(e => e.tagName + '.' + e.className).slice(0, 5);
  r.vaguelinks = [...document.querySelectorAll('a')].filter(a => /^(here|click here|more|link|read more)$/i.test((a.getAttribute('aria-label') || a.textContent).trim())).map(a => a.outerHTML.slice(0, 80));
  return r;
}

(async () => {
  const browser = await chromium.launch();
  const report = {};
  for (const theme of themes) for (const width of widths) {
    const ctx = await browser.newContext({ viewport: { width, height: 900 }, reducedMotion: 'no-preference' });
    await ctx.addInitScript(t => { try { localStorage.setItem('vb-theme', t); } catch (e) {} }, theme);
    const page = await ctx.newPage();
    for (const [name, url] of Object.entries(pages)) {
      if (filt && !filt.split(',').includes(name)) continue;
      const key = `${name}|${width}|${theme}`;
      try {
        await page.goto(B + url, { waitUntil: 'load', timeout: 60000 });
        await page.waitForTimeout(300);
        await page.addScriptTag({ content: AXE });
        const ax = await page.evaluate(async () => {
          const res = await axe.run(document, { runOnly: { type: 'tag', values: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa', 'best-practice'] }, resultTypes: ['violations'] });
          return res.violations.map(v => ({ id: v.id, impact: v.impact, n: v.nodes.length, ex: v.nodes.slice(0, 4).map(n => n.target.join(' ') + ' :: ' + (n.failureSummary || '').split('\n').slice(1, 2).join('').slice(0, 140)) }));
        });
        const c = await page.evaluate(custom);
        // Focus visibility: tab through the first 25 stops
        const nofocus = [];
        await page.evaluate(() => { document.activeElement && document.activeElement.blur(); window.scrollTo(0, 0); });
        for (let i = 0; i < 25; i++) {
          await page.keyboard.press('Tab');
          const f = await page.evaluate(() => {
            const el = document.activeElement; if (!el || el === document.body) return null;
            const cs = getComputedStyle(el);
            const vis = (cs.outlineStyle !== 'none' && parseFloat(cs.outlineWidth) > 0) || (cs.boxShadow && cs.boxShadow !== 'none');
            return { vis, t: el.tagName.toLowerCase() + '.' + (typeof el.className === 'string' ? el.className.split(' ')[0] : ''), txt: (el.textContent || el.getAttribute('aria-label') || '').trim().slice(0, 20) };
          });
          if (f && !f.vis) nofocus.push(f.t + ' ' + f.txt);
        }
        c.nofocus = [...new Set(nofocus)];
        report[key] = { axe: ax, custom: c };
        console.log(key, 'axe', ax.map(v => v.id + ':' + v.n).join(' '), '| hscroll', c.hscroll, '| small', c.smallNonInline.length);
      } catch (e) { report[key] = { error: String(e).slice(0, 300) }; console.log(key, 'ERR', String(e).slice(0, 200)); }
    }
    await ctx.close();
  }
  await browser.close();
  fs.writeFileSync(out, JSON.stringify(report, null, 1));
})();
