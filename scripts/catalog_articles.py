"""Connect each catalog view to the separate product name and SKU fields."""
from pathlib import Path
import re

JS = Path(__file__).with_name('catalog_articles.js').read_text()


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
    if page.count("+'</a></h3>'+catalogCardArticle(p)") != 2:
        raise ValueError('Both card renderers must show an article number')
    return page
