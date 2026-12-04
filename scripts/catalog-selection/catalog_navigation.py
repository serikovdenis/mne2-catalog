"""Apply the category icons and filter navigation to a catalog page in place."""
from pathlib import Path

ASSETS = Path(__file__).parent


def apply_navigation(page):
    def replace(old, new, count=1):
        nonlocal page
        if page.count(new) == count:
            return
        if page.count(old) != count:
            raise ValueError("Unexpected catalog markup near " + old[:90])
        page = page.replace(old, new, count)

    def icon(paths):
        return ('<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false">'
                + paths + '</svg>')

    sliders = icon('<path d="M3 7h7m5 0h6M3 17h12m5 0h1"/><circle cx="12" cy="7" r="2.5"/><circle cx="17" cy="17" r="2.5"/>')
    replace('id="f-mobile" type="button">Фильтры ☷</button>',
            'id="f-mobile" type="button">Фильтры' + sliders + '</button>')
    link = icon('<path d="m10 14 4-4m-6 2-2 2a3.5 3.5 0 0 0 5 5l3-3m2-4 2-2a3.5 3.5 0 0 0-5-5l-3 3"/>')
    cross = icon('<path d="m6 6 12 12M18 6 6 18"/>')

    # Refresh owned asset blocks on subsequent deployments.
    def block(start, end, contents, anchor):
        nonlocal page
        if start in page:
            begin = page.index(start)
            finish = page.index(end, begin) + len(end)
            page = page[:begin] + contents + page[finish:]
        else:
            replace(anchor, contents + '\n' + anchor)

    style_tag = '<style id="catalog-navigation-style">'
    block(style_tag, '</style>', style_tag + '\n' + (ASSETS / 'catalog-navigation.css').read_text() + '</style>', '</head>')
    sprite = (ASSETS / 'category-icons.svg').read_text().strip()
    block('<svg id="catalog-category-symbols"', '</svg>', sprite, '<div class="categories" id="categories">')
    replace("""<span class="symbol">'+c.symbol+'</span>""", """<svg class="category-icon" viewBox="0 0 64 64" aria-hidden="true" focusable="false"><use href="#cat-'+c.id+'"></use></svg>""", 2)
    for label in ('c.name', 'esc(c.name)'):
        replace("<strong>'+" + label + "+'</strong>", "<strong>'+catalogCategoryLabel(" + label + ")+'</strong>")
    replace('function showCategories(){', """function catalogCategoryLabel(name){
  return name.replace('Многофункциональные', 'Много&shy;функ&shy;циональные')
    .replace('термосклеивания', 'термо&shy;склеивания')
    .replace('Сублимационные', 'Сублима&shy;ционные');
}
function showCategories(){""")

    bar = ('<div id="catalogResetBar" hidden><button type="button" id="catalogResetAction">'
           'Сбросить фильтры' + cross + '</button></div>')
    # Place the sticky reset immediately after the full header and before the results.
    page = page.replace('<body>' + bar + '<header ', '<body><header ', 1)
    page = page.replace(bar + '</header>', '</header>', 1)
    replace('</header>', '</header>' + bar)
    quick = ('<div class="catalogQuickActions"><a href="#catalogFilters" id="openCatalogFilters">'
             + sliders + 'Фильтры</a><button type="button" class="shareCatalogLink" '
             'aria-describedby="quickShareStatus">' + link + 'Скопировать ссылку на подборку</button>'
             '<span role="status" id="quickShareStatus"></span></div>')
    replace('<section class="guidedPicker"', quick + '\n<section class="guidedPicker"')
    replace('<button type="button" id="shareSelection">Скопировать',
            '<button type="button" id="shareSelection" class="shareCatalogLink" aria-describedby="shareSelectionStatus">' + link + 'Скопировать')
    replace('id="f-reset">Сбросить фильтры', 'id="f-reset">' + cross + 'Сбросить фильтры')
    replace('function syncSelection() {\n  if (!items.length) return;',
            'function syncSelection() {\n  if (!items.length) return;\n  updateCatalogResetBar();')
    navigation = (ASSETS / 'catalog-navigation.js').read_text().strip()
    start = "document.getElementById('shareSelection').addEventListener('click',async () => {"
    if start in page:
        begin = page.index(start)
        finish = page.index('\n});', begin) + len('\n});')
        page = page[:begin] + navigation + page[finish:]
    else:
        block('// Catalog filter actions begin', '// Catalog filter actions end', navigation, 'const onLoaded=()=>')
    return page
