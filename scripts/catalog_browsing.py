"""Preserve catalog browsing controls across edits and rebuilds."""
import argparse
import ftplib
import io
import json
import os
import ssl
import time
import re
from datetime import datetime
from pathlib import Path

SEED = Path(__file__).with_name('catalog_addition_history.json')
SNAPSHOT = re.compile(r'(<script id="catalogAdditionTimes" type="application/json">)(.*?)(</script>)', re.S)
FILE = 'data/added-at.json'


def publication_times(page, saved, rows, observed_at):
    # The seed groups historical catalog imports by their first publication.
    history = {key: int(stamp) for stamp, keys in json.loads(SEED.read_text()).items() for key in keys}
    embedded = SNAPSHOT.search(page)
    for existing in (json.loads(embedded[2]) if embedded else {}, saved):
        if not isinstance(existing, dict) or not all(type(v) is int and v > 0 for v in existing.values()):
            raise ValueError('Invalid catalog addition history')
        history.update(existing)
    for row in rows:
        key = 'avito:' + str(row['avito_id']) if row.get('avito_id') else row['sku']
        if key not in history:
            stamp = row.get('added_at')
            if stamp:
                parsed = datetime.fromisoformat(stamp)
                if parsed.tzinfo is None:
                    raise ValueError('Expected a time zone in added_at')
                history[key] = int(parsed.timestamp())
            else:
                history[key] = observed_at
    return history


def install(page, history):
    payload = json.dumps(history, ensure_ascii=False, sort_keys=True, separators=(',', ':')).replace('<', r'\u003c')
    if SNAPSHOT.search(page):
        page = SNAPSHOT.sub(lambda m: m[1]+payload+m[3], page, count=1)
    else:
        anchor = '<script id="catalogViewsSnapshot"'
        if page.count(anchor) != 1:
            raise ValueError('Cannot locate catalog ranking snapshot')
        page = page.replace(anchor, '<script id="catalogAdditionTimes" type="application/json">'+payload+'</script>\n'+anchor)
    popular = '<option value="popular">По популярности</option>'
    newest = '<option value="newest">Сначала новинки</option>'
    if newest not in page:
        if page.count(popular) != 1:
            raise ValueError('Cannot locate catalog sort options')
        page = page.replace(popular, popular+newest)
    js = Path(__file__).with_name('catalog_newest.js').read_text().rstrip()
    css = Path(__file__).with_name('catalog_sidebar.css').read_text().rstrip()
    script_tag = '<script id="catalog-newest-sort">'
    style_tag = '<style id="catalog-sidebar-scroll">'
    for tag, source, closing in [(style_tag, css, '</style>'), (script_tag, js, '</script>')]:
        block = tag+'\n'+source+'\n'+closing
        if tag in page:
            page = re.sub(re.escape(tag)+r'.*?'+re.escape(closing), lambda _:block, page, count=1, flags=re.S)
        elif tag == style_tag:
            page = replace_once(page, '</head>', block+'\n</head>')
        else:
            # The history exists before this classic script runs, including offline.
            end = SNAPSHOT.search(page).end()
            page = page[:end]+'\n'+block+page[end:]
    old = 'found.sort((a,b)=>compareCatalogProducts(a,b,sort));'
    new = "found.sort(sort==='newest' ? compareNewestCatalogProducts : (a,b)=>compareCatalogProducts(a,b,sort));"
    if new not in page:
        page = replace_once(page, old, new)
    return order_categories(page)


CATEGORY_ORDER = """// Catalog categories follow the number of published models.
function catalogCategoriesByCount() {
  const counts = new Map();
  for (const product of items) {
    counts.set(product.category, (counts.get(product.category) || 0) + 1);
  }
  return categories.map((category, index) => ({
    category, index, count: counts.get(category.id) || 0
  })).sort((a, b) => b.count - a.count || a.index - b.index)
    .map(entry => entry.category);
}
function catalogCategoryGroups(render) {
  const supplies = new Set(['parts', 'print-inks', 'transfer-media', 'print-chem']);
  const ordered = catalogCategoriesByCount();
  const equipment = ordered.filter(category => !supplies.has(category.id));
  const materials = ordered.filter(category => supplies.has(category.id));
  return equipment.map(render).join('') + (materials.length
    ? '<section class="catalog-supply-group" aria-labelledby="catalog-supplies-heading">'
      + '<h2 id="catalog-supplies-heading">Расходные материалы и запчасти</h2>'
      + '<div class="catalog-supply-grid">' + materials.map(render).join('') + '</div></section>'
    : '');
}
// End catalog category count ordering.
"""

