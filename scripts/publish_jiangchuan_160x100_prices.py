"""Publish prices and estimated weights for the two 160 × 100 cm automatic presses."""
import ftplib
import json
import os
from pathlib import Path
import re

from publish_jiangchuan_160x110 import BOOTSTRAP, PART, publish, read

SKUS = {'JC-8B2Q-B48-06', 'JC-8B2Y-B56-06'}
WEIGHT_PENDING = 'Вес и габариты упаковки уточняются у производителя.'
WEIGHT_LINE = re.compile(r'^Вес ориентировочно \d+ кг\..*$', re.M)
OFFER = re.compile(r'<section class="offer product-panel">.*?</section>', re.S)
STRUCTURED = re.compile(r'(<script type="application/ld\+json">)(.*?)(</script>)', re.S)


def weight_text(text, source):
    line = WEIGHT_LINE.search(source['description'])[0]
    if WEIGHT_PENDING not in text and line not in text:
        raise ValueError('Unexpected weight description for ' + source['sku'])
    return text.replace(WEIGHT_PENDING, line)


def update_rows(rows, sources):
    seen = set()
    for row in rows:
        sku = row['sku']
        if sku in sources:
            source = sources[sku]
            assert sku not in seen and row.get('price_rub') in (None, source['price_rub'])
            row['price_rub'] = source['price_rub']
            row['description'] = weight_text(row['description'], source)
            seen.add(sku)
    assert seen == SKUS
    return rows


def update_product(live, local, row):
    target = json.loads(STRUCTURED.search(local)[2])
    match = STRUCTURED.search(live)
    current = json.loads(match[2])
    assert current['sku'] == target['sku'] == row['sku']
    assert current.get('offers', target['offers']) == target['offers']
    assert target['offers']['price'] == row['price_rub']
    current['offers'] = target['offers']
    current['description'] = weight_text(current['description'], row)
    live = live[:match.start(2)] + json.dumps(current, ensure_ascii=False) + live[match.end(2):]
    assert len(OFFER.findall(live)) == 1
    panel = OFFER.search(local)[0]
    assert 'Цена по запросу' in OFFER.search(live)[0] or OFFER.search(live)[0] == panel
    live = OFFER.sub(lambda _: panel, live, count=1)
    return weight_text(live, row)


def main():
    sources = {r['sku']: r for r in json.loads(Path(PART).read_text()) if r['sku'] in SKUS}
    assert sources.keys() == SKUS
    with ftplib.FTP_TLS('p1057897.ftp.ihc.ru', timeout=70) as ftp:
        ftp.login('p1057897_chatgpt', os.environ['FTP_PASSWORD'])
        ftp.prot_p()
        ftp.cwd('www/mne2.ru/catalog')
        part = update_rows(json.loads(read(ftp, PART)), sources)
        page = read(ftp, 'index.html').decode()
        match = BOOTSTRAP.search(page)
        snapshot = update_rows(json.loads(match[2]), sources)
        data = json.dumps(snapshot, ensure_ascii=False, separators=(',', ':')).replace('<', r'\u003c')
        payloads = {}
        for sku, row in sources.items():
            path = 'product/' + sku.lower() + '/index.html'
            payloads[path] = update_product(read(ftp, path).decode(), Path(path).read_text(), row)
        payloads[PART] = json.dumps(part, ensure_ascii=False, indent=2) + '\n'
        payloads['index.html'] = page[:match.start(2)] + data + page[match.end(2):]
        for path, body in payloads.items():
            publish(ftp, path, body.encode())
            print('Published', path, flush=True)


if __name__ == '__main__':
    main()
