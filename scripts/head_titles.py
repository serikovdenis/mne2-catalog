"""Show the installed printhead count in HJD printer titles."""
import ftplib, io, json, os, re
from html import escape
TITLES={
'HJD-DP03':(4,'DTG-принтер HJD-DP03, 4 головки, 2 станции'),
'HJD-DTG-4ST-2C':(6,'DTG-принтер HJD, 6 головок, 2 каретки, 4 станции'),
'HJD-DP05':(6,'DTG-принтер HJD-DP05, 6 головок, 2 каретки, 4 станции'),
'HJD-S05-6090':(3,'Планшетный УФ-принтер HJD-S05 6090, 3 головки'),
'HJD-9060':(3,'Планшетный УФ-принтер HJD-S05 9060, 3 головки'),
'HJD-S06':(1,'Многофункциональный УФ-принтер HJD-S06, 1 головка, 30 см'),
}
def modify(rows):
    by_sku={r['sku']:r for r in rows}
    previous={}
    for sku,(count,title) in TITLES.items():
        row=by_sku[sku]
        previous[sku]=row['title']
        row.update(title=title,print_heads=count)
    return previous
def run(read,write):
    idx=read('index.html');s=idx.decode();m=re.search(r'<script id="catalogBootstrap" type="application/json">(.*?)</script>',s,re.S);assert m
    records=json.loads(m[1]);original=modify(records)
    data=read('data/part4.json');rows=json.loads(data);assert modify(rows)==original
    for sku,(count,title) in TITLES.items():
        path='product/'+sku.lower()+'/index.html';old=read(path);page=old.decode()
        assert '<h1>'+escape(original[sku])+'</h1>' in page
        page=page.replace(escape(original[sku]),escape(title))
        assert '<h1>'+title+'</h1>' in page and json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>',page,re.S)[1])['name']==title
        write(path,old,page.encode())
        print("Verified",sku,title,flush=True)
    write('data/part4.json',data,(json.dumps(rows,ensure_ascii=False,indent=2)+'\n').encode())
    payload=json.dumps(records,ensure_ascii=False,separators=(',',':')).replace('<','\\u003c')
    write('index.html',idx,(s[:m.start(1)]+payload+s[m.end(1):]).encode())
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
