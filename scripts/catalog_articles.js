function catalogArticle(p) {
  const sku = String(p.sku || '').trim();
  return sku && !/^не\s+указан$/i.test(sku) ? sku : String(p.avito_id || '');
}
function catalogCardTitle(p) {
  const code = catalogArticle(p);
  if (!code) return p.title;
  const parts = code.split(/[\s_‐‑–—-]+/);
  const escaped = parts.map(part => part.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'));
  const pattern = new RegExp('(^|[^\\p{L}\\p{N}_])(' + escaped.join('[\\s_‐‑–—-]*') + ')(?![\\p{L}\\p{N}_])', 'giu');
  const outside = p.title.replace(pattern, '$1').toLowerCase();
  const brand = (p.brand || '').trim();
  let keep = brand && parts[0].toLowerCase() === brand.toLowerCase() && !outside.includes(brand.toLowerCase()) ? brand : '';
  const modes = {Cold:'холодный', Warm:'с подогревом', Hot:'горячий'};
  const mode = modes[parts[parts.length - 1]];
  if (brand === 'Fulei' && mode && !/холод|подогрев|горяч/.test(outside)) keep = mode;
  return p.title.replace(pattern, (_, left) => left + keep).replace(/\s+/g, ' ')
    .replace(/\s+([,;:)])/g, '$1').replace(/^[ ·,;:—–-]+|[ ·,;:—–-]+$/g, '') || p.title;
}
function catalogCardArticle(p) {
  const code = catalogArticle(p);
  const model = catalogLabel(p.model);
  const separateModel = model && model !== code && !p.title.toLowerCase().includes(model.toLowerCase());
  return (separateModel ? '<small>'+esc(model)+'</small>' : '') +
    '<small class="productSku" style="display:block;overflow-wrap:anywhere">Артикул: <bdi>'+esc(code)+'</bdi></small>';
}
function prepareCatalogRows(records) {
  const keys = new Set();
  return records.filter(p => {
    const code = catalogArticle(p).toUpperCase();
    if (code && keys.has(code)) return false;
    if (code) keys.add(code);
    return true;
  });
}
