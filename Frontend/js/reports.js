'use strict';

function reportDate(value) {
  const [year, month, day] = value.split('-');
  return day + '/' + month + '/' + year;
}

function reportBars(container, rows, format, emptyText) {
  const max = Math.max(0, ...rows.map(row => row.value));
  container.replaceChildren();
  if (!max) {
    container.append(element('p', emptyText, 'dashboard-empty'));
    return;
  }
  for (const row of rows) {
    const line = element('div', undefined, 'report-bar-row');
    if (row.highlight) line.classList.add('report-bar-highlight');
    const value = element('strong', format(row.value));
    const bar = element('progress');
    bar.max = max;
    bar.value = row.value;
    bar.setAttribute('aria-hidden', 'true');
    line.append(element('span', row.label), bar, value);
    container.append(line);
  }
}

function renderDaily(data) {
  const current = data.current;
  const previous = data.previous;
  const today = reportDate(current.date);
  const yesterday = reportDate(previous.date);
  const comparisonLabel = today + ' × ' + yesterday;
  $('daily-context').textContent = data.cutoff_local
    ? comparisonLabel + ' · até ' + data.cutoff_local + ' nos dois dias (Brasília)'
    : comparisonLabel + ' · dias completos (Brasília)';
  const aside = $('daily-comparison');
  aside.replaceChildren();
  const percent = new Intl.NumberFormat('pt-BR', {
    style: 'percent', signDisplay: 'exceptZero', maximumFractionDigits: 1,
  });
  const metrics = [
    ['Vendas encerradas', 'sales_cents', 'trend-up', money],
    ['Recebimentos', 'receipts_cents', 'wallet', money],
    ['Despesas', 'expenses_cents', 'arrow-up-right', money],
    ['Comandas encerradas', 'closed_accounts', 'receipt', String],
    ['Ticket médio', 'average_ticket_cents', 'tag', money],
  ];
  for (const [label, key, symbol, format] of metrics) {
    const card = element('article', undefined, 'panel daily-card');
    const title = element('h3', label);
    title.prepend(icon(symbol));
    const delta = current[key] - previous[key];
    const variation = previous[key]
      ? percent.format(delta / previous[key])
      : delta ? 'Sem base anterior' : 'Sem variação';
    const difference = element('span', variation, 'daily-change');
    if (previous[key] && delta) {
      difference.dataset.direction = delta > 0 ? 'up' : 'down';
      difference.prepend(icon(delta > 0 ? 'arrow-up' : 'arrow-down'));
    }
    card.append(title, element('strong', format(current[key]), 'daily-value'));
    const baseline = element('div', undefined, 'daily-baseline');
    baseline.append(element('span', 'Dia anterior · ' + format(previous[key])), difference);
    card.append(baseline);
    aside.append(card);
  }
  reportBars($('sales-trend'), data.sales_history.map(row => ({
    label: reportDate(row.date).slice(0, 5),
    value: row.sales_cents,
    highlight: row.date === current.date,
  })), money, 'Nenhuma venda encerrada nestes sete dias.');
  $('daily-report').setAttribute('aria-busy', 'false');
}

function renderFinance(data) {
  $('period-context').textContent = reportDate(data.start) + ' a ' + reportDate(data.end);
  $('period-in').textContent = money(data.total_receipts_cents);
  $('period-out').textContent = money(data.total_expenses_cents);
  $('period-refunds').textContent = money(data.total_refunds_cents);
  $('period-ticket').textContent = money(data.average_ticket_cents);
  $('period-net').textContent = money(data.net_operations_cents);
  $('period-closed').textContent = money(data.closed_sales_cents);
  const receipts = Object.entries(data.receipts_cents).map(([method, value]) => ({label: methods[method], value}));
  receipts.sort((a, b) => b.value - a.value);
  reportBars($('payment-breakdown'), receipts, money, 'Nenhum recebimento registrado no período.');
  reportBars($('top-products'), data.top_products.map(product => ({label: product.name, value: product.qty})),
    value => value + ' un.', 'Nenhum produto vendido no período.');

  const ledger = $('period-ledger');
  ledger.replaceChildren();
  for (const row of data.rows) {
    const outgoing = row.kind === 'saida';
    tableRow(ledger, [
      businessDateTime(row.created_at), outgoing ? 'Saída' : 'Entrada', row.description,
      methods[row.method], (outgoing ? '− ' : '+ ') + money(row.amount_cents),
    ]);
  }
  if (!data.rows.length) tableRow(ledger, ['Sem movimentações no período', '', '', '', '']);
}

async function reports() {
  const today = new Intl.DateTimeFormat('sv-SE', {timeZone: 'America/Sao_Paulo'}).format(new Date());
  const start = $('report-start');
  const end = $('report-end');
  start.max = end.max = today;
  const form = $('report-period');
  const consult = form.querySelector('button[type="submit"]');
  const presets = [...form.querySelectorAll('[data-report-days]')];
  const exportLink = $('report-export');

  async function loadPeriod() {
    if (consult.disabled) return;
    consult.disabled = start.disabled = end.disabled = true;
    for (const button of presets) button.disabled = true;
    exportLink.hidden = true;
    $('daily-report').setAttribute('aria-busy', 'true');
    const query = new URLSearchParams({start: start.value, end: end.value});
    try {
      const [daily, finance] = await Promise.all([
        api('/reports/daily?' + new URLSearchParams({date: end.value})),
        api('/reports/finance?' + query),
      ]);
      renderDaily(daily);
      renderFinance(finance);
      exportLink.href = '/api/reports/finance/csv?' + query;
      exportLink.hidden = false;
      $('feedback').hidden = true;
    } catch (error) {
      notify(error.message, 'warn');
      if (!$('daily-comparison').childElementCount) $('daily-context').textContent = 'Comparação indisponível.';
    } finally {
      $('daily-report').setAttribute('aria-busy', 'false');
      consult.disabled = start.disabled = end.disabled = false;
      for (const button of presets) button.disabled = false;
    }
  }

  function applyPreset(days) {
    const date = new Date(today + 'T00:00:00Z');
    date.setUTCDate(date.getUTCDate() - days + 1);
    start.value = date.toISOString().slice(0, 10);
    end.value = today;
    for (const button of presets) button.setAttribute('aria-pressed', String(Number(button.dataset.reportDays) === days));
    return loadPeriod();
  }

  for (const button of presets) button.onclick = () => applyPreset(Number(button.dataset.reportDays));
  form.onsubmit = event => {
    event.preventDefault();
    for (const button of presets) button.setAttribute('aria-pressed', 'false');
    void loadPeriod();
  };

  $('report-history').ontoggle = async event => {
    const list = $('report-list');
    if (!event.currentTarget.open || list.childElementCount) return;
    try {
      const {history} = await api('/reports/summary');
      for (const row of history) tableRow(list, ['#' + row.id, 'Mesa ' + row.table_number, money(row.total_cents), businessDateTime(row.closed_at)]);
      if (!history.length) tableRow(list, ['Sem comandas encerradas', '', '', '']);
    } catch (error) { notify(error.message, 'warn'); }
  };

  await applyPreset(7);
}
