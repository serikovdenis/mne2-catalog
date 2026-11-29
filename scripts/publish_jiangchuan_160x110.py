"""Publish selected JiangChuan variants using the current production catalog."""
import argparse
import ftplib
import html
import io
import json
import os
from pathlib import Path
import re
from urllib.request import urlopen

SUFFIXES = ('jc-8a2q-b47-04', 'jc-8a2y-b55-04',
            'jc-8b2q-b48-04', 'jc-8b2y-b56-04')
ADDITIONAL_SUFFIXES = (
    'jc-8a2q-b47-05', 'jc-8a2q-b47-06',
    'jc-8a2y-b55-05', 'jc-8a2y-b55-06',
    'jc-8b2q-b48-05', 'jc-8b2q-b48-06', 'jc-8b2q-b48-07',
    'jc-8b2y-b56-05', 'jc-8b2y-b56-06',
)
BOOTSTRAP = re.compile(r'(<script id="catalogBootstrap" type="application/json">)(.*?)(</script>)', re.S)
PART = 'data/part4.json'
BASE = 'https://mne2.ru/catalog/'


def merge(current, additions):
    for row in additions:
        matches = [item for item in current if item['sku'] == row['sku']]
        if matches:
            if matches != [row]:
                raise ValueError(f"Conflicting existing SKU {row['sku']}")
        else:
            if any(item.get('brand') == row['brand']
                   and item.get('size_cm') == row['size_cm']
                   and row['model'].casefold() in str(item.get('sku', '')).casefold()
                   for item in current):
                raise ValueError(f"Existing variant of {row['model']}")
            current.append(row)
    return current


def read(ftp, path):
    result = io.BytesIO()
    ftp.retrbinary('RETR ' + path, result.write)
    return result.getvalue()


def publish(ftp, path, payload):
    try:
        if read(ftp, path) == payload:
            return
    except ftplib.error_perm as error:
        if not str(error).startswith('550'):
            raise
    temp = path + '.upload-' + os.environ['GITHUB_RUN_ID']
    ftp.storbinary('STOR ' + temp, io.BytesIO(payload))
    assert read(ftp, temp) == payload, path
    ftp.rename(temp, path)
    assert read(ftp, path) == payload, path


def mkdir(ftp, path):
    try:
        ftp.mkd(path)
    except ftplib.error_perm as error:
        if not str(error).startswith('550'):
            raise


def update_index(page, rows):
    match = BOOTSTRAP.search(page)
    catalog = merge(json.loads(match[2]), rows)
    data = json.dumps(catalog, ensure_ascii=False, separators=(',', ':')).replace('<', r'\u003c')
    page = page[:match.start(2)] + data + page[match.end(2):]
    anchor = '</ul></details><!-- /product'
    if anchor not in page:
        return page
    assert page.count(anchor) == 1
    links = []
    for row in rows:
        path = '/catalog/product/' + row['sku'].lower() + '/'
        if f'href="{path}"' not in page:
            label = html.escape(row['title'] + ' · ' + row['sku'])
            links.append(f'<li><a href="{path}">{label}</a></li>')
    return page.replace(anchor, '\n'.join(links) + anchor, 1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--additional-sizes', action='store_true')
    parser.add_argument('--footer-only', action='store_true')
    args = parser.parse_args()
    suffixes = ADDITIONAL_SUFFIXES if args.additional_sizes else SUFFIXES
    if args.footer_only:
        suffixes = SUFFIXES + ADDITIONAL_SUFFIXES
    rows = [r for r in json.loads(Path(PART).read_text()) if r['sku'].lower() in suffixes]
    assert len(rows) == len(suffixes)
    with ftplib.FTP_TLS('p1057897.ftp.ihc.ru', timeout=70) as ftp:
        ftp.login('p1057897_chatgpt', os.environ['FTP_PASSWORD'])
        ftp.prot_p()
        ftp.cwd('www/mne2.ru/catalog')
        if args.footer_only:
            for slug in suffixes:
                page = f'product/{slug}/index.html'
                live_page = read(ftp, page).decode()
                guard = re.search(r'<script id="product-footer-scroll-limit">.*?</script>\n', Path(page).read_text(), re.S)[0]
                if guard not in live_page:
                    assert 'product-footer-scroll-limit' not in live_page and live_page.count('</body>') == 1
                    live_page = live_page.replace('</body>', guard + '</body>')
                    publish(ftp, page, live_page.encode())
            return
        other_parts = sum((json.loads(read(ftp, f'data/part{i}.json')) for i in range(1, 4)), [])
        live_part = json.loads(read(ftp, PART))
        combined = merge(other_parts + live_part, rows)
        part = (json.dumps(combined[len(other_parts):], ensure_ascii=False, indent=2) + '\n').encode()
        index = update_index(read(ftp, 'index.html').decode(), rows).encode()
        mkdir(ftp, 'images/jiangchuan-160x110')
        for photo in sorted({row['image'].removeprefix(BASE) for row in rows}):
            publish(ftp, photo, Path(photo).read_bytes())
        for row in rows:
            folder = 'product/' + row['sku'].lower()
            page = folder + '/index.html'
            mkdir(ftp, folder)
            publish(ftp, page, Path(page).read_bytes())
        publish(ftp, PART, part)
        publish(ftp, 'index.html', index)
    with urlopen(BASE + '?verify=' + os.environ['GITHUB_RUN_ID'], timeout=30) as response:
        published = json.loads(BOOTSTRAP.search(response.read().decode())[2])
    for row in rows:
        assert row in published
        with urlopen(BASE + 'product/' + row['sku'].lower() + '/', timeout=30) as response:
            assert row['size_cm'] + ' см' in response.read().decode()
        with urlopen(row['image'], timeout=30) as response:
            assert response.headers.get_content_type() == 'image/jpeg'
        print('LIVE_OK', row['sku'])


if __name__ == '__main__':
    main()
