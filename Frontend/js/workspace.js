'use strict';

function icon(name) {
  const symbol = element('span', undefined, 'ui-icon ico-' + name);
  symbol.setAttribute('aria-hidden', 'true');
  return symbol;
}

function setupNavigation(page) {
  const groups = $('navigation-groups');
  if (!groups) return;
  const side = groups.closest('.side');
  const toggle = element('button', undefined, 'side-toggle');
  toggle.type = 'button';
  toggle.setAttribute('aria-controls', groups.id);
  const mobile = matchMedia('(max-width: 900px)');
  const preference = () => 'barflow-nav-' + (mobile.matches ? 'narrow' : 'wide');

  function collapse(closed) {
    groups.hidden = closed;
    side.classList.toggle('compact', closed);
    const label = closed ? 'Abrir menu' : 'Recolher menu';
    toggle.replaceChildren(icon(closed ? 'list' : 'sidebar-simple'), element('span', label));
    toggle.setAttribute('aria-expanded', String(!closed));
    toggle.setAttribute('aria-label', label);
    toggle.title = label;
  }

  function updateMenu() {
    const state = sessionStorage.getItem(preference());
    collapse(state === null ? mobile.matches : state === 'closed');
  }

  updateMenu();
  mobile.addEventListener('change', updateMenu);
  toggle.onclick = () => {
    collapse(!groups.hidden);
    sessionStorage.setItem(preference(), groups.hidden ? 'closed' : 'open');
  };
  side.insertBefore(toggle, groups);

  const sections = [
    ['Operação', [
      ['Painel de mesas', 'index', 'squares-four', 'tables.read'],
      ['Pedidos', 'pedidos', 'receipt', 'service.write'],
      ['Pagamentos', 'pagamentos', 'credit-card', 'payments.write'],
    ]],
    ['Gestão', [['Estoque e produtos', 'estoque', 'package', 'inventory.read']]],
    ['Financeiro', [
      ['Caixa', 'caixa', 'cash-register', 'cash.write'],
      ['Relatórios', 'relatorios', 'chart-bar', 'reports.read'],
    ]],
    ['Administração', [
      ['Usuários', 'usuarios', 'users', 'users.admin'],
      ['Auditoria', 'auditoria', 'shield-check', 'audit.read'],
      ['Minha senha', 'alterar-senha', 'key'],
    ]],
  ];

  for (const [group, items] of sections) {
    const visible = items.filter(([, , , permission]) => !permission || can(permission));
    if (!visible.length) continue;
    const section = element('nav', undefined, 'nav nav-group');
    section.setAttribute('aria-label', group);
    section.append(element('div', group, 'group-title'));
    for (const [label, file, symbol] of visible) {
      const active = page === (file === 'index' ? 'mesas' : file);
      const link = element('a', undefined, active ? 'active' : undefined);
      const isAccountPage = ['pedidos', 'pagamentos'].includes(file);
      link.href = qs(file, isAccountPage ? tableNo : null);
      if (active) link.setAttribute('aria-current', 'page');
      link.append(icon(symbol), element('span', label));
      section.append(link);
    }
    groups.append(section);
  }
  const shortcuts = {};
  if (can('tables.read')) shortcuts.Digit1 = 'index.html';
  if (can('payments.write')) shortcuts.Digit2 = qs('pagamentos', tableNo);
  if (can('cash.write')) shortcuts.Digit3 = 'caixa.html';
  document.addEventListener('keydown', event => {
    if (event.altKey && event.shiftKey && shortcuts[event.code]) {
      event.preventDefault();
      location.assign(shortcuts[event.code]);
    }
  });
}

function setupTheme() {
  const theme = localStorage.getItem('barflow-theme') || 'light';
  const button = element('button', undefined, 'theme-toggle');
  button.type = 'button';
  function apply(value) {
    document.documentElement.dataset.theme = value;
    const label = value === 'dark' ? 'Tema claro' : 'Tema escuro';
    button.replaceChildren(icon(value === 'dark' ? 'sun' : 'moon'), element('span', label, 'theme-label'));
    button.setAttribute('aria-label', label);
    button.title = label;
  }
  apply(theme);
  button.onclick = () => {
    const next = document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark';
    localStorage.setItem('barflow-theme', next);
    apply(next);
  };
  const target = document.querySelector('.userbox, .login-card');
  if (target) target.append(button);
}

async function setupCashBadge() {
  const userbox = document.querySelector('.userbox');
  if (!userbox) return;
  if (me.demo) userbox.prepend(element('span', 'Dados sintéticos', 'status busy demo-status'));
  const status = element(can('cash.write') ? 'a' : 'span', undefined, 'pill cash-badge');
  status.append(icon('cash-register'), element('span', 'Consultar caixa'));
  if (can('cash.write')) status.href = 'caixa.html';
  if (can('cash.status')) userbox.prepend(status);
  const avatar = userbox.querySelector('.avatar');
  if (avatar) avatar.textContent = me.username.slice(0, 2).toLocaleUpperCase('pt-BR');
  if (!can('cash.status')) return;
  try {
    const cash = await api('/cash/status');
    status.lastElementChild.textContent = cash.open ? 'Caixa aberto' : 'Caixa fechado';
    status.classList.toggle('cash-closed', !cash.open);
  } catch { /* Mantém o acesso direto ao caixa quando a consulta falha. */ }
}
