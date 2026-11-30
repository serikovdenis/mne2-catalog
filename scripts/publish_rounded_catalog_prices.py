"""Synchronize reviewed base prices, payment schedules and structured offers."""
import ftplib
import json
import os
from pathlib import Path
import re

from publish_jiangchuan_160x110 import BOOTSTRAP, publish, read

SKUS = {
    'JC-16G-B39-01', 'JC-1AD-B58-01', 'JC-1AD-B58-02', 'JC-56D-B71-01',
    'JC-8A2Q-B47-04', 'JC-8A2Q-B47-05', 'JC-8A2Q-B47-06',
    'JC-8A2Y-B55-04', 'JC-8A2Y-B55-05', 'JC-8A2Y-B55-06',
    'JC-8B2Q-B48-04', 'JC-8B2Q-B48-06', 'JC-8B2Y-B56-04', 'JC-8B2Y-B56-06',
    'JC-6-01', 'JC-6-02', 'JC-6-03', 'JC-6-04', 'JC-22A-500',
}
PRODUCT = re.compile(r'(<script type="application/ld\+json">)(.*?)(</script>)', re.S)
PANEL = re.compile(r'<section class="offer product-panel">.*?</section>', re.S)
RUB = re.compile(r'[0-9]+(?:[ \u202f\xa0][0-9]{3})* ₽')


def rounded(price):
    return 45 + 50 * ((price - 20) // 50)


def payment_amounts(price):
    def percent(x, p):
        return (x * p + 50) // 100
    first = percent(price, 25)
    middle = percent(price, 97)
    half = percent(middle, 50)
    full = percent(price, 94)
    return [price, first, price-first, middle, half, middle-half, full, full]


def product(page, sku, price):
    match = PRODUCT.search(page)
    data = json.loads(match[2])
    previous = data['offers']['price']
    assert data['sku'] == sku and rounded(previous) == price
    box = PANEL.search(page)
    old = [int(''.join(x[:-2].split())) for x in RUB.findall(box[0])]
    assert len(old) == 8 and old[0] == previous and old[1]+old[2] == old[0] and old[4]+old[5] == old[3], sku
    assert all(abs(a-b) <= 1 for a,b in zip(old, payment_amounts(previous))), sku
    if previous == price:
        return page
    values = iter(payment_amounts(price))
    changed = RUB.sub(lambda _: f'{next(values):,} ₽'.replace(',', '\u202f'), box[0])
    page = page[:box.start()] + changed + page[box.end():]
    data['offers']['price'] = price
    return PRODUCT.sub(lambda m: m[1]+json.dumps(data, ensure_ascii=False)+m[3], page, count=1)


def rows(items, prices):
    for row in items:
        sku = row['sku']
        if sku in prices:
            assert not row.get('price_unit') and rounded(row['price_rub']) == prices[sku]
            row['price_rub'] = prices[sku]
    return items


def snapshot(page, prices):
    match = BOOTSTRAP.search(page)
    items = rows(json.loads(match[2]), prices)
    assert prices.keys() <= {r['sku'] for r in items}
    text = json.dumps(items, ensure_ascii=False, separators=(',', ':')).replace('<', r'\u003c')
    return page[:match.start(2)] + text + page[match.end(2):]


def main():
    parts = [f'data/part{i}.json' for i in range(1, 5)]
    prices = {r['sku']: r['price_rub'] for path in parts for r in json.loads(Path(path).read_text()) if r['sku'] in SKUS}
    assert prices.keys() == SKUS and all(rounded(p) == p for p in prices.values())
    with ftplib.FTP_TLS('p1057897.ftp.ihc.ru', timeout=70) as ftp:
        ftp.login('p1057897_chatgpt', os.environ['FTP_PASSWORD'])
        ftp.prot_p()
        ftp.cwd('www/mne2.ru/catalog')
        changes = {}
        for sku, price in prices.items():
            path = 'product/' + sku.lower() + '/index.html'
            original = read(ftp, path).decode()
            changes[path] = (original, product(original, sku, price))
        for path in parts:
            original = read(ftp, path).decode()
            items = json.loads(original)
            if any(r['sku'] in prices and r['price_rub'] != prices[r['sku']] for r in items):
                changes[path] = (original, json.dumps(rows(items, prices), ensure_ascii=False, indent=2)+'\n')
        original = read(ftp, 'index.html').decode()
        changes['index.html'] = (original, snapshot(original, prices))
        for path, (old, new) in changes.items():
            if new != old:
                assert read(ftp, path).decode() == old, 'Concurrent update: ' + path
                publish(ftp, path, new.encode())
                print('Published', path, flush=True)


if __name__ == '__main__':
    main()
