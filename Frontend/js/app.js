'use strict';
const $=id=>document.getElementById(id);
const methods = {pix:"Pix", dinheiro:"Dinheiro", cartao:"Cartão", credito:"Crédito", debito:"Débito"};
const money=n=>(n/100).toLocaleString('pt-BR',{style:'currency',currency:'BRL'});
const tableNo=Number(new URLSearchParams(location.search).get('mesa')||sessionStorage.getItem('barflow-current-table'));
const qs=(page,n)=>page+'.html'+(n?'?mesa='+n:'');
let me=null;
const can = permission => me?.permissions?.includes(permission);
async function api(path,method='GET',data){
  const headers={};if(data!==undefined)headers['Content-Type']='application/json';
  if(method!=='GET')headers['X-CSRF-Token']=sessionStorage.getItem('barflow-csrf')||'';
  let response;
  try{response=await fetch('/api'+path,{method,headers,body:data===undefined?undefined:JSON.stringify(data),credentials:'same-origin'});}catch{throw Error('Não foi possível conectar ao servidor local.');}
  const json=await response.json().catch(()=>({}));
  if(response.status===401 && path !== '/auth/login'){sessionStorage.removeItem('barflow-csrf');if(!['login','alterar-senha'].includes(document.body.dataset.page))location.replace('login.html');throw Object.assign(Error('Sessão expirada. Entre novamente.'), {status: 401});}
  if(!response.ok)throw Object.assign(Error(typeof json.detail==='string'?json.detail:'Erro na operação.'), {status: response.status});
  return json;
}
async function submitOnce(path, data, afterCommit = async () => {}) {
  const key = 'barflow-pending:' + me.username + ':' + path;
  const serialized = JSON.stringify(data);
  const pending = JSON.parse(sessionStorage.getItem(key)) || {
    body: serialized,
    id: crypto.randomUUID(),
  };
  if (pending.body !== serialized) {
    throw Error('Há um envio sem confirmação. Reenvie os valores originais nesta aba antes de iniciar outra operação.');
  }
  sessionStorage.setItem(key, JSON.stringify(pending));
  let result;
  try {
    result = await api(path, 'POST', {...data, request_id: pending.id});
  } catch (error) {
    if ([400, 404, 422].includes(error.status)) sessionStorage.removeItem(key);
    throw error;
  }
  await afterCommit(result);
  sessionStorage.removeItem(key);
  return result;
}

function notify(message,type='info'){
  let f=$('feedback');if(!f){alert(message);return;}f.className='notice '+type;f.textContent=message;f.hidden=false;f.setAttribute('role','status');
}
function element(tag,text,cls){const e=document.createElement(tag);if(text!==undefined)e.textContent=text;if(cls)e.className=cls;return e;}
function labelContext(account){
  for(const e of document.querySelectorAll('[data-mesa]'))e.textContent=String(account.table_number).padStart(2,'0');
  for(const e of document.querySelectorAll('[data-comanda]'))e.textContent='#'+account.id;
}
async function context(){
  if(!Number.isInteger(tableNo)||tableNo<1){$('flow-panel').hidden=true;$('empty-state').hidden=false;$('empty-state').textContent='Selecione uma mesa no Painel de mesas.';return null;}
  try{let account=await api('/tables/'+tableNo+'/account');$('flow-panel').hidden=false;$('empty-state').hidden=true;labelContext(account);return account;}
  catch(e){$('flow-panel').hidden=true;$('empty-state').hidden=false;$('empty-state').textContent=e.message;return null;}
}
function cart(account, refresh){let list=$('order-items');list.replaceChildren();if(!account.items.length)list.textContent='Nenhum item registrado.';
  for(const item of account.items){let row=element('div',undefined,'cartline'),a=element('div'),b=element('strong',item.name),sm=element('small',item.qty+' × '+money(item.price_cents)),p=element('span',money(item.qty*item.price_cents),'price');a.append(b,sm);row.append(a,p);list.append(row);}
  if (can('service.admin')) {
    for (const [index, item] of account.items.entries()) {
      const cancel = element('button', 'Cancelar item', 'btn secondary');
      cancel.setAttribute('aria-label', 'Cancelar item ' + item.name);
      cancel.onclick = async () => {
        const reason = prompt('Motivo do cancelamento do item ' + item.name);
        if (!reason) return;
        try {
          await api(accountAction(tableNo, 'items/' + item.id + '/void', account.id), 'POST', {reason});
          await refresh();
          notify('Item cancelado.', 'good');
        } catch (error) { notify(error.message, 'warn'); }
      };
      list.children[index].append(cancel);
    }
  }
  for (const item of account.voided_items || []) {
    list.append(element('p', item.qty + ' × ' + item.name + ' · Cancelado: ' + item.reason, 'sub'));
  }
  $('order-total').textContent=money(account.total_cents);
}
function accountAction(number, action, accountId) {
  return '/tables/' + number + '/' + action + '?account_id=' + accountId;
}

