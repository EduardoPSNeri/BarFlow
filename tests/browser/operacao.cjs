const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { performance } = require('node:perf_hooks');
const { chromium } = require('playwright');

const url = process.env.BARFLOW_TEST_URL || 'http://127.0.0.1:3002';
const preview = process.env.BARFLOW_CAPTURE_URL;
const before = process.env.BARFLOW_BASELINE_URL;
const password = process.env.BARFLOW_TEST_PASSWORD;
const folder = process.env.BARFLOW_SCREENSHOTS;
const sizes = [360, 390, 768, 1024, 1366, 1440, 1920];

async function login(page, origin) {
  await page.goto(origin + '/login.html');
  await page.locator('#username').fill('demonstracao');
  await page.locator('#password').fill(password);
  await page.getByRole('button', { name: 'Entrar', exact: true }).click();
  await page.waitForURL('**/index.html');
  await page.locator('[data-table="15"]').waitFor();
}

async function checkViewport(page) {
  const dimensions = await page.evaluate(() => [document.documentElement.scrollWidth, window.innerWidth]);
  if (dimensions[0] > dimensions[1]) {
    const overflowing = await page.evaluate(() => [...document.querySelectorAll('body *')]
      .filter(e => e.getBoundingClientRect().right > innerWidth)
      .slice(0, 12).map(e => [e.tagName, e.id, e.className]));
    assert.fail(JSON.stringify({ page: page.url(), dimensions, overflowing }));
  }
}

