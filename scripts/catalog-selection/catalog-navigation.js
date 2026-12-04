// Catalog filter actions begin
// Above the compact mobile breakpoint the full header stays pinned.
const catalogHeader = document.querySelector('header.catalogHeader');
new ResizeObserver(() => {
  document.documentElement.style.setProperty('--catalog-sticky-header-height',
    catalogHeader.getBoundingClientRect().height + 'px');
}).observe(catalogHeader);
const tabletHeader = matchMedia('(min-width: 651px) and (max-width: 700px)');
function syncTabletCaption() {
  catalogHeader.classList.toggle('catalog-scrolled', tabletHeader.matches && scrollY > 60);
}
window.addEventListener('scroll', syncTabletCaption, {passive: true});
tabletHeader.addEventListener('change', syncTabletCaption);
syncTabletCaption();

function updateCatalogResetBar() {
  const hasField = Array.from(selectionControls()).some(el =>
    el.id !== 'f-sort' && (el.type === 'checkbox' ? el.checked : el.value !== '')
  );
  document.getElementById('catalogResetBar').hidden = !(
    hasField || term || active || brand || curatedId || wizardApplied || document.getElementById('f-stock').checked
  );
}

function clearCatalogFilters() {
  pickerAnswers = {};
  pickerStep = 0;
  document.getElementById('pickerBody').hidden = true;
  document.getElementById('pickerStart').hidden = false;
  resetFilters();
}
document.getElementById('catalogResetAction').onclick = clearCatalogFilters;
document.getElementById('f-reset').onclick = clearCatalogFilters;

const catalogPanel = document.getElementById('catalogFilters');
const mobileFilters = document.getElementById('f-mobile');
mobileFilters.setAttribute('aria-controls', 'catalogFilters');
function setFilterPanel(open) {
  catalogPanel.classList.toggle('open', open);
  mobileFilters.setAttribute('aria-expanded', String(open));
}
function openLinkedFilters() {
  if (location.hash === '#catalogFilters') setFilterPanel(true);
}
openLinkedFilters();
window.addEventListener('hashchange', openLinkedFilters);
document.getElementById('openCatalogFilters').addEventListener('click', () => {
  setFilterPanel(true);
  catalogPanel.scrollIntoView({block:'start'});
});
mobileFilters.onclick = () => {
  const open = !catalogPanel.classList.contains('open');
  setFilterPanel(open);
  if (open) catalogPanel.scrollIntoView({block:'start'});
};
mobileFilters.setAttribute('aria-expanded', String(catalogPanel.classList.contains('open')));

async function copyCatalogSelection(event) {
  const status = document.getElementById(event.currentTarget.getAttribute('aria-describedby'));
  const link = new URL(location.href);
  link.hash = 'resultTitle';
  try {
    await navigator.clipboard.writeText(link.href);
    status.textContent = 'Ссылка скопирована';
  } catch {
    const input = document.createElement('input');
    input.type = 'url';
    input.readOnly = true;
    input.value = link.href;
    input.setAttribute('aria-label', 'Ссылка на подборку');
    status.replaceChildren(input);
    input.focus();
    input.select();
  }
}
document.querySelectorAll('.shareCatalogLink').forEach(button => {
  button.addEventListener('click', copyCatalogSelection);
});
// Catalog filter actions end
