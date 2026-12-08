const catalogAdditionTimes = JSON.parse(document.getElementById('catalogAdditionTimes').textContent);

function catalogAddedAt(product) {
  const key = product.avito_id ? 'avito:' + product.avito_id : product.sku;
  if (Object.hasOwn(catalogAdditionTimes, key)) return catalogAdditionTimes[key];
  const published = Date.parse(product.added_at);
  // New feed entries can arrive before the published history is refreshed.
  return Number.isFinite(published) ? published / 1000 : Number.MAX_SAFE_INTEGER;
}

function compareNewestCatalogProducts(a, b) {
  return catalogAddedAt(b) - catalogAddedAt(a) || compareCatalogProducts(a, b, 'popular');
}
