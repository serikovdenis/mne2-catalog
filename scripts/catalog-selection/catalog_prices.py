"""Apply the catalog's unit-aware prices to the current published HTML."""

FORMATTER = """const catalogRubles = new Intl.NumberFormat('ru-RU');
function hasCatalogPrice(product) {
  const price = product.price_rub;
  return (typeof price === 'number' || typeof price === 'string') &&
    Number.isFinite(Number(price)) && Number(price) > 0;
}
function catalogPriceLabel(product) {
  if (!hasCatalogPrice(product)) return 'Цена по запросу';
  const unit = (product.price_unit || '').trim();
  return catalogRubles.format(product.price_rub) + ' ₽' + (unit ? '/' + unit : '');
}
"""


def apply_catalog_prices(page):
    anchor = 'function photoTag('
    if FORMATTER not in page:
        if page.count(anchor) != 1:
            raise ValueError('Missing price formatter insertion point')
        page = page.replace(anchor, FORMATTER + anchor, 1)

    legacy = "new Intl.NumberFormat('ru-RU').format(p.price_rub)+' ₽':'Цена по запросу'"
    changes = [
        ("(p.price_rub?" + legacy + ")", "esc(catalogPriceLabel(p))"),
        ("(p.price_rub>100?" + legacy + ")", "esc(catalogPriceLabel(p))"),
        ("let cost=p.price_rub?" + legacy, "let cost=catalogPriceLabel(p)"),
        ("<h2>'+cost+'</h2>", "<h2>'+esc(cost)+'</h2>"),
        ("esc(item.sku)+' · Цена по запросу →", "esc(item.sku)+' · '+esc(catalogPriceLabel(item))+' →"),
        ("document.getElementById('f-priced').checked||p.price_rub>100",
         "document.getElementById('f-priced').checked||hasCatalogPrice(p)"),
    ]
    for old, new in changes:
        if old in page:
            if page.count(old) != 1:
                raise ValueError('Ambiguous catalog price expression: ' + old)
            page = page.replace(old, new, 1)
        elif new not in page:
            raise ValueError('Missing catalog price expression: ' + old)
    if page.count('esc(catalogPriceLabel(p))') != 2:
        raise ValueError('Both catalog grids must use the shared price label')
    return page
