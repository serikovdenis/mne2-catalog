"""Publish verified manufacturer details for JiangChuan cards already on MNE2."""
import argparse
import ftplib
import json
import os
from pathlib import Path
from urllib.parse import urlsplit

from publish_jiangchuan_160x110 import BOOTSTRAP, mkdir, publish, read

TARGETS = {
    **{f'JC-{model}-B{batch}-{i:02}': 3
       for model, batch in [('8A2Q', 47), ('8A2Y', 55), ('8B2Q', 48), ('8B2Y', 56)]
       for i in range(1, 4)},
    'JC-22AB-B66-02': 4,
    'JC-26D-B17-01': 4, 'JC-26D-B18-03': 4,
}
MEDIA = 'images/jiangchuan-remaining-details'
FIELDS = ('title', 'description', 'images', 'image', 'width_mm', 'category', 'equipment_type', 'size_cm')


def update(rows, records):
    revised = []
    for row in rows:
        source = records.get(row['sku'])
        revised.append(dict(row, **{key: source[key] for key in FIELDS if key in source})
                       if source else row)
    return revised


def update_index(html, records):
    match = BOOTSTRAP.search(html)
    original = json.loads(match[2])
    assert set(records) <= {row['sku'] for row in original}
    payload = json.dumps(update(original, records), ensure_ascii=False,
                         separators=(',', ':')).replace('<', r'\u003c')
    return html[:match.start(2)] + payload + html[match.end(2):]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--drum-320', action='store_true')
    parser.add_argument('--fusing-600', action='store_true')
    parser.add_argument('--fusing-and-dtf', action='store_true')
    args = parser.parse_args()
    targets = TARGETS
    if args.drum_320:
        targets = {f'JC-26B-B05-{i:02}': 1 for i in range(1, 4)}
    if args.fusing_600:
        targets = {'JC-22A-B65-02': 4, 'JC-22AB-B66-01': 4, 'JC-22B-B67-01': 1}
    if args.fusing_and_dtf:
        targets = {
            'JC-22C-B68-01': 1, 'JC-22C-B68-02': 1, 'JC-22C-B68-03': 1,
            'JC-56C-B70-01': 4, 'JC-56E-B72-01': 4, 'JC-57A-B73-01': 4,
        }
    paths = {part: f'data/part{part}.json' for part in sorted(set(targets.values()))}
    records = {row['sku']: row for part, path in paths.items()
               for row in json.loads(Path(path).read_text()) if targets.get(row['sku']) == part}
    assert records.keys() == targets.keys()
    photos = sorted({urlsplit(url).path.removeprefix('/catalog/')
                     for row in records.values() for url in row['images']
                     if '/' + MEDIA + '/' in url})
    with ftplib.FTP_TLS('p1057897.ftp.ihc.ru', timeout=70) as ftp:
        ftp.login('p1057897_chatgpt', os.environ['FTP_PASSWORD'])
        ftp.prot_p()
        ftp.cwd('www/mne2.ru/catalog')
        index = update_index(read(ftp, 'index.html').decode(), records)
        parts = {path: (json.dumps(update(json.loads(read(ftp, path)), records),
                                  ensure_ascii=False, indent=2) + '\n').encode()
                 for path in paths.values()}
        mkdir(ftp, MEDIA)
        for path in photos:
            publish(ftp, path, Path(path).read_bytes())
        for sku in records:
            path = 'product/' + sku.lower() + '/index.html'
            publish(ftp, path, Path(path).read_bytes())
            print('UPDATED', sku, flush=True)
        for path, data in parts.items():
            publish(ftp, path, data)
        publish(ftp, 'index.html', index.encode())


if __name__ == '__main__':
    main()
