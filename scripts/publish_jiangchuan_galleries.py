"""Refresh photos and descriptions for the 13 recently added JiangChuan presses."""
from concurrent.futures import ThreadPoolExecutor
import ftplib
import html
import json
import os
from pathlib import Path
import re
from urllib.request import urlopen

from publish_jiangchuan_160x110 import (
    ADDITIONAL_SUFFIXES, BASE, BOOTSTRAP, PART, SUFFIXES, mkdir, publish, read,
)

SLUGS = set(SUFFIXES + ADDITIONAL_SUFFIXES)
MEDIA = 'images/jiangchuan-jc8'
FIELDS = ('image', 'images', 'description')
GALLERY = re.compile(r'(<div class="gallery product-panel">).*?(</div>)', re.S)
DESCRIPTION = re.compile(r'(<div class="description">).*?(</div>)', re.S)
STRUCTURED = re.compile(r'(<script type="application/ld\+json">)(.*?)(</script>)', re.S)
CAPTION = '<p class="description jc8-gallery-caption" style="grid-column:1/-1;margin:0;font-size:13px">Заводские фото серии. Пропорции плиты и столов зависят от выбранного размера.</p>'


def replace_once(pattern, render, page):
    updated, count = pattern.subn(render, page, count=1)
    assert count == 1, pattern.pattern
    return updated


def update_records(records, updates):
    assert sum(r['sku'] in updates for r in records) == len(updates)
    return [dict(row, **{field: updates[row['sku']][field] for field in FIELDS})
            if row['sku'] in updates else row for row in records]


def update_catalog(page, updates):
    def render(match):
        rows = update_records(json.loads(match[2]), updates)
        payload = json.dumps(rows, ensure_ascii=False, separators=(',', ':')).replace('<', r'\u003c')
        return match[1] + payload + match[3]

    return replace_once(BOOTSTRAP, render, page)


def update_page(page, row):
    label = html.escape(row['title'], quote=True)
    photos = []
    for number, url in enumerate(row['images'], 1):
        loading = 'eager' if number == 1 else 'lazy'
        photos.append(
            f'<a href="{url}"><img src="{url}" alt="{label}, заводской ракурс {number}" '
            f'loading="{loading}" width="800" height="800"></a>'
        )
    page = page.replace(CAPTION, '')
    page = replace_once(GALLERY, lambda m: m[1] + ''.join(photos) + CAPTION + m[2], page)
    page = replace_once(DESCRIPTION, lambda m: m[1] + html.escape(row['description']) + m[2], page)

    def structured(match):
        data = json.loads(match[2])
        assert data['sku'] == row['sku']
        data.update(image=row['images'], description=row['description'])
        return match[1] + json.dumps(data, ensure_ascii=False) + match[3]

    return replace_once(STRUCTURED, structured, page)


def main():
    rows = json.loads(Path(PART).read_text())
    updates = {row['sku']: row for row in rows if row['sku'].lower() in SLUGS}
    assert len(updates) == len(SLUGS)
    files = {url.removeprefix(BASE) for row in updates.values() for url in row['images']}
    assert all(path.startswith(MEDIA + '/') and Path(path).is_file() for path in files)

    with ftplib.FTP_TLS('p1057897.ftp.ihc.ru', timeout=70) as ftp:
        ftp.login('p1057897_chatgpt', os.environ['FTP_PASSWORD'])
        ftp.prot_p()
        ftp.cwd('www/mne2.ru/catalog')
        part = update_records(json.loads(read(ftp, PART)), updates)
        catalog = update_catalog(read(ftp, 'index.html').decode(), updates)
        pages = {}
        for sku, row in updates.items():
            path = f'product/{sku.lower()}/index.html'
            pages[path] = update_page(read(ftp, path).decode(), row)
        mkdir(ftp, MEDIA)
        for path in sorted(files):
            publish(ftp, path, Path(path).read_bytes())
        for path, page in pages.items():
            publish(ftp, path, page.encode())
        publish(ftp, PART, (json.dumps(part, ensure_ascii=False, indent=2) + '\n').encode())
        publish(ftp, 'index.html', catalog.encode())

    token = os.environ['GITHUB_RUN_ID']

    def verify(item):
        path, page = item
        with urlopen(BASE + path + '?gallery=' + token, timeout=35) as response:
            assert response.read().decode() == page, path
        print('LIVE_OK', path, flush=True)

    with ThreadPoolExecutor(max_workers=6) as pool:
        list(pool.map(verify, pages.items()))


if __name__ == '__main__':
    main()
