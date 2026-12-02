"""Use the Moscow availability badge for incoming stock, with on-hand priority."""
import os,re,ftplib,json,io
TEXT='В пути в Москву'
PRIORITY='В наличии в Москве'
STYLE=r'<style id="moscow-arrival-style">.*?</style>'
PILL='<style id="moscow-status-pill">.product-panel .moscowStatusPill{display:inline-flex;align-items:center;gap:6px;border:1px solid #146b35;background:#146b35;color:#fff;padding:6px 10px;border-radius:999px;font:750 12px/1.25 system-ui,sans-serif;text-decoration:none}.product-panel .moscowStatusPill::before{content:"";width:6px;height:6px;flex:none;border-radius:50%;background:#fff}@media(max-width:490px){.product-panel .moscowStatusPill{font-size:11px;padding:5px 9px;gap:5px}}</style>'
def update(rows):
    targets={}
    for r in rows:
        if r.get('moscow_arrival_note') or r.get('in_transit_moscow'):
            r.pop('moscow_arrival_note',None)
            r['in_transit_moscow']=True
            targets[r['sku']]=bool(r.get('stock_moscow'))
    return targets
def page(data,stock):
    s=re.sub(STYLE,'',data.decode(),flags=re.S)
    s=s.replace(PILL,'')
    s,n=re.subn(r'<p class="moscowArrivalBadge">.*?</p>|<p data-transit="moscow">.*?</p>', '' if stock else '<p data-transit="moscow"><span class="moscowStatusPill">'+TEXT+'</span></p>',s,flags=re.S)
    if stock:
        assert PRIORITY in s
        s=s.replace('class="stock-label"','class="stock-label moscowStatusPill"')
    else:assert n==1
    assert 'Ожидается в Москве' not in s and s.count(TEXT)==int(not stock)
    return s.replace('</head>',PILL+'</head>',1).encode()
def run(read,write):
    idx=read('index.html');s=idx.decode();m=re.search(r'<script id="catalogBootstrap" type="application/json">(.*?)</script>',s,re.S);assert m
    records=json.loads(m[1]);targets=update(records);assert len(targets)==10
    s=s[:m.start(1)]+json.dumps(records,ensure_ascii=False,separators=(',',':')).replace('<','\\u003c')+s[m.end(1):]
    s=re.sub(STYLE,'',s,flags=re.S)
    fn="""function arrivalBadge(p){return p.in_transit_moscow && !p.stock_moscow ? '<span class="stockMoscowBadge" data-transit="moscow">В пути в Москву</span>' : ''}"""
    s,count=re.subn(r'function arrivalBadge\(p\)\{[^\n]*?\}',lambda _:fn,s);assert count==1
    staged={};seen={}
    for n in range(1,5):
        path=f'data/part{n}.json';b=read(path);rows=json.loads(b);subset=update(rows);seen.update(subset)
        if subset:staged[path]=(b,(json.dumps(rows,ensure_ascii=False,indent=2)+'\n').encode())
    assert seen==targets
    for sku,stock in targets.items():
        path='product/'+sku.lower()+'/index.html';b=read(path);write(path,b,page(b,stock))
    for k,(b,v) in staged.items():write(k,b,v)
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
