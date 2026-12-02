"""Clarify factory editions and display a catalog SKU only once per result set."""
import ftplib
import io
import json
import os
import re
import ssl
from html import escape

BOOT = re.compile(r'(<script id="catalogBootstrap" type="application/json">)(.*?)(</script>)', re.S)
SCHEMA = re.compile(r'(<script type="application/ld\+json">)(.*?)(</script>)', re.S)
# HJD's UV model sheets; DTG brochure lists the standard platen under each price.
HJD = {
    'HJD-S05-6090': (
        'Планшетный УФ-принтер HJD-S05 6090, 3 головки, поле 60 × 90 см', 'HJD-S05',
        'HJD-S05 6090 печатает на акриле, стекле и пластике в поле 60 × 90 см. Установлены три головки Epson i3200-U1. С дополнительной поворотной оснасткой можно печатать на цилиндрах диаметром 30–120 мм.'),
    'HJD-9060': (
        'Планшетный УФ-принтер HJD-S05-1 9060, 3 головки, поле 90 × 60 см', 'HJD-S05-1',
        'HJD-S05-1 9060 оснащён вакуумным столом 90 × 60 см и тремя головками Epson i3200-U1. Толщина плоского изделия — до 10 см. Для цилиндров диаметром 30–100 мм предусмотрена дополнительная поворотная оснастка.'),
    'HJD-DTG-4ST-2C': (
        'DTG-принтер HJD, 6 головок, 4 станции, стол 40 × 50 см', '',
        'Четырёхстанционный DTG-принтер с двумя каретками и стандартным столом 40 × 50 см. В комплектации две головки Epson i1600-A1 и четыре i3200-A1. Скорость по брошюре HJD — 90 отпечатков формата A4 в час.'),
    'HJD-DP05': (
        'DTG-принтер HJD-DP05, 6 головок, 4 станции, стол 36 × 46 см', 'HJD-DP05',
        'Четырёхстанционный DTG-принтер для печати по одежде из хлопка, льна и денима. Оснащён двумя каретками и четырьмя сменными столами 36 × 46 см. В комплектации две головки Epson i1600-A1 и четыре i3200-A1. Скорость по брошюре HJD — 110 отпечатков формата A4 в час.'),
}

def edited(row):
    sku = row['sku']
    if sku in HJD:
        title, model, description = HJD[sku]
        # The price and all order and availability fields belong to the existing offer.
        price=row.get('price_rub')
        if price:
            price_text=f'{price:,}'.replace(',', ' ')
            description+=f'\n\nЦена этой комплектации — {price_text} ₽.'
        return dict(row, title=title, model=model, description=description)
    if re.fullmatch(r'JC-26B-B0[67]-0[1-6]', sku):
        # JiangChuan 2026 printed pages 5–6 list overlapping codes in two series.
        edition = 'Standard' if '-B06-' in sku else 'Luxury'
        title = re.sub(r'(JC-26B \w+)(?: Standard| Luxury)?, вал', r'\1 '+edition+', вал', row['title'])
        if edition not in title:
            raise ValueError(f'Unexpected series title for {sku}')
        return dict(row, title=title)
    return row

JS = """let sharedProductTitles=new Set();
function prepareCatalogRows(records){
 const rows=[], keys=new Set(), titles=new Set();
 sharedProductTitles=new Set();
 for(const product of records){
  const sku=String(product.sku).trim().toUpperCase();
  const key=sku && sku!=='НЕ УКАЗАН'?'sku:'+sku:product.avito_id?'avito:'+product.avito_id:'';
  if(key && keys.has(key))continue;
  if(key)keys.add(key);
  rows.push(product);
  if(titles.has(product.title))sharedProductTitles.add(product.title);
  titles.add(product.title);
 }
 return rows;
}
function catalogCardTitle(p){
 return sharedProductTitles.has(p.title)?p.title+' · '+p.sku:p.title;
}
function catalogCardModel(p){
 return sharedProductTitles.has(p.title) && (!p.model || p.model===p.sku)?'':modelLabel(p);
}
"""

