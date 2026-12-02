"""Publish five-ruble-ending retail prices on the 45/95 grid."""
import re
import json
import io
import os
import ftplib
from decimal import Decimal
from round_hjd_prices import BOOT

MONEY = re.compile(r'(?<![\d.,])\d+(?:[ \u202f\xa0]\d{3})*(?:[.,]\d+)?(?:e[+-]?\d+)?(?=\s*₽)', re.I)
def rounded(n):
    n=Decimal(str(n))
    low=int((n-45)//50)*50+45
    return low if n-low<=25 else low+50

def money(text,base):
    def replace(m):
        raw=re.sub(r'\s','',m[0]).replace(',','.')
        n=Decimal(raw)
        if 'e' in raw.lower() and abs(n-Decimal(str(base)))<10:n=Decimal(str(base))
        return format(rounded(n),',').replace(',',' ') if n>2000 else m[0]
    return MONEY.sub(replace,text)

def update(rows):
    changed={}
    for row in rows:
        base=row.get('price_rub')
        if not base or base<=2000 or rounded(base)==base:continue
        row['price_rub']=rounded(base)
        row['description']=money(row['description'],base)
        changed[row['sku']]=(base,row)
    return changed

def page(old,base,row):
    s=money(old.decode(),base)
    def schema(m):
        data=json.loads(m[2]);assert data['sku']==row['sku'] and data['offers']['price'] in (base,row['price_rub'])
        data['offers']['price']=row['price_rub'];data['description']=row['description']
        return m[1]+json.dumps(data,ensure_ascii=False).replace('<','\\u003c')+m[3]
    s,n=re.subn(r'(<script type="application/ld\+json">)(.*?)(</script>)',schema,s,flags=re.S)
    assert n==1 and ('<h2>'+format(row['price_rub'],',').replace(',',' ')+' ₽</h2>') in s
    return s.encode()

def run(read,write):
    idx=read('index.html');s=idx.decode();m=BOOT.search(s);records=json.loads(m[2]);changed=update(records)
    parts={};seen=set()
    for i in range(1,5):
        path=f'data/part{i}.json';old=read(path);rows=json.loads(old)
        for row in rows:
            k=row['sku']
            if k in changed:
                base,new=changed[k];assert row['price_rub'] in (base,new['price_rub']);row.update(price_rub=new['price_rub'],description=new['description']);seen.add(k)
        if any(row['sku'] in changed for row in rows):parts[path]=(old,(json.dumps(rows,ensure_ascii=False,indent=2)+'\n').encode())
    assert seen==set(changed)
    for k,(base,r) in changed.items():
        path='product/'+k.lower()+'/index.html';old=read(path);write(path,old,page(old,base,r))
    for path,(old,new) in parts.items():write(path,old,new)
    body=json.dumps(records,ensure_ascii=False,separators=(',',':')).replace('<','\\u003c')
    write('index.html',idx,(s[:m.start(2)]+body+s[m.end(2):]).encode());print('Rounded products:',len(changed))
if __name__=='__main__':
    with ftplib.FTP_TLS('p1057897.ftp.ihc.ru',timeout=90) as ftp:
        ftp.login('p1057897_chatgpt',os.environ['FTP_PASSWORD']);ftp.prot_p();ftp.cwd('www/mne2.ru/catalog')
        def read(p):
            b=io.BytesIO();ftp.retrbinary('RETR '+p,b.write);return b.getvalue()
        def write(p,old,new):
            if new==old:return
            tmp=p+'.hjd-price-next';ftp.storbinary('STOR '+tmp,io.BytesIO(new));assert read(tmp)==new
            assert read(p)==old;ftp.rename(tmp,p);assert read(p)==new
        run(read,write)
