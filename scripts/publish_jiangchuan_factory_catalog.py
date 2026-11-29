"""Publish verified additions from the JiangChuan factory price list."""
import argparse
import ftplib
import json
import os
from pathlib import Path

from publish_jiangchuan_160x110 import BASE, BOOTSTRAP, mkdir, publish, read, update_index

TARGETS = {
    'JC-6-01': 4, 'JC-6-02': 4, 'JC-6-03': 4, 'JC-6-04': 4,
    'JC-1AD-B58-01': 3, 'JC-1AD-B58-02': 3, 'JC-16G-B39-01': 2, 'JC-56D-B71-01': 4,
}
PHOTO_FOLDER = 'images/jiangchuan-factory-catalog'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--jc22a', action='store_true')
    targets = {'JC-22A-500': 4} if parser.parse_args().jc22a else TARGETS
    files = {part: f'data/part{part}.json' for part in set(targets.values())}
    rows = {r['sku']: r for part, path in files.items()
            for r in json.loads(Path(path).read_text()) if targets.get(r['sku']) == part}
    assert rows.keys() == targets.keys()
    photos = {url.removeprefix(BASE) for r in rows.values() for url in r['images']}
    assert all(p.startswith(PHOTO_FOLDER + '/') and Path(p).is_file() for p in photos)
    with ftplib.FTP_TLS('p1057897.ftp.ihc.ru', timeout=70) as ftp:
        ftp.login('p1057897_chatgpt', os.environ['FTP_PASSWORD'])
        ftp.prot_p()
        ftp.cwd('www/mne2.ru/catalog')
        catalog = read(ftp, 'index.html').decode()
        live = {r['sku']: r for r in json.loads(BOOTSTRAP.search(catalog)[2])}
        for sku, row in rows.items():
            assert sku not in live or row == live[sku], f'Conflicting live product {sku}'
        catalog = update_index(catalog, rows.values())
        parts = {}
        for part, path in files.items():
            items = json.loads(read(ftp, path))
            current = {r['sku'] for r in items}
            revised = [rows.get(r['sku'], r) for r in items]
            revised.extend(r for sku, r in rows.items() if targets[sku] == part and sku not in current)
            parts[path] = (json.dumps(revised, ensure_ascii=False, indent=2) + '\n').encode()

        mkdir(ftp, PHOTO_FOLDER)
        for path in sorted(photos):
            publish(ftp, path, Path(path).read_bytes())
        for sku in rows:
            folder = 'product/' + sku.lower()
            path = folder + '/index.html'
            mkdir(ftp, folder)
            publish(ftp, path, Path(path).read_bytes())
            print('PRODUCT_PUBLISHED', sku, flush=True)
        for path, data in parts.items():
            publish(ftp, path, data)
        publish(ftp, 'index.html', catalog.encode())


if __name__ == '__main__':
    main()
