"""Publish the printhead count below titles without changing product data."""
import argparse
import ftplib
from html import escape, unescape
import io
import json
import os
from pathlib import Path
import re

# Counts are for the specific on-site SKU and priced configuration, not the
# full range of configurations the manufacturer may offer for a model.
COUNTS = {
    'OT-AIODTF40LB': 2, 'OT-AIODTF60LB': 2, 'OT-AIODTF60PROLB': 2,
    'OTTER-DTFPRT40LB': 2, 'MODELM30LB': 1,
    'HJD-DP03': 4, 'HJD-DP05': 6, 'HJD-DTG-4ST-2C': 6,
    'HJD-DTF-12': 12, 'HJD-DP11': 4, 'HJD-DP11-8H': 8,
    'HJD-S01': 2, 'HJD-S01-4H': 4, 'HJD-S01-5H': 5,
    'HJD-S01-6H': 6, 'HJD-S01-8H': 8,
    'HJD-S03': 3, 'HJD-S03-4H': 4, 'HJD-S03-6H': 6,
    'HJD-S05-6090': 3, 'HJD-9060': 3, 'HJD-S06': 1,
}
STYLE = ('<style id="mne2-print-heads-style">'
         '.mne2PrintHeads{display:block;color:#26435e;font-size:14px;'
         'font-weight:650;line-height:1.35;margin:5px 0 7px;overflow-wrap:anywhere}'
         'main h1+.mne2PrintHeads{margin:0 0 18px;font-size:16px}</style>')
PREFIX = 'Печатающие головки: '

def replace(text, old, new, count=1):
    if text.count(old) != count:
        raise ValueError(f'Unexpected template marker: {old[:120]} ({text.count(old)})')
    return text.replace(old, new)

def strip_style(text):
    return re.sub(r'<style id="mne2-print-heads-style">.*?</style>', '', text)

def product_page(text, sku, title):
    text = strip_style(text)
    text = re.sub(r'<p class="mne2PrintHeads">[^<]*</p>', '', text)
    match = re.search(r'<h1(?:\s[^>]*)?>(.*?)</h1>', text, re.S)
    if not match or not unescape(match[1]).strip().startswith(title):
        raise ValueError(f'Product title no longer matches {sku}')
    value = COUNTS[sku]
    label = PREFIX + (str(value) if value is not None else 'количество уточняется')
    line = '<p class="mne2PrintHeads">' + escape(label) + '</p>'
    text = text[:match.end()] + line + text[match.end():]
    return replace(text, '</head>', STYLE + '</head>')

def catalog_page(text):
    text = strip_style(text)
    text = re.sub(r'/\* print-heads:start \*/.*?/\* print-heads:end \*/\n', '', text, flags=re.S)
    text = text.replace("+'</h2>'+printHeadsLabel(p)+'<p>Артикул: '", "+'</h2><p>Артикул: '")
    text = text.replace('+printHeadsLabel(p)+', '+')
    helper = ("/* print-heads:start */\n"
              "const printHeadCounts=" + json.dumps(COUNTS, separators=(',', ':')) + ";\n"
              "function printHeadsLabel(p){"
              "const defined=Number.isInteger(p.print_heads)&&p.print_heads>0;"
              "if(!defined&&!Object.hasOwn(printHeadCounts,p.sku))return '';"
              "const n=defined?p.print_heads:printHeadCounts[p.sku];"
              "return '<p class=\"mne2PrintHeads\">Печатающие головки: '+"
              "(n===null?'количество уточняется':n)+'</p>'}\n"
              "/* print-heads:end */\n")
    text = replace(text, 'function modelLabel(', helper + 'function modelLabel(')
    text = replace(text, "+'</a></h3>'+modelLabel(p)", "+'</a></h3>'+printHeadsLabel(p)+modelLabel(p)", 2)
    text = replace(text, "+'</h2><p>Артикул: '", "+'</h2>'+printHeadsLabel(p)+'<p>Артикул: '")
    return replace(text, '</head>', STYLE + '</head>')

def plan(read):
    idx = read('index.html').decode()
    match = re.search(r'<script id="catalogBootstrap" type="application/json">(.*?)</script>', idx, re.S)
    if not match:
        raise ValueError('Catalog snapshot not found')
    rows = json.loads(match[1])
    targets = {r['sku']: r for r in rows if 'принтер' in r['title'].casefold()
               or (r['category'] == 'dtf' and 'dtf-система' in r['title'].casefold())}
    if set(targets) != set(COUNTS):
        raise ValueError(f'Catalog printers need review: {set(targets)^set(COUNTS)}')
    changes = {}
    for sku, record in targets.items():
        current = record.get('print_heads')
        if current is not None and current != COUNTS[sku]:
            raise ValueError(f'Printhead count changed for {sku}')
        path = f'product/{sku.lower()}/index.html'
        before = read(path)
        changes[path] = (before, product_page(before.decode(), sku, record['title']).encode())
    changes['index.html'] = (idx.encode(), catalog_page(idx).encode())
    return {path: pair for path, pair in changes.items() if pair[0] != pair[1]}

def apply(changes, read, write):
    for path, (before, _) in changes.items():
        if read(path) != before:
            raise RuntimeError(f'Concurrent site update: {path}')
    done = []
    try:
        for path, (before, after) in changes.items():
            if read(path) != before:
                raise RuntimeError(f'Concurrent site update before upload: {path}')
            write(path, after)
            done.append((path, before, after))
            if read(path) != after:
                raise RuntimeError(f'Could not verify {path}')
    except Exception:
        for path, before, after in reversed(done):
            try:
                if read(path) == after:
                    write(path, before)
            except Exception as error:
                print(f'Rollback failed for {path}: {error}', flush=True)
        raise
    print(f'Updated and verified {len(done)} HTML files.', flush=True)

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--local', type=Path)
    args = parser.parse_args()
    if args.local:
        read = lambda k: (args.local / k).read_bytes()
        apply(plan(read), read, lambda k, v: (args.local / k).write_bytes(v))
    else:
        with ftplib.FTP_TLS('p1057897.ftp.ihc.ru', timeout=60) as ftp:
            ftp.login('p1057897_chatgpt', os.environ['FTP_PASSWORD'])
            ftp.prot_p()
            ftp.cwd('www/mne2.ru/catalog')

            def read(k):
                body = io.BytesIO()
                ftp.retrbinary('RETR ' + k, body.write)
                return body.getvalue()

            def write(k, v):
                tmp = k + '.print-heads-next'
                ftp.storbinary('STOR ' + tmp, io.BytesIO(v))
                if read(tmp) != v:
                    raise RuntimeError(f'Upload verification failed: {k}')
                ftp.rename(tmp, k)

            apply(plan(read), read, write)