async function main() {
  assert.ok(password, 'Informe BARFLOW_TEST_PASSWORD para a base sintética isolada.');
  const browser = await chromium.launch({
    executablePath: process.env.CHROMIUM_PATH,
    args: ['--no-sandbox']
  });
  try {
    const page = await browser.newPage({ viewport: { width: 1366, height: 768 }, locale: 'pt-BR' });
    const browserErrors = [];
    page.on('pageerror', error => browserErrors.push(String(error)));
    const allowed = new Set([url, preview, before].filter(Boolean));
    const external = [];
    await page.route('**/*', route => {
      if (allowed.has(new URL(route.request().url()).origin)) return route.continue();
      external.push(route.request().url());
      return route.abort();
    });
    if (folder) fs.mkdirSync(folder, { recursive: true });

    if (before && folder) {
      await login(page, before);
      await page.screenshot({ path: path.join(folder, 'mesas-antes.png') });
    }
    await login(page, preview || url);
    let screens = 0;
    for (const width of sizes) {
      await page.setViewportSize({ width, height: 768 });
      for (const [route, ready] of [
        ['index.html', '[data-table="15"]'],
        ['pedidos.html?mesa=4', '#product-catalog button'],
        ['pagamentos.html?mesa=4', '#payment-list tr'],
        ['caixa.html', '#cash-adjustment-form'],
        ['estoque.html', '#product-list tr'],
        ['relatorios.html', '#daily-comparison .daily-card'],
        ['usuarios.html', '#user-list tr'],
        ['auditoria.html', '#diagnostic'],
      ]) {
        await page.goto((preview || url) + '/' + route);
        await page.locator(ready).first().waitFor();
        await checkViewport(page);
        screens++;
      }
      if (folder && [390, 1366].includes(width)) {
        await page.goto((preview || url) + '/index.html');
        await page.locator('[data-table="15"]').waitFor();
        await page.screenshot({ path: path.join(folder, 'mesas-' + width + '.png'), fullPage: width === 390 });
      }
    }
    await page.setViewportSize({ width: 1366, height: 768 });
    await page.getByRole('button', { name: 'Tema escuro' }).click();
    assert.equal(await page.locator('html').getAttribute('data-theme'), 'dark');
    if (folder) await page.screenshot({ path: path.join(folder, 'mesas-escuro.png') });
    await page.getByRole('button', { name: 'Tema claro' }).click();

    if (preview && preview !== url) await login(page, url);
    const inactive = page.locator('[data-table="1"]');
    assert.equal(await inactive.count(), 0);
    assert.equal(await page.getByText('Ocultar mesa', {exact: true}).count(), 0);
    const openForm = page.locator('#open-table-form');
    async function openTable() {
      await page.locator('#open-table-number').fill('1');
      const opened = page.waitForResponse(r => r.request().method() === 'POST' && r.url().endsWith('/tables/open'));
      await openForm.getByRole('button', {name: 'Abrir mesa', exact: true}).click();
      const response = await opened;
      assert.equal(response.status(), 200);
      const account = await response.json();
      await inactive.waitFor();
      return account;
    }
    const first = await openTable();
    await inactive.getByRole('button', {name: 'Cancelar comanda'}).click();
    await page.locator('#cancel-account-reason').fill('Teste de cancelamento');
    await page.getByRole('button', {name: 'Confirmar cancelamento'}).click();
    await inactive.waitFor({state: 'detached'});

    const navigationStart = performance.now();
    assert.notEqual((await openTable()).id, first.id);
    await inactive.getByRole('link', {name: 'Pedidos', exact: true}).click();
    await page.locator('#product-catalog button').first().waitFor();
    const navigationMs = performance.now() - navigationStart;

    const orderDurations = [];
    for (const name of ['Tônica', 'Pudim']) {
      await page.locator('#product-search').fill(name);
      await page.locator('#product-catalog').getByRole('button', { name: new RegExp(name) }).click();
      const start = performance.now();
      const posted = page.waitForResponse(r => r.request().method() === 'POST' && r.url().includes('/items?'));
      await page.getByRole('button', { name: 'Registrar item' }).click();
      assert.equal((await posted).status(), 200);
      await page.locator('#order-items .cartline').filter({ hasText: name }).waitFor();
      orderDurations.push(Math.round(performance.now() - start));
    }
    if (folder) await page.screenshot({ path: path.join(folder, 'pedidos.png') });
    await page.locator('#to-payments').click();
    await page.locator('#pay-form').waitFor();
    await page.locator('#pay-half').click();

    const payments = [];
    for (const method of ['pix', 'dinheiro']) {
      await page.locator('#pay-method').selectOption(method);
      if (method === 'dinheiro') {
        await page.locator('#pay-value').fill('100,00');
        await page.getByText('Troco previsto:', { exact: false }).waitFor();
      }
      const posted = page.waitForResponse(r => r.request().method() === 'POST' && r.url().includes('/payments?'));
      await page.getByRole('button', { name: 'Registrar pagamento' }).click();
      const response = await posted;
      assert.equal(response.status(), 200);
      payments.push(await response.json());
      await page.locator('#payment-list tr').nth(payments.length - 1).waitFor();
    }
    assert.ok(payments[0].applied_cents > 0);
    assert.ok(payments[1].change_cents > 0);
    if (folder) await page.screenshot({ path: path.join(folder, 'pagamentos.png') });
    await page.goto(url + '/index.html');
    await inactive.getByRole('button', {name: 'Transferir mesa'}).click();
    const transfer = page.locator('#transfer-dialog');
    await transfer.locator('#transfer-destination').fill('4');
    await transfer.getByRole('button', {name: 'Confirmar transferência'}).click();
    await transfer.getByRole('alert').filter({hasText: 'já tem uma comanda aberta'}).waitFor();
    await transfer.locator('#transfer-destination').fill('19');
    await transfer.getByRole('button', {name: 'Confirmar transferência'}).click();
    const moved = page.locator('[data-table="19"]');
    await moved.waitFor();
    await inactive.waitFor({state: 'detached'});
    await moved.getByRole('link', {name: 'Pagamento', exact: true}).click();
    await page.locator('#payment-list tr').nth(1).waitFor();
    assert.equal(await page.locator('#payment-list tr').count(), 2);

    page.once('dialog', dialog => dialog.accept());
    const closed = page.waitForResponse(r => r.request().method() === 'POST' && r.url().includes('/close?'));
    await page.locator('#closebutton').click();
    assert.equal((await closed).status(), 200);
    await page.waitForURL('**/index.html');
    await page.locator('[data-table="15"]').waitFor();
    assert.equal(await inactive.count(), 0);
    assert.equal(await moved.count(), 0);
    await page.goto(url + '/relatorios.html');
    await page.locator('#daily-comparison .daily-card').first().waitFor();
    assert.equal(await page.locator('#daily-comparison .daily-card').count(), 5);
    await page.getByRole('button', {name: 'Hoje', exact: true}).click();
    await page.locator('#report-export').waitFor({state: 'visible'});
    assert.equal(await page.getByRole('button', {name: 'Hoje', exact: true}).getAttribute('aria-pressed'), 'true');
    if (folder) {
      await page.screenshot({path: path.join(folder, 'relatorios-1366.png'), fullPage: true});
      await page.setViewportSize({width: 390, height: 844});
      await page.getByRole('button', {name: 'Tema escuro'}).click();
      await page.screenshot({path: path.join(folder, 'relatorios-390.png'), fullPage: true});
    }
    assert.deepEqual(browserErrors, []);
    assert.deepEqual(external, []);
    console.log(JSON.stringify({ screens, navigationMs: Math.round(navigationMs), orderDurations, requestsOutsideLocal: external.length }));
  } finally {
    await browser.close();
  }
}

main().catch(error => { console.error(error); process.exitCode = 1; });
