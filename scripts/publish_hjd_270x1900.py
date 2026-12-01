"""Publish the Moscow-stock HJD calender to the existing catalog."""
import ftplib
import json
import os
from pathlib import Path

from publish_jiangchuan_160x110 import BASE, PART, mkdir, publish, read, update_index

SKU = 'HJD-270X1900'
SLUG = SKU.lower()
MEDIA = 'images/' + SLUG
PRODUCT = 'product/' + SLUG
URL = BASE + PRODUCT + '/'


def update_catalog(page, row):
    page = update_index(page, [row])
    badge = 'function availabilityBadge(p){'
    stock = 'if(p.stock_moscow===true)return \'<span class="stockMoscowBadge">В наличии в Москве</span>\';'
    if badge + stock not in page:
        assert page.count(badge) == 1
        page = page.replace(badge, badge + stock)
    media_list = "['HJD-K503','HJD-K601','HJD-K602']"
    expanded = media_list[:-1] + ",'" + SKU + "']"
    if expanded not in page:
        assert page.count(media_list) == 1
        page = page.replace(media_list, expanded)
    return page


def main():
    row, = [r for r in json.loads(Path(PART).read_text()) if r['sku'] == SKU]
    assert row['stock_moscow'] is True and row['price_rub'] == 1336545
    with ftplib.FTP_TLS('p1057897.ftp.ihc.ru', timeout=90) as ftp:
        ftp.login('p1057897_chatgpt', os.environ['FTP_PASSWORD'])
        ftp.prot_p()
        ftp.cwd('www/mne2.ru/catalog')
        original_part = read(ftp, PART)
        items = json.loads(original_part)
        others = [r for i in range(1, 4) for r in json.loads(read(ftp, f'data/part{i}.json'))]
        existing = [r for r in items if r['sku'] == SKU]
        assert not existing or existing == [row], 'Conflicting product record'
        assert not any(r['sku'] == SKU for r in others)
        assert not any(r.get('brand') == row['brand'] and r.get('model') == row['model']
                       and r['sku'] != SKU for r in others + items)
        if not existing:
            items.append(row)
        part = (json.dumps(items, ensure_ascii=False, indent=2) + '\n').encode()
        original_index = read(ftp, 'index.html')
        index = update_catalog(original_index.decode(), row).encode()
        mkdir(ftp, MEDIA)
        media = [*row['images'], row['video'], row['brochure']]
        for url in media:
            assert url.startswith(BASE + MEDIA + '/')
            path = url.removeprefix(BASE)
            publish(ftp, path, Path(path).read_bytes())
        mkdir(ftp, PRODUCT)
        path = PRODUCT + '/index.html'
        publish(ftp, path, Path(path).read_bytes())
        for path, old, updated in [(PART, original_part, part), ('index.html', original_index, index)]:
            if old != updated:
                assert read(ftp, path) == old, 'Concurrent update: ' + path
                publish(ftp, path, updated)
        ftp.cwd('..')
        sitemap = read(ftp, 'sitemap.xml')
        entry = ('<url><loc>' + URL + '</loc></url>').encode()
        if entry not in sitemap:
            assert sitemap.count(b'</urlset>') == 1 and URL.encode() not in sitemap
            revised = sitemap.replace(b'</urlset>', b'  ' + entry + b'\n</urlset>')
            assert read(ftp, 'sitemap.xml') == sitemap
            publish(ftp, 'sitemap.xml', revised)


if __name__ == '__main__':
    main()
