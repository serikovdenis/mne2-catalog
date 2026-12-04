"""Publish verified JiangChuan product facts and supplier photos."""
import ftplib
import html
import json
import os
from pathlib import Path
import re
from urllib.parse import urlsplit

from catalog_footer import with_footer_edge

from publish_jiangchuan_160x110 import BASE, BOOTSTRAP, mkdir, publish, read, update_index
from publish_jiangchuan_galleries import CAPTION, STRUCTURED, update_page

TARGETS = {
    **{f'JC-6-{i:02}': 4 for i in range(1, 5)},
    'JC-1AD-B58-01': 3, 'JC-1AD-B58-02': 3, 'JC-16G-B39-01': 2,
    'JC-16G-B39-02': 2, 'JC-56D-B71-01': 4,
    'JC-27B-B37-01': 2, 'JC-27C-B38-01': 2,
    'JC-7ADF-B60-01': 2, 'JC-7ADF-B60-02': 2, 'JC-7ADF-B60-03': 4,
    'JC-7ADF-B60-04': 2, 'JC-7ADF-B60-05': 2, 'JC-7ADF-B60-06': 4,
    'JC-7ADF-B60-07': 3, 'JC-7B-2020': 4,
}
NEW_SKU = 'JC-7B-2020'
MEDIA = 'images/jiangchuan-factory-details'
FIELDS = ('title', 'description', 'image', 'images', 'stations', 'width_mm',
          'size_cm', 'sliding_table', 'head_movement', 'thermoplate_count', 'pressing_motion')


def update_records(records, updates):
    revised = []
    for row in records:
        source = updates.get(row['sku'])
        if source:
            row = dict(row, **{key: source[key] for key in FIELDS if key in source})
            if row['sku'].startswith('JC-7ADF-'):
                row.pop('table_layout', None)
                if source.get('table_layout'):
                    row['table_layout'] = source['table_layout']
        revised.append(row)
    return revised


def update_catalog(page, updates):
    match = BOOTSTRAP.search(page)
    rows = update_records(json.loads(match[2]), updates)
    payload = json.dumps(rows, ensure_ascii=False, separators=(',', ':')).replace('<', r'\u003c')
    page = page[:match.start(2)] + payload + page[match.end(2):]
    page = update_index(page, [updates[NEW_SKU]])
    for sku, row in updates.items():
        path = '/catalog/product/' + sku.lower() + '/'
        page = re.sub(r'(<a href="' + re.escape(path) + r'">)[^<]+(</a>)',
                      lambda m: m[1] + html.escape(row['title'] + ' · ' + sku) + m[2], page)
    return page


def component(page, pattern, content):
    return re.sub(pattern, lambda m: m[1] + content + m[2], page, count=1, flags=re.S)


def render_page(page, row):
    sku = row['sku']
    title = html.escape(row['title'] + ' — ' + sku)
    page = component(page, r'(<title>).*?(</title>)', title + ' | MNE2')
    page = component(page, r'(<h1>).*?(</h1>)', title)
    summary = html.escape(row['description'].split('\n')[0], quote=True)
    page = component(page, r'(<meta name="description" content=").*?(">)', summary)
    data = json.loads(STRUCTURED.search(page)[2])
    data['name'] = row['title'] + ' — ' + sku
    page = STRUCTURED.sub(lambda m: m[1] + json.dumps(data, ensure_ascii=False) + m[3], page, count=1)
    page = update_page(page, row).replace(CAPTION, '')
    fields = [(label, row.get(key)) for label, key in (
        ('Рабочее поле', 'size_cm'), ('Привод', 'drive'), ('Рабочие позиции', 'stations'))]
    if sku.startswith('JC-56D'):
        fields = [('Ширина плёнки', '60 см'), ('Назначение', 'Нанесение порошка и сушка')]
    specs = ''.join(f'<dt>{label}</dt><dd>{html.escape(str(value))}</dd>'
                    for label, value in fields if value)
    page = component(page, r'(<h2>Характеристики</h2><dl>).*?(</dl>)', specs)
    return page


def main():
    paths = {part: f'data/part{part}.json' for part in sorted(set(TARGETS.values()))}
    updates = {row['sku']: row for part, path in paths.items()
               for row in json.loads(Path(path).read_text()) if TARGETS.get(row['sku']) == part}
    assert updates.keys() == TARGETS.keys()
    files = sorted({urlsplit(u).path.removeprefix('/catalog/') for row in updates.values()
                    for u in row['images'] if '/'+MEDIA+'/' in u})
    with ftplib.FTP_TLS('p1057897.ftp.ihc.ru', timeout=70) as ftp:
        ftp.login('p1057897_chatgpt', os.environ['FTP_PASSWORD'])
        ftp.prot_p()
        ftp.cwd('www/mne2.ru/catalog')
        index = update_catalog(read(ftp, 'index.html').decode(), updates)
        parts = {}
        for part, path in paths.items():
            records = update_records(json.loads(read(ftp, path)), updates)
            if part == TARGETS[NEW_SKU] and not any(r['sku'] == NEW_SKU for r in records):
                records.append(updates[NEW_SKU])
            parts[path] = (json.dumps(records, ensure_ascii=False, indent=2) + '\n').encode()
        mkdir(ftp, MEDIA)
        for path in files:
            publish(ftp, path, Path(path).read_bytes())
        for sku, row in updates.items():
            folder = 'product/' + sku.lower()
            path = folder + '/index.html'
            if sku == NEW_SKU:
                mkdir(ftp, folder)
                page = Path(path).read_text()
            else:
                page = render_page(read(ftp, path).decode(), row)
            publish(ftp, path, with_footer_edge(page).encode())
            print('PRODUCT_PUBLISHED', sku, flush=True)
        for path, data in parts.items():
            publish(ftp, path, data)
        publish(ftp, 'index.html', index.encode())


if __name__ == '__main__':
    main()
