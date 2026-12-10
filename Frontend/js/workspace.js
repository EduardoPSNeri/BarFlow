'use strict';

function setupNavigation(page) {
  const nav = document.querySelector('.nav');
  if (!nav) return;
  const side = nav.closest('.side');
  const groupContainer = nav.parentElement;
  groupContainer.id = 'navigation-groups';
  const toggle = element('button', 'Recolher menu', 'side-toggle');
  toggle.type = 'button';
  toggle.setAttribute('aria-controls', groupContainer.id);
  function collapse(closed) {
    groupContainer.hidden = closed;
    side.classList.toggle('compact', closed);
    toggle.textContent = closed ? 'Expandir menu' : 'Recolher menu';
    toggle.setAttribute('aria-expanded', String(!closed));
  }
  collapse(sessionStorage.getItem('barflow-nav') === 'closed');
  toggle.onclick = () => {
    collapse(!groupContainer.hidden);
    sessionStorage.setItem('barflow-nav', groupContainer.hidden ? 'closed' : 'open');
  };
  side.insertBefore(toggle, groupContainer);
  const groups = [
    ['Gestão', [['Estoque e produtos', 'estoque', 'inventory.read']]],
    ['Financeiro', [['Caixa', 'caixa', 'cash.write'], ['Relatórios', 'relatorios', 'reports.read']]],
    ['Administração', [['Usuários', 'usuarios', 'users.admin'], ['Auditoria', 'auditoria', 'audit.read'], ['Minha senha', 'alterar-senha']]],
  ];
  for (const [group, items] of groups) {
    if (!items.some(([, , permission]) => !permission || can(permission))) continue;
    const section = element('nav', undefined, 'nav nav-group');
    section.setAttribute('aria-label', group);
    section.append(element('div', group, 'group-title'));
    for (const [label, file, permission] of items) {
      if (permission && !can(permission)) continue;
      const link = element('a', label, page === file ? 'active' : '');
      link.href = file + '.html';
      if (page === file) link.setAttribute('aria-current', 'page');
      section.append(link);
    }
    groupContainer.append(section);
  }
  const shortcuts = {};
  if (can('tables.read')) shortcuts['1'] = 'index.html';
  if (can('payments.write')) shortcuts['2'] = qs('pagamentos', tableNo);
  if (can('cash.write')) shortcuts['3'] = 'caixa.html';
  document.addEventListener('keydown', event => {
    if (event.altKey && event.shiftKey && shortcuts[event.code.replace('Digit', '')]) {
      event.preventDefault();
      location.assign(shortcuts[event.code.replace('Digit', '')]);
    }
  });
}

function setupTheme() {
  const theme = localStorage.getItem('barflow-theme') || 'light';
  const button = element('button', '', 'theme-toggle');
  button.type = 'button';
  function apply(value) {
    document.documentElement.dataset.theme = value;
    button.textContent = value === 'dark' ? 'Tema claro' : 'Tema escuro';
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
  if (me.demo) userbox.prepend(element('span', 'Dados sintéticos', 'status busy'));
  const status = element(can('cash.write') ? 'a' : 'span', 'Consultar caixa', 'pill cash-badge');
  if (can('cash.write')) status.href = 'caixa.html';
  if (can('cash.status')) userbox.prepend(status);
  const avatar = userbox.querySelector('.avatar');
  if (avatar) avatar.textContent = me.username.slice(0, 2).toLocaleUpperCase('pt-BR');
  if (!can('cash.status')) return;
  try {
    const cash = await api('/cash/status');
    status.textContent = cash.open ? 'Caixa aberto' : 'Caixa fechado';
    status.classList.toggle('cash-closed', !cash.open);
  } catch { /* Mantém o acesso direto ao caixa quando a consulta falha. */ }
}
