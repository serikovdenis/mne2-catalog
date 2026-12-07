"""Publish availability-first catalog ranking and transit-only settlement terms."""
import argparse
import ftplib
import io
import json
import os
import re
import ssl
from html import escape
from pathlib import Path

TERM='Полная оплата при получении в Москве или перед отправкой из Москвы в регион.'
TRANSIT=re.compile(r'(<p data-transit="moscow">)(.*?)(</p>)',re.S)
BOOT=re.compile(r'<script id="catalogBootstrap"[^>]*>(.*?)</script>',re.S)
PLANS=re.compile(r'<h2 class="payment-title">.*?</h2>\s*(?:<details class="payment-option"[^>]*>.*?</details>\s*)+',re.S)
STYLE="""
/* One settlement mode for a shipment to Moscow. Covers newly marked static pages. */
.product-panel [data-transit="moscow"]>.transitSettlement{flex-basis:100%;margin:4px 0}
.product-panel:has(>[data-transit="moscow"])>.payment-title,
.product-panel:has(>[data-transit="moscow"])>.payment-option{display:none}
.product-panel:has(>[data-transit="moscow"])>.payment-title+.payment-option{display:block;pointer-events:none;border:0}
.product-panel:has(>[data-transit="moscow"])>.payment-title+.payment-option>summary{display:block;list-style:none}
.product-panel:has(>[data-transit="moscow"])>.payment-title+.payment-option>summary>span,
.product-panel:has(>[data-transit="moscow"])>.payment-title+.payment-option>summary::after,
.product-panel:has(>[data-transit="moscow"])>.payment-title+.payment-option>p{display:none}
"""
RANK_JS=Path(__file__).with_name('catalog_ranking.js').read_text()
RANK_TAG='<script id="catalogViewsSnapshot" type="application/json">'
def once(s,old,new):
    if s.count(old)!=1:raise ValueError('Unexpected template at '+old[:90])
    return s.replace(old,new,1)

def catalog(s,stats):
    snapshot=json.dumps(stats['views'],separators=(',',':'),ensure_ascii=False).replace('<','\\u003c')
    if RANK_TAG in s:
        return re.sub(r'(<script id="catalogViewsSnapshot" type="application/json">).*?(</script>)',lambda m:m[1]+snapshot+m[2],s,flags=re.S)
    s=once(s,'<script id="catalogBootstrap"',RANK_TAG+snapshot+'</script>\n<script id="catalogBootstrap"')
    s=once(s,'function currentAvailabilityBadge(',RANK_JS+'\nfunction currentAvailabilityBadge(')
    s=once(s,'<option value="name">По названию</option>', '<option value="popular">По популярности</option><option value="name">По названию</option>')
    s=once(s,"document.getElementById('f-sort').value='name'","document.getElementById('f-sort').value='popular'")
    s=once(s,"el.id === 'f-sort' ? 'name' : ''","el.id === 'f-sort' ? 'popular' : ''")
    s=once(s,"el.id === 'f-sort' && value === 'name'", "el.id === 'f-sort' && value === 'popular'")
    a=s.index(" const sort=fval('f-sort');");z=s.index(" const currentTitle=",a)
    s=s[:a]+" const sort=fval('f-sort');\n found.sort((a,b)=>compareCatalogProducts(a,b,sort));\n"+s[z:]
    s=once(s,' refreshCatalogRecords(ready);',' refreshCatalogViews();\n refreshCatalogRecords(ready);')
    s=once(s,"esc(cost)+'</div><input type=\"hidden\" name=\"form_started\"", "esc(cost)+(isInTransitToMoscow(p)?'<br>Без предоплаты. "+TERM+"':'')+'</div><input type=\"hidden\" name=\"form_started\"")
    s=once(s,"'Цена: '+cost,'Страница: '","'Цена: '+cost,...(isInTransitToMoscow(p)?['Без предоплаты. "+TERM+"']:[]),'Страница: '")
    return s

