"""Apply the individually verified drum dimensions to the existing catalog records."""
import argparse
import ftplib
import json
import os
from html import escape, unescape
from pathlib import Path
import re

from publish_jiangchuan_160x110 import BOOTSTRAP, publish, read

HERE = Path(__file__).resolve().parent
WIDTH = 'Ширина нагревательного вала'
DIAMETER = 'Диаметр нагревательного вала'
TRANSFER = 'Рабочая ширина переноса'
FORMAT = 'Номинальная ширина модели'
DIMENSION_LABELS = {WIDTH, DIAMETER, TRANSFER, FORMAT, 'Диаметр барабана', 'Ширина барабана',
                    'Полезная ширина переноса', 'Рабочая ширина'}
OLD_LINE = re.compile(r'^\s*[•·]?\s*(?:' + '|'.join(map(re.escape, DIMENSION_LABELS)) + r')\s*:', re.I)
PRODUCT_JSON = re.compile(r'(<script type="application/ld\+json">)(.*?)(</script>)', re.S)
DESCRIPTION = re.compile(r'(<div class="description">)(.*?)(</div>)', re.S)
SPEC_START = '<section class="product-panel"><h2>Характеристики</h2><dl>'
DESC_START = '<section class="product-panel"><h2>Описание</h2>'
GALLERY = re.compile(r'(<div class="gallery product-panel">)(.*?)(</div>)', re.S)
# These two legacy cards used each other's diameter-specific factory galleries.
GALLERY_FIX = {'JC-26D-B17-02': (600, 420, 2), 'JC-26D-B17-03': (420, 600, 5)}


def dumps(obj):
    return json.dumps(obj, ensure_ascii=False, indent=2) + '\n'


def embedded(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(',', ':')).replace('<', r'\u003c')


def dimensions(spec):
    result = {WIDTH: f"{spec['drum_width_mm']} мм" if spec['drum_width_mm'] else 'Уточняется',
              DIAMETER: f"{spec['diameter_mm']} мм"}
    if spec.get('transfer_mm'):
        result[TRANSFER] = f"{spec['transfer_mm']} мм"
    if spec.get('nominal_mm'):
        result[FORMAT] = f"{spec['nominal_mm']} мм"
    return result


def body_without_dimensions(description, sku, spec):
    body = []
    for line in (description or '').splitlines():
        if OLD_LINE.match(line) or re.fullmatch(r'\s*Исполнение:\s*[\d.,]+\s*(?:mm|m|мм|м)?\s*', line):
            continue
        if sku in GALLERY_FIX and 'Скорость переноса:' in line:
            line = '• Скорость переноса: ' + ('2,5–5 м/мин' if spec['diameter_mm'] == 420 else '2,5–6,4 м/мин')
        body.append(line)
    return re.sub(r'\n{3,}', '\n\n', '\n'.join(body)).strip()


def corrected_photos(sku, urls):
    if sku not in GALLERY_FIX or not urls:
        return urls
    old, new, count = GALLERY_FIX[sku]
    base = 'https://mne2.ru/jiangchuan/JC-26D-{0}/JC-26D-{0}_web36_'
    if all(url.startswith(base.format(old)) for url in urls):
        return [base.format(new) + f'{i:02}.png' for i in range(1, count + 1)]
    return urls


def revised_row(row, spec):
    sku = row['sku']
    fields = dimensions(spec)
    known_width = spec['drum_width_mm']
    model = spec['label']
    if known_width:
        size = f"вал {known_width} мм, Ø{spec['diameter_mm']} мм"
    elif spec.get('transfer_mm'):
        size = f"перенос {spec['transfer_mm']} мм, барабан Ø{spec['diameter_mm']} мм"
    elif spec.get('nominal_mm'):
        size = f"формат {spec['nominal_mm']} мм, барабан Ø{spec['diameter_mm']} мм"
    else:
        size = f"барабан Ø{spec['diameter_mm']} мм"
    title = f"Каландр {row['brand']} {model}, {size}"
    specs = {**fields, **{k: v for k, v in (row.get('specifications') or {}).items() if k not in DIMENSION_LABELS}}
    result = dict(row, title=title, specifications=specs)
    if row.get('description') is not None:
        body = body_without_dimensions(row['description'], sku, spec)
        result['description'] = '\n'.join(f'{k}: {v}' for k,v in fields.items()) + ('\n\n' + body if body else '')
    if spec.get('transfer_mm'):
        result['width_mm'] = spec['transfer_mm']
    gallery = corrected_photos(sku, row.get('images'))
    if gallery != row.get('images'):
        result.update(images=gallery, image=gallery[0])
    return result


def substitute(pattern, page, render):
    match = pattern.search(page)
    if not match:
        raise ValueError(f'Missing expected markup {pattern.pattern[:65]}')
    return page[:match.start(2)] + render(match[2]) + page[match.end(2):]


