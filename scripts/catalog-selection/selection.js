const selectionControls = () => document.querySelectorAll('select[id^="f-"],input[id^="f-"]:not(#f-stock)');
function restoreSelection() {
  const params = new URLSearchParams(location.search);
  const query = document.getElementById('query');
  query.value = params.get('q') || '';
  term = query.value.trim().toLowerCase();
  brand = items.find(p => p.brand && p.brand.toLowerCase() === (params.get('brand') || '').toLowerCase())?.brand || '';
  document.getElementById('brand').value = brand;
  active = categories.find(c => c.id === params.get('category'))?.id || '';
  curatedId = curated.find(c => c.id === params.get('collection'))?.id || '';
  for (const el of selectionControls()) {
    const value = params.get(el.id.slice(2));
    if (el.type === 'checkbox') el.checked = value === '1';
    else el.value = value || (el.id === 'f-sort' ? 'name' : '');
  }
  pickerAnswers = Object.fromEntries(pickerStepDefinitions.filter(s => params.has('pick-'+s.key)).map(s => [s.key,params.get('pick-'+s.key)]));
  wizardApplied = Object.keys(pickerAnswers).length > 0;
  pageSize = brand ? Math.max(24,items.length) : Math.max(24,Math.min(items.length,Number(params.get('limit')) || 24));
}
function syncSelection() {
  if (!items.length) return;
  const url = new URL(location.href);
  if (url.searchParams.has('sku')) return;
  const set = (key,value) => value ? url.searchParams.set(key,value) : url.searchParams.delete(key);
  set('q',document.getElementById('query').value.trim());
  set('brand',brand); set('category',active); set('collection',curatedId);
  set('limit',!brand && pageSize > 24 ? String(pageSize) : '');
  for (const el of selectionControls()) {
    const value = el.type === 'checkbox' ? (el.checked ? '1' : '') : el.value;
    set(el.id.slice(2),el.id === 'f-sort' && value === 'name' ? '' : value);
  }
  for (const step of pickerStepDefinitions) set('pick-'+step.key,wizardApplied ? pickerAnswers[step.key] : '');
  if (url.href !== location.href) history.replaceState(history.state,'',url);
}
document.getElementById('shareSelection').addEventListener('click',async () => {
  const link = new URL(location.href);
  link.hash = 'resultTitle';
  const status = document.getElementById('shareSelectionStatus');
  try {
    await navigator.clipboard.writeText(link.href);
    status.textContent = 'Ссылка скопирована';
  } catch {
    const input = document.createElement('input');
    input.type = 'url'; input.readOnly = true; input.value = link.href;
    input.setAttribute('aria-label','Ссылка на подборку');
    status.replaceChildren(input); input.focus(); input.select();
  }
});
