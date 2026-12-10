const assert = require('node:assert/strict');
const { chromium } = require('playwright');
const { version } = require('axe-core/package.json');

const origin = process.env.BARFLOW_TEST_URL || 'http://127.0.0.1:3000';
const password = process.env.BARFLOW_TEST_PASSWORD;
const tags = ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa'];
const routes = [
  ['index.html', '[data-table="15"]'],
  ['pedidos.html?mesa=4', '#product-catalog button'],
  ['pagamentos.html?mesa=4', '#payment-list tr'],
  ['caixa.html', '#cash-adjustment-form'],
  ['estoque.html', '#product-list tr'],
  ['relatorios.html', '#report-export'],
  ['usuarios.html', '#user-list tr'],
  ['auditoria.html', '#diagnostic'],
];

async function main() {
  assert.ok(password, 'Informe BARFLOW_TEST_PASSWORD para a base sintética isolada.');
  const browser = await chromium.launch({ executablePath: process.env.CHROMIUM_PATH, args: ['--no-sandbox'] });
  try {
    const page = await browser.newPage({ viewport: { width: 1366, height: 768 } });
    await page.addInitScript({ path: require.resolve('axe-core') });
    await page.goto(origin + '/login.html');
    await page.locator('#username').fill('demonstracao');
    await page.locator('#password').fill(password);
    await page.getByRole('button', { name: 'Entrar', exact: true }).click();
    await page.locator('[data-table="15"]').waitFor();

    const results = [];
    for (const width of [360, 1366]) {
      await page.setViewportSize({ width, height: 768 });
      for (const theme of ['light', 'dark']) {
        await page.evaluate(theme => localStorage.setItem('barflow-theme', theme), theme);
        for (const [route, ready] of routes) {
          await page.goto(origin + '/' + route);
          await page.locator(ready).first().waitFor();
          const violations = await page.evaluate(async tags => {
            const result = await axe.run({ runOnly: { type: 'tag', values: tags } });
            return result.violations.map(({ id, impact, nodes }) => ({
              id, impact, elements: nodes.map(node => node.target),
            }));
          }, tags);
          results.push({ width, theme, route, violations });
        }
      }
    }
    console.log(JSON.stringify({ version, tags, results }, null, 2));
    assert.ok(results.every(result => result.violations.length === 0));
  } finally {
    await browser.close();
  }
}

main().catch(error => { console.error(error); process.exitCode = 1; });