function cancelEmptyAccount(table) {
  const dialog = $('cancel-account-dialog');
  const form = $('cancel-account-form');
  const feedback = $('cancel-account-error');
  const confirmButton = $('cancel-account-confirm');
  const back = $('cancel-account-back');
  form.reset();
  feedback.hidden = true;
  $('cancel-account-context').textContent = 'Mesa ' + table.number + ' · Comanda #' + table.account.id;
  back.onclick = () => dialog.close();
  dialog.oncancel = (event) => {
    if (confirmButton.disabled) event.preventDefault();
  };
  form.onsubmit = async (event) => {
    event.preventDefault();
    if (confirmButton.disabled) return;
    const reason = $('cancel-account-reason').value.trim();
    if (reason.length < 5) {
      feedback.textContent = 'Informe um motivo com pelo menos cinco caracteres.';
      feedback.hidden = false;
      return;
    }
    confirmButton.disabled = back.disabled = true;
    try {
      await api(accountAction(table.number, 'cancel', table.account.id), 'POST', { reason });
      dialog.close();
      await tables();
      $('tables').querySelector('[data-table="' + table.number + '"] button')?.focus();
      notify('Comanda cancelada.', 'good');
    } catch (error) {
      if (dialog.open) {
        feedback.textContent = error.message;
        feedback.hidden = false;
      } else {
        notify(error.message, 'warn');
      }
    } finally {
      confirmButton.disabled = back.disabled = false;
    }
  };
  dialog.showModal();
}

function tableState(table) {
  if (!table.active) return 'inactive';
  if (!table.account) return 'available';
  if (!table.account.paid_cents && !table.account.items.length) return 'serving';
  if (!table.account.due_cents) return 'paid';
  return table.account.paid_cents ? 'partial' : 'serving';
}

function occupiedTime(openedAt) {
  const minutes = Math.max(0, Math.floor((Date.now() - Date.parse(openedAt + 'Z')) / 60000));
  return minutes < 60 ? minutes + ' min' : Math.floor(minutes / 60) + 'h ' + minutes % 60 + 'min';
}