def transit_page(s,row):
    if not TRANSIT.search(s):raise ValueError('No transit marker on '+row['sku'])
    # The status row holds links only. Settlement terms belong below the price.
    status = ('<p data-transit="moscow"><a class="stock-label" href="/catalog/?transit=1">В пути в Москву</a> '
              '<a class="transitPayment" href="/catalog/bez-predoplaty/">Доступно без предоплаты</a></p>')
    s=TRANSIT.sub(lambda _:status,s,count=1)
    s=re.sub(r'(href="/catalog/product/product\.css)(?:\?[^"]*)?"',r'\1?v=transit-status-3"',s,count=1)
    full_payment='Полная оплата при получении в Москве или перед отправкой в регион.'
    terms='<p class="transit-terms">'+full_payment+'</p>'
    s=re.sub(r'(</strong>\s*)<p>'+re.escape(full_payment)+'</p>',lambda m:m[1]+terms,s,count=1)
    if 'data-ordinary-payment' not in s:
        def replace(m):
            base=row.get('price_rub')
            price=f'{base:,}'.replace(',',' ')+' ₽' if base else 'Цена по запросу'
            # Keep ordinary terms inert. If the transit marker is removed, restore them.
            return ('<div data-conditional-offer><h2>'+escape(price)+'</h2><template data-ordinary-payment>'+
                    m[0]+'</template></div><script>(function(){const box=document.currentScript.previousElementSibling;'
                    'if(!box.parentElement.querySelector(\'[data-transit="moscow"]\'))'
                    'box.replaceWith(box.querySelector("template").content.cloneNode(true));})();</script>')
        s=PLANS.sub(replace,s)
    else:
        price=row.get('price_rub')
        amount=f'{price:,}'.replace(',',' ')+' ₽' if price else 'Цена по запросу'
        s=re.sub(r'(<div data-conditional-offer><h2>).*?(</h2>)',lambda m:m[1]+escape(amount)+m[2],s,count=1)
    if terms not in s:
        if '<template data-ordinary-payment>' in s:
            s=s.replace('<template data-ordinary-payment>',terms+'<template data-ordinary-payment>',1)
        else:
            s,n=re.subn(r'(<p data-transit="moscow">.*?</p>\s*<(strong|h2)>[^<]+</\2>)',
                        lambda m:m[1]+terms,s,count=1,flags=re.S)
            if n!=1:raise ValueError('Cannot locate the price on '+row['sku'])
    return s

def run(read,write,refresh_only=False):
    old=read('index.html');s=old.decode();rows=json.loads(BOOT.search(s)[1])
    changes={}
    def change(path,fn):
        original=read(path);updated=fn(original.decode()).encode()
        if original!=updated:changes[path]=(original,updated)
    stats=json.loads(read('data/popularity.json'))
    if not refresh_only:
        change('product/product.css',lambda v:v if STYLE.strip() in v else v.rstrip()+'\n'+STYLE)
        change('bez-predoplaty/index.html',lambda v:v if 'Для товаров в пути действует только' in v else once(v,'<p class="paymentScope">','<p class="paymentScope">Для товаров в пути действует только оплата при получении в Москве или перед отправкой в регион. '))
    for row in rows:
        if row.get('in_transit_moscow') and not row.get('stock_moscow'):
            change('product/'+row['sku'].lower()+'/index.html',lambda v:transit_page(v,row))
    home=catalog(s,stats).encode()
    if old!=home:changes['index.html']=(old,home)
    for path,(before,after) in changes.items():write(path,before,after)

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--refresh',action='store_true')
    args=parser.parse_args()
    with ftplib.FTP_TLS('p1057897.ftp.ihc.ru',context=ssl.create_default_context(),timeout=90) as ftp:
        ftp.login('p1057897_chatgpt',os.environ['FTP_PASSWORD']);ftp.prot_p();ftp.cwd('www/mne2.ru/catalog')
        def read(path):
            b=io.BytesIO();ftp.retrbinary('RETR '+path,b.write);return b.getvalue()
        def write(path,old,new):
            tmp=path+'.ranking-'+os.environ['GITHUB_RUN_ID']+'.tmp'
            ftp.storbinary('STOR '+tmp,io.BytesIO(new))
            if read(tmp)!=new or read(path)!=old:
                ftp.delete(tmp);raise RuntimeError('Catalog changed during publication at '+path)
            ftp.rename(tmp,path)
            if read(path)!=new:raise RuntimeError('Incorrect upload at '+path)
        run(read,write,args.refresh)