def wire_catalog(s):
    if 'function prepareCatalogRows(' in s:
        return s
    def replace(src, old, new, n=1):
        if src.count(old)!=n:
            raise ValueError(old)
        return src.replace(old,new)
    s=replace(s,'function applyCatalogRecords(records,openRequested){',JS+'function applyCatalogRecords(records,openRequested){')
    s=replace(s,' items=records;', ' items=prepareCatalogRows(records);')
    return replace(s,"esc(p.title)+'</a></h3>'+printHeadsLabel(p)+modelLabel(p)", "esc(catalogCardTitle(p))+'</a></h3>'+printHeadsLabel(p)+catalogCardModel(p)",2)

def detail(s, old, new):
    # Source titles are plain text across headings, meta tags, alt and Product schema.
    s=s.replace(escape(old['title']), escape(new['title']))
    if old['description']!=new['description']:
        s,n=re.subn(r'(<div class="description">).*?(</div>)',lambda m:m[1]+escape(new['description'])+m[2],s,flags=re.S)
        if n!=1:
            raise ValueError('Missing description: '+old['sku'])
        s=re.sub(r'(<meta name="description" content=")[^"]*(")',lambda m:m[1]+escape(new['description'][:180])+m[2],s)
    def schema(m):
        d=json.loads(m[2])
        if d.get('sku')!=old['sku']:
            raise ValueError('Unexpected product schema')
        if new['sku'] in HJD:
            d['name']=new['title']
            d['description']=new['description']
            if 'model' in d:
                if new['model']:d['model']=new['model']
                else:d.pop('model')
        return m[1]+json.dumps(d,ensure_ascii=False).replace('<','\\u003c')+m[3]
    s,n=SCHEMA.subn(schema,s)
    if n!=1 or not re.search(r'<h1[^>]*>'+re.escape(escape(new['title'])),s):
        raise ValueError('Invalid detail: '+old['sku'])
    return s

def run(read,write):
    originals={}
    pending={}
    def load(path):
        originals[path]=read(path)
        return originals[path].decode()
    def stage(path,s):
        b=s.encode()
        if b!=originals[path]:pending[path]=b
    page='index.html'
    home=load(page)
    boot=BOOT.search(home)
    if not boot:raise ValueError('Missing bootstrap')
    rows=json.loads(boot[2]); joined=[]
    for i in range(1,5):
        path=f'data/part{i}.json'
        part=json.loads(load(path));joined.extend(part)
        proposed=[edited(r) for r in part]
        if proposed!=part:stage(path,json.dumps(proposed,ensure_ascii=False,indent=2)+'\n')
    def by_sku(items):
        return sorted((edited(r) for r in items),key=lambda r:r['sku'])
    if by_sku(joined)!=by_sku(rows):raise ValueError('Catalog snapshot differs from live data files')
    html=home[:boot.start(2)]+'__CATALOG_ROWS__'+home[boot.end(2):]
    proposed=[edited(r) for r in rows]
    for old,new in zip(rows,proposed):
        if old==new:continue
        path='product/'+old['sku'].lower()+'/index.html'
        stage(path,detail(load(path),old,new))
        link_pattern=r'(<a href="/catalog/'+re.escape(path.removesuffix('index.html'))+r'">)([^<]*)(</a>)'
        html=re.sub(link_pattern,lambda m:m[1]+m[2].replace(escape(old['title']),escape(new['title']))+m[3],html)
    updated=wire_catalog(html).replace('__CATALOG_ROWS__',json.dumps(proposed,ensure_ascii=False,separators=(',',':')).replace('<','\\u003c'))
    stage(page,updated)
    for path,b in pending.items():write(path,originals[path],b)

if __name__=='__main__':
    with ftplib.FTP_TLS('p1057897.ftp.ihc.ru',timeout=90,context=ssl.create_default_context()) as ftp:
        ftp.login('p1057897_chatgpt',os.environ['FTP_PASSWORD'])
        ftp.prot_p()
        ftp.cwd('www/mne2.ru/catalog')
        def read(path):
            b=io.BytesIO()
            ftp.retrbinary('RETR '+path,b.write)
            return b.getvalue()
        def write(path,old,b):
            temp=path+'.edition-'+os.environ['GITHUB_RUN_ID']+'.tmp'
            ftp.storbinary('STOR '+temp,io.BytesIO(b))
            if read(temp)!=b or read(path)!=old:
                ftp.delete(temp)
                raise RuntimeError('Concurrent catalog change at '+path)
            ftp.rename(temp,path)
            if read(path)!=b:raise RuntimeError('Write verification failed for '+path)
        run(read,write)