CATEGORY_GROUP_CSS = """<style id="catalog-category-groups">
#categories > .catalog-supply-group {
  grid-column: 1 / -1;
  min-width: 0;
  margin-top: 8px;
  padding-top: 22px;
  border-top: 1px solid #dce5ef;
}
#categories .catalog-supply-group > h2 {
  margin: 0 0 16px;
  color: #172c44;
  font-size: 20px;
  line-height: 1.3;
}
#categories .catalog-supply-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 14px;
}
#categories .catalog-supply-grid .category {
  min-height: 0;
  padding: 18px;
}
#categories .catalog-supply-grid .category-icon {
  width: 3rem;
  height: 3rem;
  margin-bottom: 10px;
}
#categories .catalog-supply-grid .category strong {
  font-size: 17px;
  line-height: 1.3;
}
@media (max-width: 900px) {
  #categories .catalog-supply-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
@media (max-width: 480px) {
  #categories .catalog-supply-grid { gap: 10px; }
}
</style>"""


def order_categories(page):
    # The newer storefront owns its parent/child menu. Do not rewrite it with
    # the retired flat renderer or alter its ordering/styles.
    hierarchical = 'function siteCategoryMenu(){'
    hierarchy_render = "document.getElementById('categories').innerHTML=siteCategoryMenu();"
    if hierarchical in page or hierarchy_render in page:
        if page.count(hierarchical) != 1 or page.count(hierarchy_render) != 1:
            raise ValueError('Incomplete hierarchical catalog category renderer')
        return page
    start = '// Catalog categories follow the number of published models.'
    end = '// End catalog category count ordering.'
    if start in page:
        page, count = re.subn(re.escape(start) + r'.*?' + re.escape(end) + r'\n?',
                             lambda _: CATEGORY_ORDER, page, count=1, flags=re.S)
        if count != 1:
            raise ValueError('Missing category ordering block')
    else:
        page = replace_once(page, 'function showCategories(){',
                            CATEGORY_ORDER + 'function showCategories(){')
    renderer = "document.getElementById('categories').innerHTML="
    original = renderer + 'categories.map('
    ordered = renderer + 'catalogCategoriesByCount().map('
    grouped = renderer + 'catalogCategoryGroups('
    previous_count = page.count(original) + page.count(ordered)
    if previous_count + page.count(grouped) != 2:
        raise ValueError('Expected both catalog category renderers')
    pattern = (re.escape(renderer)
               + r"(?:categories\.map|catalogCategoriesByCount\(\)\.map)\((.*?)\)\.join\(''\);")
    page, count = re.subn(pattern, lambda m: grouped + m[1] + ');', page)
    if count != previous_count:
        raise ValueError('Could not group all catalog category renderers')
    style = '<style id="catalog-category-groups">'
    if style in page:
        page, count = re.subn(re.escape(style) + r'.*?</style>',
                             lambda _: CATEGORY_GROUP_CSS, page, count=1, flags=re.S)
        if count != 1:
            raise ValueError('Missing category group styles')
    else:
        page = replace_once(page, '</head>', CATEGORY_GROUP_CSS + '\n</head>')
    return page


def replace_once(text, anchor, replacement):
    if text.count(anchor) != 1:
        raise ValueError('Expected one occurrence of '+anchor)
    return text.replace(anchor, replacement, 1)


def read(ftp, path):
    out = io.BytesIO()
    ftp.retrbinary('RETR '+path, out.write)
    return out.getvalue()


def optional_registry(ftp):
    try:
        return read(ftp, FILE)
    except ftplib.error_perm as error:
        if not str(error).startswith('550'):
            raise
        return None


def publish(ftp, path, previous, content):
    if previous == content:
        return
    temp = path+'.browsing-'+os.environ['GITHUB_RUN_ID']+'.tmp'
    ftp.storbinary('STOR '+temp, io.BytesIO(content))
    current = optional_registry(ftp) if path == FILE else read(ftp, path)
    if current != previous or read(ftp, temp) != content:
        ftp.delete(temp)
        raise RuntimeError('Catalog changed during publication: '+path)
    ftp.rename(temp, path)
    if read(ftp, path) != content:
        raise RuntimeError('Could not verify '+path)


def main(check_only=False):
    with ftplib.FTP_TLS('p1057897.ftp.ihc.ru', context=ssl.create_default_context(), timeout=60) as ftp:
        ftp.login('p1057897_chatgpt', os.environ['FTP_PASSWORD'])
        ftp.prot_p()
        ftp.cwd('www/mne2.ru/catalog')
        before = read(ftp, 'index.html')
        page = before.decode()
        rows = json.loads(re.search(r'<script id="catalogBootstrap"[^>]*>(.*?)</script>', page, re.S)[1])
        previous = optional_registry(ftp)
        saved = json.loads(previous) if previous is not None else {}
        dates = publication_times(page, saved, rows, int(time.time()))
        rendered = install(page, dates)
        if install(rendered, dates) != rendered:
            raise RuntimeError('Catalog transformation is not repeatable')
        payload = (json.dumps(dates, ensure_ascii=False, sort_keys=True, separators=(',', ':'))+'\n').encode()
        if not check_only:
            publish(ftp, FILE, previous, payload)
            publish(ftp, 'index.html', before, rendered.encode())
        else:
            print('Read-only preflight; FTP untouched. Index changes:', rendered.encode() != before,
                  'history changes:', payload != previous)
        print('Verified catalog browsing for', len(rows), 'products.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--check', action='store_true')
    main(parser.parse_args().check)