def revise_page(page, row, spec):
    sku = row['sku']
    schema = json.loads(PRODUCT_JSON.search(page)[2])
    if schema['sku'] != sku:
        raise ValueError(f'Product page mismatch: {sku}')
    old_name = schema['name'].removesuffix(' — ' + sku)
    if old_name != row['title']:
        page = page.replace(escape(old_name), escape(row['title']))
    fields = dimensions(spec)
    if sku == 'HJD-270X1900':
        table = re.compile(r'(<table class="hjd-specs"><tbody>)(.*?)(</tbody></table>)', re.S)
        def hjd_table(current):
            rest = re.sub(r'<tr><th scope="row">([^<]+)</th><td>[^<]*</td></tr>',
                          lambda m: '' if m[1] in DIMENSION_LABELS else m[0], current)
            return ''.join(f'<tr><th scope="row">{k}</th><td>{v}</td></tr>' for k,v in fields.items()) + rest
        page = substitute(table, page, hjd_table)
    else:
        page = substitute(DESCRIPTION, page, lambda s: escape(body_without_dimensions(unescape(s), sku, spec)))
        block = ''.join(f'<dt>{k}</dt><dd>{v}</dd>' for k,v in fields.items())
        if SPEC_START in page:
            dl = re.compile('(' + re.escape(SPEC_START) + r')(.*?)(</dl>)', re.S)
            def spec_list(current):
                rest = re.sub(r'<dt>([^<]+)</dt><dd>[^<]*</dd>',
                              lambda m: '' if m[1] in DIMENSION_LABELS else m[0], current)
                return block + rest
            page = substitute(dl, page, spec_list)
        else:
            assert page.count(DESC_START) == 1, sku
            page = page.replace(DESC_START, SPEC_START + block + '</dl></section>' + DESC_START)
    if sku in GALLERY_FIX and corrected_photos(sku, schema.get('image')) != schema.get('image'):
        new_urls = corrected_photos(sku, schema['image'])
        def gallery(_):
            return ''.join(f'<a href="{u}"><img src="{u}" alt="{escape(row["title"])} — {sku} — фото {i}" '
                           f'loading="{"eager" if i == 1 else "lazy"}" width="600" height="600"></a>'
                           for i,u in enumerate(new_urls,1))
        page = substitute(GALLERY, page, gallery)
        schema['image'] = new_urls
    schema['name'] = row['title'] + (' — ' + sku if schema['name'].endswith(' — ' + sku) else '')
    if sku != 'HJD-270X1900':
        schema['description'] = row['description']
    props = [p for p in schema.get('additionalProperty', []) if p.get('name') not in DIMENSION_LABELS]
    schema['additionalProperty'] = props + [
        {'@type': 'PropertyValue', 'name': k, 'value': v} for k,v in fields.items() if v != 'Уточняется']
    return substitute(PRODUCT_JSON, page, lambda _: embedded(schema))


def prepare(load, specs, source=False):
    updates = {}
    def stage(path, original, new):
        if new != original:
            updates[path] = (original, new)
    records = {}
    for i in range(1,5):
        path = f'data/part{i}.json'
        raw = load(path)
        rows = json.loads(raw)
        for j,row in enumerate(rows):
            sku = row['sku']
            if sku not in specs:
                continue
            assert row['category'] == 'calender' and sku not in records, sku
            updated = revised_row(row, specs[sku])
            records[sku] = (row, updated)
            rows[j] = updated
        if rows != json.loads(raw):
            stage(path, raw, dumps(rows))
    assert set(records) == set(specs), set(specs) - set(records)
    index = load('index.html')
    def rewrite_bootstrap(payload):
        rows = json.loads(payload)
        assert set(specs) <= {r['sku'] for r in rows}
        return embedded([revised_row(r, specs[r['sku']]) if r['sku'] in specs else r for r in rows])
    revised = substitute(BOOTSTRAP, index, rewrite_bootstrap)
    for sku,(old,new) in records.items():
        anchor = re.compile(r'(<a href="/catalog/product/' + re.escape(sku.lower()) + r'/">)([^<]*)(</a>)')
        revised = anchor.sub(lambda m: m[1] + m[2].replace(escape(old['title']), escape(new['title'])) + m[3], revised)
        path = f'product/{sku.lower()}/index.html'
        try:
            page = load(path)
        except FileNotFoundError:
            if source:
                continue
            raise
        stage(path, page, revise_page(page,new,specs[sku]))
    stage('index.html', index, revised)
    return updates


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--local-root', type=Path)
    parser.add_argument('--source', action='store_true', help='Only update detailed pages tracked in the source checkout')
    args = parser.parse_args()
    specs = json.loads((HERE/'calender-dimensions.json').read_text())
    if args.local_root:
        root = args.local_root
        for path,(_,new) in prepare(lambda p:(root/p).read_text(), specs, args.source).items():
            (root/path).write_text(new)
        return
    with ftplib.FTP_TLS('p1057897.ftp.ihc.ru', timeout=90) as ftp:
        ftp.login('p1057897_chatgpt', os.environ['FTP_PASSWORD'])
        ftp.prot_p()
        ftp.cwd('www/mne2.ru/catalog')
        load = lambda path: read(ftp,path).decode()
        updates = prepare(load,specs)
        for path in sorted(updates, key=lambda p:(not p.startswith('product/'),p=='index.html',p)):
            old,new = updates[path]
            if load(path) != old:
                raise RuntimeError(f'Concurrent modification to {path}; rerun to merge')
            publish(ftp,path,new.encode())
            print('Updated',path,flush=True)


if __name__ == '__main__':
    main()
