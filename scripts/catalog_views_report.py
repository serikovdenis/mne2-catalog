"""Private photo ranking for the catalog owner. The archive cache retains every finished week."""
from urllib.parse import urljoin,urlsplit,urlunsplit,quote

REPORT='data/mne2-catalog-views-report-v1.json'

def photos(row):
    urls=[]
    for src in [row.get('image'),*(row.get('images') or [])]:
        if not isinstance(src,str) or not src.strip():continue
        parsed=urlsplit(urljoin('https://mne2.ru/catalog/',src))
        if parsed.scheme not in ('http','https') or parsed.hostname not in ('mne2.ru','www.mne2.ru'):continue
        url=urlunsplit(('https','mne2.ru',parsed.path,parsed.query,''))
        if url not in urls:urls.append(url)
        if len(urls)==3:break
    return urls

def build(rows,special,counts,start,through,updated):
    products=[]
    for r in rows:
        sku=r['sku'];slug=special.get(sku,sku.lower())
        products.append(dict(sku=sku,title=r['title'],brand=r.get('brand') or '',path='/catalog/product/'+quote(slug,safe='-._~')+'/',photos=photos(r),views=counts.get(sku,0)))
    products.sort(key=lambda r:(-r['views'],r['title'].casefold(),r['sku']))
    for i,r in enumerate(products,1):r['rank']=i
    return dict(start=start,through=through,updated_at=updated,
        total=sum(r['views'] for r in products),active=sum(r['views']>0 for r in products),products=products)
