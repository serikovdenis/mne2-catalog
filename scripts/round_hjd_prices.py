"""Round retail prices of HJD products below 2,000 RUB on the live catalogue."""
import ftplib, io, json, os, re
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
MONEY=re.compile(r'(?<![\d.,])\d+(?:[ \xa0\u202f]\d{3})*(?:[.,]\d+)?(?=\s*₽)')
BOOT=re.compile(r'(<script id="catalogBootstrap" type="application/json">)(.*?)(</script>)',re.S)
def rub(m):
    n=Decimal(re.sub(r'\s','',m[0]).replace(',','.'))
    return str(int((n/5).quantize(Decimal(1),rounding=ROUND_HALF_UP))*5) if 0<n<2000 else m[0]
def modify(rows):
    changed={}
    for r in rows:
        price=r.get('price_rub')
        if not (r.get('brand')=='HJD' and price and 0<price<2000):continue
        r['price_rub']=int((Decimal(str(price))/5).quantize(Decimal(1),rounding=ROUND_HALF_UP))*5
        r['description']=MONEY.sub(rub,r['description'])
        changed[r['sku']]=r
    return changed
def page(data,r):
    s=MONEY.sub(rub,data.decode())
    def schema(m):
        v=json.loads(m[2]);assert v['sku']==r['sku']
        v['offers']['price']=r['price_rub'];v['description']=r['description']
        return m[1]+json.dumps(v,ensure_ascii=False).replace('<','\\u003c')+m[3]
    s,n=re.subn(r'(<script type="application/ld\+json">)(.*?)(</script>)',schema,s,flags=re.S);assert n==1
    assert re.search(fr'<h2>{r["price_rub"]} ₽</h2>',s)
    return s.encode()
def run(read,write):
    idx=read('index.html');s=idx.decode();m=BOOT.search(s);assert m
    records=json.loads(m[2]);expected=modify(records);assert len(expected)==35,len(expected)
    staged={};seen=set()
    for i in range(1,5):
        path=f'data/part{i}.json';before=read(path);rows=json.loads(before);changed=modify(rows)
        if changed:
            assert all(expected[k]==r for k,r in changed.items())
            staged[path]=(before,(json.dumps(rows,ensure_ascii=False,indent=2)+'\n').encode());seen.update(changed)
    assert seen==set(expected)
    for k,r in expected.items():
        path='product/'+k.lower()+'/index.html';old=read(path);new=page(old,r)
        if new!=old:write(path,old,new)
    for path,(old,new) in staged.items():write(path,old,new)
    payload=json.dumps(records,ensure_ascii=False,separators=(',',':')).replace('<','\\u003c')
    write('index.html',idx,(s[:m.start(2)]+payload+s[m.end(2):]).encode())
    print('Verified',len(seen),'product prices',flush=True)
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
