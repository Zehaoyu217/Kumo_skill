// node report_tour.cjs PAGE.html: open every card on every tab of a tools/report.py page in headless
// Chromium (network blocked) and print one JSON line {panels, errors, failed, wide}. Used by K0-10.
const path = require('path');
const root = require('child_process').execSync('npm root -g', { encoding: 'utf8' }).trim();
let chromium;
try { ({ chromium } = require('playwright')); } catch { ({ chromium } = require(path.join(root, 'playwright'))); }
const file = process.argv[2];
(async () => {
  const b = await chromium.launch();
  const p = await b.newPage({ viewport: { width: 1440, height: 1100 } });
  const errors = [], failed = [], wide = [];
  p.on('console', m => { if (m.type() === 'error') errors.push(m.text().slice(0, 200)); });
  p.on('pageerror', e => errors.push('pageerror: ' + e.message.slice(0, 200)));
  await p.route('**/*', r => r.request().url().startsWith('file:') ? r.continue() : r.abort());
  await p.goto('file://' + path.resolve(file));
  await p.waitForTimeout(300);
  let panels = 0;
  for (const tab of ['understand', 'refine', 'monitor']) {
    await p.click(`#masthead nav button[data-v="${tab}"]`);
    const ids = await p.$$eval(`#cards .row[data-tab="${tab}"] button`, bs => bs.map(x => x.dataset.id));
    for (const id of ids) {
      const open = await p.$eval(`#d-${id}`, el => el.classList.contains('open'));
      if (!open) await p.click(`#cards .row[data-tab="${tab}"] button[data-id="${id}"]`);
      await p.waitForTimeout(380);
      const r = await p.$eval(`#d-${id}`, el => ({ fail: [...el.querySelectorAll('.note.err')].map(n => n.textContent).join(' | ').slice(0, 200),
        empty: el.querySelector('.pad').children.length === 0,
        wide: [...el.querySelectorAll('*')].filter(e => e.getBoundingClientRect().right > document.documentElement.clientWidth + 1 && !e.closest('pre')).length }));
      panels += 1;
      if (r.fail || r.empty) failed.push(`${tab}/${id}: ${r.fail || 'empty'}`);
      if (r.wide) wide.push(`${tab}/${id}: ${r.wide}`);
    }
  }
  console.log(JSON.stringify({ panels, errors, failed, wide }));
  await b.close();
})().catch(e => { console.log(JSON.stringify({ error: String(e).slice(0, 300) })); process.exit(0); });
