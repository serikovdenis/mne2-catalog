import os,ftplib,json,re,io
from html import escape,unescape
P='product/'
def title_map():
    rows={}
    def add(sku,kind,model,n,details):
        word='головка' if n==1 else ('головки' if n<5 else 'головок')
        rows[sku]=(f'{kind} {model}, {n} {word}, {details}',n)
    for base,kind,counts,widths in [('HJD-S01','DTF-принтер',[2,4,5,6,8],[60,60,60,60,120]),('HJD-S03','UV DTF-принтер',[3,4,6],[60]*3),('HJD-DP11','Сублимационный принтер',[4,8],[190,190])]:
        for i,(n,w) in enumerate(zip(counts,widths)):
            suffix={'HJD-S01':', с шейкером-сушкой','HJD-S03':', с ламинированием','HJD-DP11':' · от 5 аппаратов' if n==8 else ''}[base]
            add(base if i==0 else f'{base}-{n}H',kind,base,n,f'{w} см'+suffix)
    for spec in [
        ('HJD-DTF-12','DTF-принтер','HJD DTF-12',12,'120 см'),
        ('HJD-DP03','DTG-принтер','HJD-DP03',4,'2 станции'),
        ('HJD-DP05','DTG-принтер','HJD-DP05',6,'4 станции, 2 каретки'),
        ('HJD-DTG-4ST-2C','DTG-принтер','HJD',6,'4 станции, 2 каретки'),
        ('HJD-S05-6090','Планшетный УФ-принтер','HJD-S05 6090',3,'поле 60 × 90 см'),
        ('HJD-9060','Планшетный УФ-принтер','HJD-S05 9060',3,'поле 90 × 60 см'),
        ('HJD-S06','Многофункциональный УФ-принтер','HJD-S06',1,'поле 30 × 40 см'),
        ('OT-AIODTF40LB','DTF-система','Otter OT-AIODTF40LB',2,'40 см'),
        ('OT-AIODTF60LB','DTF-система','OtterPro Model S 60',2,'до 62 см'),
        ('OT-AIODTF60PROLB','DTF-система','Otter Model S Pro',2,'до 60 см'),
        ('OTTER-DTFPRT40LB','DTF-принтер','Otter OTTER-DTFPRT40LB',2,'до 44,8 см'),
        ('MODELM30LB','DTF-принтер','OtterPro Model M 30',1,'до 33 см')]:add(*spec)
    return rows
T=title_map()
def update(rows):
    for r in rows:
        if r['sku'] in T:r['title'],r['print_heads']=T[r['sku']]
def run(read,write):
    idx=read('index.html');s=idx.decode();m=re.search(r'<script id="catalogBootstrap" type="application/json">(.*?)</script>',s,re.S);assert m
    allrows=json.loads(m[1]);old={r['sku']:r['title'] for r in allrows if r['sku'] in T};assert set(old)==set(T)
    update(allrows);changes={};seen=set()
    for i in range(1,5):
        path=f'data/part{i}.json';before=read(path);rows=json.loads(before);target={r['sku'] for r in rows}&T.keys()
        if target:
            update(rows);changes[path]=(before,(json.dumps(rows,ensure_ascii=False,indent=2)+'\n').encode());seen.update(target)
    assert seen==set(T)
    for sku,(title,n) in T.items():
        path=P+sku.lower()+'/index.html';b=read(path);h=b.decode();match=re.search(r'<h1[^>]*>(.*?)</h1>',h,re.S);assert match,sku
        oldh=match[1]
        assert unescape(oldh) in (old[sku],title,old[sku]+" — "+sku,old[sku]+" · "+sku),(sku,oldh)
        if unescape(oldh)!=title:h=h.replace(oldh,escape(title)).replace(escape(old[sku]),escape(title)) if not title.startswith(old[sku]) else h.replace(oldh,escape(title))
        def schema(m):
            obj=json.loads(m[2]);assert obj['sku']==sku
            obj['name']=title
            return m[1]+json.dumps(obj,ensure_ascii=False).replace('<','\\u003c')+m[3]
        h,k=re.subn(r'(<script type="application/ld\+json">)(.*?)(</script>)',schema,h,flags=re.S);assert k==1
        assert '<p class="mne2PrintHeads">Печатающие головки: '+str(n)+'</p>' in h
        write(path,b,h.encode())
    for path,(b,new) in changes.items():write(path,b,new)
    s=s[:m.start(1)]+json.dumps(allrows,ensure_ascii=False,separators=(',',':')).replace('<','\\u003c')+s[m.end(1):]
    for sku,(title,n) in T.items():
        pattern=r'(<a href="/catalog/product/'+re.escape(sku.lower())+r'/">)([^<]*)(</a>)'
        s=re.sub(pattern,lambda m:m[1]+escape(title)+m[3],s)
    write('index.html',idx,s.encode())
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
