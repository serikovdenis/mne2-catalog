"""Publish the equipment categories using the current catalog data."""
import json
from pathlib import Path
import re
import ssl
import ftplib
import os
from publish_jiangchuan_160x110 import BOOTSTRAP, publish, read

CATEGORIES = json.loads('''[{"id":"roll-slitters","name":"Станки для резки рулонов","symbol":"◉","desc":"Разделение рулона на рулоны меньшей ширины"},{"id":"rhinestone-machines","name":"Станки для выкладки страз","symbol":"◇","desc":"Выкладка страз по шаблону"}]''')
ICONS = '''<symbol id="cat-roll-slitters" viewBox="0 0 64 64"><path fill="#e3edf6" d="M15 26 41 18c13-4 22 21 9 26l-25 9z"/><ellipse cx="20" cy="39" rx="11" ry="15" transform="rotate(-23 20 39)" fill="#fff"/><ellipse cx="20" cy="39" rx="3" ry="5" fill="#ffdfbb"/><circle cx="41" cy="19" r="12" fill="#ffdfbb"/><circle cx="41" cy="19" r="3" fill="#fff"/><path d="m42 16 8-9h8" fill="none"/></symbol>
<symbol id="cat-rhinestone-machines" viewBox="0 0 64 64"><path fill="#e3edf6" d="M7 38h50l-6 17H10zM12 38V13h37v7H19v18z"/><path fill="#ffdfbb" d="M32 20h10v9l-5 5-5-5z"/><path fill="#ffdfbb" d="m18 44 4-3 4 3-4 5zm13 0 4-3 4 3-4 5zm13 0 4-3 4 3-4 5z"/></symbol>'''
def assign(rows):
    for row in rows:
        sku = row.get('sku', '')
        if sku in ('ERS-1800R', 'ERS-3200R', 'ERS-3300R'):
            row['category'] = 'roll-slitters'
        elif row.get('size_group') == 'JC-57A-B73-02':
            row['category'] = 'rhinestone-machines'
    return rows

def grid(page):
    m = BOOTSTRAP.search(page)
    rows = assign(json.loads(m[2]))
    for cat in CATEGORIES:
        assert sum(r['category']==cat['id'] for r in rows)==3
    page = page[:m.start(2)] + json.dumps(rows, ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c') + page[m.end(2):]
    m = re.search(r'const categories=(\[.*?\]);',page,re.S)
    categories = [c for c in json.loads(m[1]) if c['id'] not in {x['id'] for x in CATEGORIES}]
    pos = next(i for i,c in enumerate(categories) if c['id']=='special')
    categories[pos:pos] = CATEGORIES
    page = page[:m.start(1)] + json.dumps(categories,ensure_ascii=False,separators=(',',':')) + page[m.end(1):]
    if '<symbol id="cat-roll-slitters"' not in page:
        page = page.replace('<symbol id="cat-special"', ICONS+'\n<symbol id="cat-special"',1)
    assert all(page.count('id="cat-'+c['id']+'"')==1 for c in CATEGORIES)
    return page

if __name__=='__main__':
    with ftplib.FTP_TLS('p1057897.ftp.ihc.ru',timeout=60,context=ssl.create_default_context()) as ftp:
        ftp.login('p1057897_chatgpt',os.environ['FTP_PASSWORD'])
        ftp.prot_p()
        ftp.cwd('www/mne2.ru/catalog')
        for path in ('data/part4.json','index.html'):
            before = read(ftp,path)
            if path.endswith('.json'):
                result = json.dumps(assign(json.loads(before)),ensure_ascii=False,indent=2)+'\n'
            else:
                result = grid(before.decode())
            assert read(ftp,path)==before
            publish(ftp,path,result.encode())