async function tables() {
  const state = await api('/tables');
  const active = state.filter(table => table.active);
  const occupied = active.filter(table => table.account).length;
  $('all-count').textContent = active.length;
  $('busy-count').textContent = occupied;
  $('free-count').textContent = active.length - occupied;
  $('manage-tables').hidden = !can('service.admin');
  $('add-table-form').onsubmit = async event => {
    event.preventDefault();
    try {
      await api('/tables', 'POST', {number: Number($('new-table-number').value)});
      $('new-table-number').value = '';
      await tables();
      notify('Mesa cadastrada.', 'good');
    } catch (error) { notify(error.message, 'warn'); }
  };
  const labels = {available:'Livre', serving:'Em uso', partial:'Parcial', paid:'Quitada', inactive:'Inativa'};
  function render() {
    const search = $('table-search').value.trim();
    const filter = $('table-filter').value;
    const sort = $('table-sort').value;
    const visible = state.filter(table => (filter ? tableState(table) === filter : table.active) &&
      String(table.number).padStart(2, '0').includes(search));
    if (sort === 'time') visible.sort((a, b) => (a.account?.opened_at || 'Z').localeCompare(b.account?.opened_at || 'Z'));
    if (sort === 'amount') visible.sort((a, b) => (b.account?.due_cents || 0) - (a.account?.due_cents || 0));

    $('tables').replaceChildren();
    if (!visible.length) $('tables').append(element('p', 'Nenhuma mesa encontrada.', 'bf-empty'));
    for (const table of visible) {
      const account = table.account;
      const status = tableState(table);
      const card = element('article', undefined, 'tablecard');
      card.dataset.table = table.number;
      card.dataset.state = status;
      const upper = element('div', undefined, 'tableupper');
      upper.append(element('b', 'Mesa ' + String(table.number).padStart(2, '0')),
        element('span', labels[status], 'status ' + (account ? 'busy' : table.active ? 'free' : 'inactive')));
      card.append(upper);
      if (account) {
        card.append(element('p', 'Comanda #' + account.id + ' · ' + occupiedTime(account.opened_at)),
          element('strong', money(account.total_cents)),
          element('p', 'Saldo ' + money(account.due_cents)));
        const actions = element('div', undefined, 'tablecard-actions');
        for (const [label, page] of [['Pedidos', 'pedidos'], ['Pagamento', 'pagamentos']]) {
          if (page === 'pagamentos' && !can('payments.write')) continue;
          if (page === 'pedidos' && !can('service.write')) continue;
          const link = element('a', label, 'btn secondary');
          link.href = qs(page, table.number);
          actions.append(link);
        }
        card.append(actions);
        if (can('service.admin') && !account.items.length && !account.paid_cents) {
          const cancel = element('button', 'Cancelar comanda', 'cancel-action');
          cancel.onclick = () => cancelEmptyAccount(table);
          card.append(cancel);
        }
      } else if (table.active) {
        card.append(element('p', 'Sem comanda aberta'));
        const open = element('button', 'Abrir mesa', 'btn');
        open.onclick = async () => {
          open.disabled = true;
          try {
            await api('/tables/' + table.number + '/open', 'POST');
            sessionStorage.setItem('barflow-current-table', table.number);
            location.href = qs('pedidos', table.number);
          } catch (error) { notify(error.message, 'warn'); open.disabled = false; }
        };
        if (can('service.write')) card.append(open);
        if (can('service.admin')) {
          const hide = element('button', 'Ocultar mesa', 'cancel-action');
          hide.onclick = async () => {
            if (!confirm('Ocultar a mesa ' + table.number + '?')) return;
            try { await api('/tables/' + table.number, 'DELETE'); await tables(); }
            catch (error) { notify(error.message, 'warn'); }
          };
          card.append(hide);
        }
      } else {
        card.append(element('p', 'Mesa indisponível para atendimento.'));
      }
      $('tables').append(card);
    }
  }
  $('table-search').oninput = render;
  $('table-filter').onchange = render;
  $('table-sort').onchange = render;
  render();
}
async function orders(){let account=await context();if(!account)return;
  const products=(await api('/products')).filter(p=>p.active);let select=$('product');select.replaceChildren();
  for(const p of products){let option=element('option',p.name+' — '+money(p.price_cents));option.value=p.id;select.append(option);}
  const category = $('product-category');
  for (const name of [...new Set(products.map(product => product.category))].sort()) {
    const option = element('option', name);
    option.value = name;
    category.append(option);
  }
  function catalog() {
    const query = $('product-search').value.trim().toLocaleLowerCase('pt-BR');
    const list = $('product-catalog');
    list.replaceChildren();
    for (const product of products.filter(p => (!category.value || p.category === category.value) && p.name.toLocaleLowerCase('pt-BR').includes(query))) {
      const button = element('button');
      button.type = 'button';
      button.dataset.product = product.id;
      button.setAttribute('aria-pressed', String(product.id) === select.value);
      button.append(element('strong', product.name), element('small', money(product.price_cents)));
      button.onclick = () => { select.value = product.id; updateSelection(); };
      list.append(button);
    }
    if (!list.childElementCount) list.append(element('p', 'Nenhum produto encontrado.', 'sub'));
  }
  function updateSelection() {
    $('unit-price').value = money(products.find(p => String(p.id) === select.value)?.price_cents || 0);
    for (const button of $('product-catalog').querySelectorAll('button')) {
      button.setAttribute('aria-pressed', button.dataset.product === select.value);
    }
  }
  $('product-search').oninput = catalog;
  category.onchange = catalog;
  select.onchange = updateSelection;
  catalog();
  updateSelection();
  async function refreshCart() {
    account = await api('/tables/' + tableNo + '/account');
    cart(account, refreshCart);
  }
  cart(account, refreshCart);
  const orderForm = $('order-form');
  const orderSubmit = orderForm.querySelector('button[type="submit"]');
  orderForm.onsubmit=async(e)=>{e.preventDefault();
    if (orderSubmit.disabled) return;
    orderSubmit.disabled = true;
    try{
    const qty=Number($('quantity').value);if(!Number.isInteger(qty)||qty<=0||qty>999)throw Error('Informe quantidade inteira de 1 a 999.');
    await submitOnce(accountAction(tableNo, 'items', account.id), {product_id:Number(select.value),qty}, async () => {
      await refreshCart();
    });notify('✓ Item registrado na comanda.','good');
  }catch(error){notify('⚠ '+error.message,'warn');}finally{orderSubmit.disabled = false;}};
  $('to-payments').href=qs('pagamentos',tableNo);
}
function payRender(account, refresh){
  const items=$('pay-items');items.replaceChildren();for(const item of account.items){let r=element('div',undefined,'summaryrow');r.append(element('span',item.qty+' × '+item.name),element('b',money(item.qty*item.price_cents)));items.append(r);}
  $('pay-total').textContent=money(account.total_cents);$('pay-paid').textContent=money(account.paid_cents);$('pay-due').textContent=money(account.due_cents);
  const list = $('payment-list');
  list.replaceChildren();
  for (const payment of account.payments) {
    const row = element('tr');
    for (const value of [methods[payment.method], payment.received_cents, payment.applied_cents, payment.change_cents, payment.refunded_cents].map((v,i) => i ? money(v) : v)) {
      row.append(element('td', value));
    }
    const available = payment.applied_cents - payment.refunded_cents;
    if (can('cash.admin') && available > 0) {
      const refund = element('button', 'Estornar', 'btn secondary');
      refund.onclick = async () => {
        const value = prompt('Valor do estorno em reais', (available / 100).toFixed(2).replace('.', ','));
        if (value === null) return;
        const reason = prompt('Motivo do estorno');
        if (!reason) return;
        refund.disabled = true;
        try {
          await submitOnce('/payments/' + payment.id + '/refunds', {reason, amount_cents: cents(value)}, refresh);
          notify('Estorno registrado.', 'good');
        } catch (error) { notify(error.message, 'warn'); refund.disabled = false; }
      };
      row.lastElementChild.append(refund);
    }
    list.append(row);
  }
  $('pay-form').hidden=account.due_cents===0;$('closebutton').disabled=account.due_cents>0||account.items.length===0;
  $('payment-status').textContent=!account.items.length?'ⓘ Registre produtos antes de pagar.':account.due_cents===0?'✓ Conta quitada. Pode encerrar.':'ⓘ Saldo pendente: '+money(account.due_cents);
}
function cents(value, allowZero = false) {
  const decimal = /^(\d+)(?:[.,](\d{1,2}))?$/.exec(String(value).trim());
  if (!decimal) throw Error('Informe um valor com até duas casas decimais.');
  const result = Number(decimal[1] + (decimal[2] || '').padEnd(2, '0'));
  if (!Number.isSafeInteger(result) || result > 100000000 || (!allowZero && result === 0)) {
    throw Error('Valor fora do limite permitido.');
  }
  return result;
}
async function payments(){
  const selector=$('payment-table-select');const listed=(await api('/tables')).filter(t=>t.active&&t.account);
  selector.replaceChildren();let first=element('option','Selecione uma mesa');first.value='';selector.append(first);
  for(const t of listed){const o=element('option','Mesa '+t.number+' — saldo '+money(t.account.due_cents));o.value=t.number;selector.append(o);}
  $('payment-table-hint').textContent=listed.length?listed.length+' comanda(s) aberta(s).':'Nenhuma comanda aberta. Abra uma mesa e registre pedidos.';
  if(listed.some(t=>t.number===tableNo))selector.value=String(tableNo);
  $('payment-table-go').onclick=()=>{if(selector.value){sessionStorage.setItem('barflow-current-table',selector.value);location.href=qs('pagamentos',Number(selector.value));}else notify('Selecione uma comanda.','warn');};
  if(!listed.some(t=>t.number===tableNo)){$('flow-panel').hidden=true;$('empty-state').hidden=true;return;}
  let account=await context();if(!account)return;$('back-to-orders').href=qs('pedidos',tableNo);
  const refreshPayments = async () => {
    account = await api('/tables/' + tableNo + '/account');
    payRender(account, refreshPayments);
    previewChange();
  };
  function previewChange() {
    $('change-preview').textContent = '';
    if ($('pay-method').value !== 'dinheiro' || !$('pay-value').value.trim()) return;
    try { $('change-preview').textContent = 'Troco previsto: ' + money(Math.max(0, cents($('pay-value').value) - account.due_cents)); }
    catch { /* O formulário explica valores inválidos ao enviar. */ }
  }
  function fillAmount(amount) {
    $('pay-value').value = (amount / 100).toFixed(2).replace('.', ',');
    previewChange();
    $('pay-value').focus();
  }
  $('pay-value').oninput = previewChange;
  $('pay-method').onchange = previewChange;
  $('pay-all').onclick = () => fillAmount(account.due_cents);
  $('pay-half').onclick = () => fillAmount(Math.ceil(account.due_cents / 2));
  payRender(account, refreshPayments);
  const paymentForm = $('pay-form');
  const paymentSubmit = paymentForm.querySelector('button[type="submit"]');
  paymentForm.onsubmit=async(e)=>{e.preventDefault();
    if (paymentSubmit.disabled) return;
    paymentSubmit.disabled = true;
    try{
    const r=await submitOnce(accountAction(tableNo, 'payments', account.id), {method:$('pay-method').value,received_cents:cents($('pay-value').value)}, refreshPayments);
    $('pay-value').value='';previewChange();notify('Pagamento registrado: '+money(r.applied_cents)+(r.change_cents?' · Troco '+money(r.change_cents):''),'good');
  }catch(err){notify(err.message,'warn');}finally{paymentSubmit.disabled = false;}};
  $('closebutton').onclick=async()=>{if(!confirm('Encerrar a comanda quitada e baixar o estoque?'))return;try{await api(accountAction(tableNo, 'close', account.id),'POST');sessionStorage.removeItem('barflow-current-table');location.href='index.html';}catch(err){notify(err.message,'warn');}};
}
function tableRow(table,cells){let tr=element('tr');for(const c of cells)tr.append(element('td',String(c)));table.append(tr);}
async function stock() {
  const products = await api('/products');
  const list = $('product-list');
  const form = $('create-product-form');
  const canManage = can('inventory.write');
  let editing = null;
  function edit(product) {
    editing = product;
    $('product-form-title').textContent = product ? 'Editar produto' : 'Novo produto';
    $('product-save').textContent = product ? 'Salvar produto' : 'Cadastrar produto';
    $('product-new').hidden = !product;
    $('prod-name').value = product?.name ?? '';
    $('prod-category').value = product?.category ?? 'Geral';
    $('prod-price').value = product ? (product.price_cents / 100).toFixed(2).replace('.', ',') : '';
    $('prod-stock').value = product?.stock_qty ?? 0;
    $('prod-stock').readOnly = Boolean(product);
    $('prod-track').checked = product?.track_stock ?? true;
    $('prod-active').checked = product?.active ?? true;
    $('prod-name').focus();
  }
  for (const product of products) {
    tableRow(list, [product.name, product.category, money(product.price_cents), product.stock_qty,
      product.track_stock ? 'Sim' : 'Não', product.active ? 'Ativo' : 'Inativo', '']);
    if (canManage) {
      const change = element('button', 'Editar', 'btn secondary');
      change.setAttribute('aria-label', 'Editar ' + product.name);
      change.onclick = () => edit(product);
      list.lastElementChild.lastElementChild.append(change);
    }
    const option = element('option', product.name);
    option.value = product.id;
    $('stock-product').append(option);
  }
  form.hidden = !canManage;
  $('stock-form').hidden = !canManage;
  $('stock-setting-form').hidden = !can('settings.write');
  const settings = await api('/settings');
  $('allow-negative').checked = settings.allow_negative_stock;
  $('product-new').onclick = () => edit(null);
  form.onsubmit = async event => {
    event.preventDefault();
    try {
      await api(editing ? '/products/' + editing.id : '/products', editing ? 'PUT' : 'POST', {
        name: $('prod-name').value, category: $('prod-category').value,
        price_cents: cents($('prod-price').value, true), stock_qty: Number($('prod-stock').value),
        track_stock: $('prod-track').checked, active: $('prod-active').checked,
      });
      location.reload();
    } catch (error) { notify(error.message, 'warn'); }
  };
  $('stock-form').onsubmit = async event => {
    event.preventDefault();
    const button = event.currentTarget.querySelector('button');
    if (button.disabled) return;
    button.disabled = true;
    try {
      await submitOnce('/products/' + $('stock-product').value + '/stock', {
        delta: Number($('stock-delta').value), reason: $('stock-reason').value,
      });
      location.reload();
    } catch (error) { notify(error.message, 'warn'); button.disabled = false; }
  };
  $('stock-setting-form').onsubmit=async event=>{
    event.preventDefault();
    try {
      await api('/settings','PUT',{allow_negative_stock:$('allow-negative').checked});
      notify('Configuração atualizada.','good');
    } catch(error) {notify(error.message,'warn');}
  };
  const movements = await api('/stock/movements');
  for (const movement of movements) tableRow($('movement-list'), [
    movement.product, movement.delta, movement.reason, movement.operator_id, businessDateTime(movement.created_at)
  ]);
}
async function cash(){
  const current=await api('/cash/current');const status=$('cash-status');
  status.textContent=current.open?'Caixa aberto · saldo inicial '+money(current.starting_cash_cents):'Nenhum caixa aberto. Abra o caixa para registrar pagamentos e despesas.';
  $('cash-open-form').hidden=current.open;$('cash-close-form').hidden=!current.open||!can('cash.admin');
  $('expense-form').hidden=!current.open;
  $('cash-adjustment-form').hidden=!current.open||!can('cash.admin');
  if(current.open){
    for(const m of ['pix','dinheiro'])$(m+'-total').textContent=money(current.receipts_cents[m]);
    $('cartao-total').textContent=money(current.receipts_cents.cartao + current.receipts_cents.credito + current.receipts_cents.debito);
    $('cash-in').textContent=money(current.total_receipts_cents);$('cash-out').textContent=money(current.total_expenses_cents);
    $('cash-refunds').textContent=money(current.total_refunds_cents);
    $('cash-supplies').textContent=money(current.supplies_cents);
    $('cash-withdrawals').textContent=money(current.withdrawals_cents);
    $('cash-net').textContent=money(current.net_operations_cents);$('cash-expected').textContent=money(current.expected_cash_cents);
    const data=await api('/cash/ledger');$('cash-ledger').replaceChildren();
    for(const r of data.rows)tableRow($('cash-ledger'),[new Date(r.created_at+'Z').toLocaleString('pt-BR'),r.kind==='entrada'?'ENTRADA':'SAÍDA',r.description,r.method,(r.kind==='saida'?'- ':'+ ')+money(r.amount_cents)]);
  }else{$('cash-ledger').replaceChildren();}
  $('cash-open-form').onsubmit=async e=>{e.preventDefault();try{await api('/cash/open','POST',{starting_cash_cents:Math.max(0,centsOrZero($('cash-start').value))});location.reload();}catch(err){notify(err.message,'warn');}};
  const expenseSubmit = $('expense-form').querySelector('button');
  $('expense-form').onsubmit=async e=>{
    e.preventDefault();
    if (expenseSubmit.disabled) return;
    expenseSubmit.disabled = true;
    try {
    await submitOnce('/cash/expenses',{description:$('expense-description').value,category:$('expense-category').value,method:$('expense-method').value,amount_cents:cents($('expense-amount').value)});
    location.reload();
  }catch(err){notify(err.message,'warn');expenseSubmit.disabled = false;}};
  $('cash-adjustment-form').onsubmit = async event => {
    event.preventDefault();
    const button = event.currentTarget.querySelector('button');
    if (button.disabled) return;
    button.disabled = true;
    try {
      await submitOnce('/cash/adjustments', {
        kind: $('adjustment-kind').value, reason: $('adjustment-reason').value.trim(),
        amount_cents: cents($('adjustment-value').value),
      });
      location.reload();
    } catch (error) { notify(error.message, 'warn'); button.disabled = false; }
  };
  $('cash-close-form').onsubmit=async e=>{e.preventDefault();try{const r=await api('/cash/close','POST',{shift_id:current.id,counted_cash_cents:centsOrZero($('cash-end').value),difference_reason:$('cash-reason').value.trim()||null});alert('Caixa fechado. Previsto: '+money(r.expected_cents)+' · Diferença: '+money(r.difference_cents));location.reload();}catch(err){notify(err.message,'warn');}};
}
function centsOrZero(s){return cents(s, true);}
async function reports(){
  const businessDateTime = (timestamp) => timestamp
    ? new Date(timestamp + 'Z').toLocaleString('pt-BR', { timeZone: 'America/Sao_Paulo' })
    : '—';
  const data=await api('/reports/summary');$('closed-count').textContent=data.closed_accounts;$('report-sales').textContent=money(data.gross_sales_cents);
  $('open-count').textContent=data.open_accounts;$('today-sales').textContent=money(data.today_sales_cents);
  for(const method of ['pix','dinheiro'])$(method+'-report').textContent=money(data.payments_cents[method]);
  $('cartao-report').textContent=money(data.payments_cents.cartao + data.payments_cents.credito + data.payments_cents.debito);
  $('report-list').replaceChildren();for(const row of data.history)tableRow($('report-list'),['#'+row.id,'Mesa '+row.table_number,money(row.total_cents),businessDateTime(row.closed_at)]);
  const today = new Date().toLocaleDateString('en-CA', { timeZone: 'America/Sao_Paulo' });
  $('report-start').value = today;
  $('report-end').value = today;
  const periodForm = $('report-period');
  const consult = periodForm.querySelector('button[type="submit"]');
  const exportLink = $('report-export');
  async function draw(){const start=$('report-start').value,end=$('report-end').value;
    const data=await api('/reports/finance?start='+encodeURIComponent(start)+'&end='+encodeURIComponent(end));
    $('period-in').textContent=money(data.total_receipts_cents);$('period-out').textContent=money(data.total_expenses_cents);
    $('period-refunds').textContent=money(data.total_refunds_cents);
    $('period-ticket').textContent=money(data.average_ticket_cents);
    const leaders = $('top-products');
    leaders.replaceChildren();
    for (const product of data.top_products) {
      const row = element('div', undefined, 'summaryrow');
      const bar = document.createElement('meter');
      bar.min = 0;
      bar.max = data.top_products[0].qty;
      bar.value = product.qty;
      bar.setAttribute('aria-label', product.name + ' — unidades vendidas');
      row.append(element('span', product.name), bar, element('strong', String(product.qty)));
      leaders.append(row);
    }
    if (!leaders.childElementCount) leaders.append(element('p', 'Nenhuma venda encerrada no período.', 'sub'));
    $('period-net').textContent=money(data.net_operations_cents);$('period-closed').textContent=money(data.closed_sales_cents);
    $('period-ledger').replaceChildren();
    for(const r of data.rows)tableRow($('period-ledger'),[businessDateTime(r.created_at),r.kind==='entrada'?'ENTRADA':'SAÍDA',r.description,r.method,(r.kind==='saida'?'- ':'+ ')+money(r.amount_cents)]);
    if(!data.rows.length)tableRow($('period-ledger'),['Sem movimentações no período','','','','']);
    exportLink.href = '/api/reports/finance/csv?' + new URLSearchParams({ start: data.start, end: data.end });
    exportLink.hidden = false;
  }
  async function consultPeriod() {
    if (consult.disabled) return;
    consult.disabled = true;
    exportLink.hidden = true;
    try {
      await draw();
      $('feedback').hidden = true;
    } catch (error) {
      notify(error.message, 'warn');
    } finally {
      consult.disabled = false;
    }
  }
  periodForm.onsubmit = (event) => {
    event.preventDefault();
    consultPeriod();
  };
  await consultPeriod();
}
async function users(){let users=await api('/users');for(const u of users)tableRow($('user-list'),[u.username,u.role,u.active?'Ativo':'Inativo']);
  $('user-form').onsubmit=async e=>{e.preventDefault();try{await api('/users','POST',{username:$('new-username').value,password:$('new-password').value,role:$('new-role').value});location.reload();}catch(err){notify(err.message,'warn');}};
}
async function login(){const form=$('login-form');form.onsubmit=async e=>{e.preventDefault();try{let data=await api('/auth/login','POST',{username:$('username').value,password:$('password').value});sessionStorage.setItem('barflow-csrf',data.csrf_token);location.replace(data.user.must_change_password?'alterar-senha.html':'index.html');}catch(err){notify(err.message,'warn');}};}
async function passwordChange(){
  const form=$('password-change-form');
  const profile=await api('/auth/me');
  $('password-change-hint').textContent=profile.must_change_password?'Troca obrigatória: defina uma senha de entre 12 e 128 caracteres.':'Para atualizar sua senha, informe a atual e escolha uma nova senha de entre 12 e 128 caracteres.';
  form.onsubmit=async e=>{e.preventDefault();try{
    const next=$('new-password').value;
    if(next!==$('confirm-password').value)throw Error('As senhas novas não coincidem.');
    await api('/auth/change-password','POST',{current_password:$('current-password').value,new_password:next});
    sessionStorage.removeItem('barflow-csrf');
    alert('Senha alterada com sucesso. Faça login com sua nova senha.');
    location.replace('login.html');
  }catch(error){notify('⚠ '+error.message,'warn');}};
}
async function auditHistory() {
  const [events, diagnostic] = await Promise.all([api('/audit'), api('/diagnostics')]);
  $('diagnostic').textContent = 'SQLite ativo · esquema ' + diagnostic.schema_version + ' · ' + diagnostic.journal_mode.toUpperCase() + ' · ' + diagnostic.free_storage_mib + ' MiB livres';
  const names = {'product.price': 'Alteração de preço', 'setting.update': 'Configuração', 'user.create': 'Usuário criado'};
  if (!events.length) tableRow($('audit-list'), ['Sem alterações registradas']);
  for (const event of events) tableRow($('audit-list'), [
    businessDateTime(event.created_at), event.actor_id, names[event.action] || event.action, event.subject, event.details
  ]);
}
async function init(){try{
  const page=document.body.dataset.page;
  setupTheme();
  if(page==='login'){await login();return;}
  if(page==='alterar-senha'){await passwordChange();return;}
  me=await api('/auth/me');
  if(me.must_change_password){location.replace('alterar-senha.html');return;}document.querySelectorAll('.user-identity strong').forEach(e=>e.textContent=me.username);document.querySelectorAll('.user-identity small').forEach(e=>e.textContent='Perfil: '+me.role);
  const routes = {
    mesas: 'tables.read', pedidos: 'service.write', pagamentos: 'payments.write',
    estoque: 'inventory.read', caixa: 'cash.write', relatorios: 'reports.read',
    usuarios: 'users.admin', auditoria: 'audit.read',
  };
  if (routes[page] && !can(routes[page])) {
    const home = Object.keys(routes).find(key => can(routes[key]));
    if (home) location.replace(home === 'mesas' ? 'index.html' : home + '.html');
    else notify('Seu perfil não tem acesso às telas operacionais.', 'warn');
    return;
  }
  for (const [id, permission] of [['nav-mesas','tables.read'],['nav-pedidos','service.write'],['nav-pagamentos','payments.write']]) {
    if ($(id) && !can(permission)) $(id).hidden = true;
  }
  for (const control of document.querySelectorAll('[data-permission]')) {
    control.hidden = !can(control.dataset.permission);
  }
  setupNavigation(page);
  void setupCashBadge();
  for(const id of ['reset-demo'])$(id)?.remove();const logout=$('logout-demo');if(logout){logout.onclick=async()=>{try{await api('/auth/logout','POST');}finally{sessionStorage.removeItem('barflow-csrf');location.assign('login.html');}};}
  for(const id of ['nav-pedidos','nav-pagamentos'])if($(id)&&tableNo)$(id).href=qs(id==='nav-pedidos'?'pedidos':'pagamentos',tableNo);
  if(page==='mesas')await tables();if(page==='pedidos')await orders();if(page==='pagamentos')await payments();if(page==='estoque')await stock();if(page==='caixa')await cash();if(page==='relatorios')await reports();if(page==='usuarios')await users();if(page==='auditoria')await auditHistory();
}catch(e){notify('⚠ '+e.message,'warn');}}
document.addEventListener('DOMContentLoaded',init);
