"""Connect each catalog view to the separate product name and SKU fields."""
from pathlib import Path
import re

JS = Path(__file__).with_name('catalog_articles.js').read_text()


CONTENT = Path(__file__).with_name('catalog_content.js').read_text()
SPEC_CSS = '<style id="catalog-product-specs">.catalogProductSpecs dl{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);margin:0}.catalogProductSpecs dt,.catalogProductSpecs dd{padding:8px 4px;margin:0;border-bottom:1px solid #d9dee3;overflow-wrap:anywhere}.catalogProductSpecs dt{font-weight:600}</style>'

def wire(page):
    start = re.search(r'^(?:let sharedProductTitles=|function catalogArticle\(|function applyCatalogRecords\()', page, re.M)
    if start is None:
        raise ValueError('Catalog data loader is missing')
    end = page.index('function applyCatalogRecords(', start.start())
    page = page[:start.start()] + JS + page[end:]
    page = page.replace(' items=records;', ' items=prepareCatalogRows(records);')
    page = page.replace("esc(p.title)+'</a></h3>'", "esc(catalogCardTitle(p))+'</a></h3>'")
    page = page.replace("+'</a></h3>'+modelLabel(p)", "+'</a></h3>'+catalogCardArticle(p)")
    page = page.replace("+'</a></h3>'+catalogCardModel(p)", "+'</a></h3>'+catalogCardArticle(p)")
    page = page.replace("'<h2>'+esc(p.title)", "'<h2>'+esc(catalogCardTitle(p))")
    page = page.replace("orderMeta\">'+esc(p.title)", "orderMeta\">'+esc(catalogCardTitle(p))")
    page = page.replace("Артикул: '+esc(p.sku)", "Артикул: '+esc(catalogArticle(p))")
    page = page.replace("'Артикул: '+p.sku", "'Артикул: '+catalogArticle(p)")
    page = page.replace("'Модель: '+p.title", "'Модель: '+catalogCardTitle(p)")
    page = page.replace('esc(item.title)', 'esc(catalogCardTitle(item))').replace("esc(item.sku)+' · '", "esc(catalogArticle(item))+' · '")
    page = page.replace('[p.title,p.model,p.sku,p.brand]', '[p.title,p.model,p.sku,catalogArticle(p),p.brand]')
    # The detail header already identifies the item when its order form is open.
    order_title = """orderMeta">'+esc(catalogCardTitle(p))"""
    for repeat in ("+'<br>Артикул: '+esc(catalogArticle(p))",
                   "+(p.size_group==='JC-57A-B73-02'?'':'<br>Артикул: '+esc(catalogArticle(p)))"):
        page = page.replace(order_title + repeat, order_title)
    if page.count("+'</a></h3>'+catalogCardArticle(p)") != 2:
        raise ValueError('Both card renderers must show an article number')
    old = re.search(r'function pickerAttributes\(p\)\{.*?(?=const pickerStepDefinitions=)', page, re.S)
    if old:
        start = page.find('// The catalog filters, product picker and specification tables')
        if start < 0:
            start = old.start()
        page = page[:start] + CONTENT + '\n' + page[old.end():]
    else:
        raise ValueError('Missing catalog picker')
    page = page.replace('const label=catalogLabel(p.brand);return label?', 'const label=catalogDisplayBrand(p);return label?')
    page = re.sub(r"let desc=p\.description\|\|'';let clean=.*?;let cost=", 'let cost=',page)
    old_description = "(clean?'<div class=\"fullDescription\"><h3>Описание и характеристики</h3><p>'+esc(clean)+'</p></div>':'<p>Описание уточняется</p>')"
    page = page.replace(old_description, 'catalogContentHtml(p)')
    if '+catalogContentHtml(p)+' not in page:
        raise ValueError('Missing product detail renderer')
    page = page.replace("pickerMatch(p)&&p.width_mm>0","pickerMatch(p)&&pickerAttributes(p).width")
    page = page.replace("p.width_mm!=null&&p.width_mm", "pickerAttributes(p).width!==''&&Number(pickerAttributes(p).width)")
    page = page.replace('<option value="6">6 позиций</option></select>', '<option value="6">6 позиций</option><option value="8">8 позиций</option></select>')
    if 'id="catalog-product-specs"' not in page:
        page = page.replace('</head>', SPEC_CSS + '</head>',1)
    return page


def wire_photo_search(page):
    start = '// Shared product names and articles'
    end = '// End shared product names and articles'
    helpers = start + '\n' + JS.split('function catalogCardArticle(')[0] + end + '\n'
    if start in page:
        page = re.sub(re.escape(start) + r'.*?' + re.escape(end) + r'\n', lambda _: helpers, page, count=1, flags=re.S)
    else:
        anchor = 'async function fetchCatalog()'
        if page.count(anchor) != 1:
            raise ValueError('Photo search catalog loader missing')
        page = page.replace(anchor, helpers + anchor, 1)
    page = page.replace('row.p.title||row.sku', 'catalogCardTitle(row.p)')
    page = page.replace("'Артикул: '+row.sku", "'Артикул: '+catalogArticle(row.p)")
    page = page.replace("encodeURIComponent(row.sku)", "encodeURIComponent(catalogArticle(row.p))")
    if 'a.textContent=catalogCardTitle(row.p)' not in page or "'Артикул: '+catalogArticle(row.p)" not in page:
        raise ValueError('Photo search identity fields missing')
    insert = "if(catalogDisplayBrand(row.p)){const b=document.createElement('small');b.textContent=catalogDisplayBrand(row.p);card.append(b);}"
    if insert not in page:
        page = page.replace("card.append(im);const a=", "card.append(im);"+insert+"const a=")
    return page
