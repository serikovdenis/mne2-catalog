"""Use printer titles for head counts and derive deposit-free eligibility from transit status."""
import ftplib
import io
import json
import os
import re
import ssl

BADGE = 'Доступно без предоплаты'
PAY_LINK = '<a class="transitPayment" href="/catalog/bez-predoplaty/">'+BADGE+'</a>'
CSS = """
/* Deposit-free terms follow the transit status on product pages. */
.product-panel p[data-transit="moscow"]{display:flex;align-items:center;gap:6px;flex-wrap:wrap}
.product-panel .transitPayment,.product-panel p[data-transit="moscow"]:not(:has(.transitPayment))::after{display:inline-flex;align-items:center;gap:6px;padding:6px 10px;border:1px solid #264b72;border-radius:999px;background:#264b72;color:white;font:750 12px/1.25 system-ui,sans-serif;text-decoration:none}
.product-panel .transitPayment::before{content:"";width:6px;height:6px;border-radius:50%;background:white}
.product-panel p[data-transit="moscow"]:not(:has(.transitPayment))::after{content:"Доступно без предоплаты"}
.product-panel p[data-transit="moscow"]+.independentNoDeposit{display:none}
.product-panel .transitPayment:hover,.product-panel .transitPayment:focus-visible{background:#193f68}
"""
OLD_HEAD_STYLE = re.compile(r'<style id="mne2-print-heads-style">.*?</style>',re.S)
OLD_HEAD_LINE = re.compile(r'<p class="mne2PrintHeads">Печатающие головки:[^<]*</p>')
TRANSIT_MARK = re.compile(r'(<p data-transit="moscow">)(.*?)(</p>)',re.S)


def catalog(s):
    if 'function printHeadsLabel(' in s:
        if s.count('+printHeadsLabel(p)')!=3:raise ValueError('Unexpected printer label renderers')
        s=s.replace('+printHeadsLabel(p)','')
        s=re.sub(r'^function printHeadsLabel\(p\)[^\n]*\n','',s,flags=re.M)
        s=re.sub(r'^const printHeadCounts=[^\n]*\n','',s,flags=re.M)
    s=OLD_HEAD_STYLE.sub('',s)
    s=s.replace('return currentAvailabilityBadge(p)+arrivalBadge(p)','return arrivalBadge(p)+currentAvailabilityBadge(p)')
    s=s.replace('p.no_prepayment===true&&p.stock_moscow!==true?', '(p.no_prepayment===true||isInTransitToMoscow(p))&&p.stock_moscow!==true?')
    s=s.replace('Для отдельных моделей доступен заказ без предоплаты.', 'Без предоплаты доступны все товары в пути в Москву и отдельные модели под заказ.')
    if 'isInTransitToMoscow(p))&&p.stock_moscow' not in s or 'printHeadsLabel' in s or 'mne2PrintHeads' in s:
        raise ValueError('Unexpected catalog availability markup')
    return s


def detail(s, count, transit):
    if count:
        h=re.search(r'<h1[^>]*>(.*?)</h1>',s,re.S)
        if not h or not re.search(r'\b'+str(count)+r'\s+голов(?:ка|ки|ок)\b',h[1],re.I):
            raise ValueError('Head count missing from the product title')
        s=OLD_HEAD_STYLE.sub('',OLD_HEAD_LINE.sub('',s))
        if 'mne2PrintHeads' in s:raise ValueError('Unexpected secondary head count')
    if transit:
        # A returning visitor may still have the pre-transit stylesheet in cache.
        s=re.sub(r'(/catalog/product/product\.css)(?:\?[^"]*)?"',r'\1?v=transit-payment-1"',s,count=1)
        def payment(m):
            body=m[2]
            if 'В пути в Москву' not in body:raise ValueError('Unknown transit label')
            if PAY_LINK not in body:body+=' '+PAY_LINK
            return m[1]+body+m[3]
        s,n=TRANSIT_MARK.subn(payment,s)
        if n!=1:raise ValueError('Transit record and product status disagree')
        s=s.replace('</a></p><p>'+BADGE+'</p>','</a></p><p class="independentNoDeposit">'+BADGE+'</p>')
    return s


def payment_terms(s):
    s=s.replace('Для избранных моделей первоначальный платёж не требуется.', 'Все товары с отметкой «В пути в Москву» можно заказать без первоначального платежа.')
    s=s.replace('Схема доступна для отдельных моделей.', 'Схема доступна для всех товаров <a href="/catalog/?transit=1#resultTitle">в пути в Москву</a> и отдельных моделей под заказ.')
    if '?transit=1#resultTitle' not in s:raise ValueError('Missing transit terms')
    return s


def run(read,write):
    home=read('index.html');s=home.decode()
    match=re.search(r'<script id="catalogBootstrap" type="application/json">(.*?)</script>',s,re.S)
    rows=json.loads(match[1]); changes={}
    def change(path,fn):
        before=read(path);after=fn(before.decode()).encode()
        if before!=after:changes[path]=(before,after)
    change('product/product.css',lambda v:v if CSS.strip() in v else v.rstrip()+'\n'+CSS)
    for r in rows:
        transit=r.get('in_transit_moscow') and not r.get('stock_moscow')
        count=r.get('print_heads')
        if transit or count:
            change('product/'+r['sku'].lower()+'/index.html',lambda v:detail(v,count,transit))
    change('bez-predoplaty/index.html',payment_terms)
    updated=catalog(s).encode()
    if updated!=home:changes['index.html']=(home,updated)
    for path,(old,new) in changes.items():write(path,old,new)

if __name__=='__main__':
    with ftplib.FTP_TLS('p1057897.ftp.ihc.ru',timeout=90,context=ssl.create_default_context()) as ftp:
        ftp.login('p1057897_chatgpt',os.environ['FTP_PASSWORD'])
        ftp.prot_p()
        ftp.cwd('www/mne2.ru/catalog')
        def read(path):
            buffer=io.BytesIO()
            ftp.retrbinary('RETR '+path,buffer.write)
            return buffer.getvalue()
        def write(path,old,new):
            temp=path+'.display-'+os.environ['GITHUB_RUN_ID']+'.tmp'
            ftp.storbinary('STOR '+temp,io.BytesIO(new))
            if read(temp)!=new or read(path)!=old:
                ftp.delete(temp)
                raise RuntimeError('Catalog changed during publication at '+path)
            ftp.rename(temp,path)
            if read(path)!=new:raise RuntimeError('Published content differs at '+path)
        run(read,write)
