"""Publish a complete catalog snapshot without exposing partially uploaded files."""
import ftplib,hashlib,io,json,os,re,sys,time
from urllib.parse import urlsplit
from pathlib import Path
from catalog_footer import with_footer_edge
from catalog_header import sync_header
from catalog_articles import wire as with_product_content

UNPUBLISHED_SKUS=set(json.loads(Path(__file__).with_name('catalog-unpublished-skus.json').read_text(encoding='utf-8')))
IMAGE_OVERRIDES=json.loads(Path(__file__).with_name('catalog-image-overrides.json').read_text(encoding='utf-8'))

def public_record(row):
    # Confidential supplier data stays in private source files, never in public JSON.
    def blocked(key):
        return key in {'price_source','price_status','needs_review','source_url','image_source','filter_confirmations'} or bool(re.search(r'factory_price|purchase|procurement|cost_price|price_cny|price_usd|price_rmb|markup|margin|formula|exchange_rate',key,re.I))
    if isinstance(row,str):
        row=IMAGE_OVERRIDES['urls'].get(row,row)
        return re.sub(r'https?://[^\s<>"\x27]+',lambda m:m[0] if urlsplit(m[0]).hostname in {'mne2.ru','www.mne2.ru','www.youtube.com','youtube.com','youtu.be','www.youtube-nocookie.com'} else '',row)
    if isinstance(row,dict):
        result={k:public_record(v) for k,v in row.items() if not blocked(k)}
        if result.get('sku') in IMAGE_OVERRIDES['cards']:
            result['image']=IMAGE_OVERRIDES['cards'][result['sku']]
            gallery=result.get('images') or []
            result['images']=IMAGE_OVERRIDES.get('galleries',{}).get(result['sku'],gallery if len(gallery)>1 else [result['image']])
        return result
    if isinstance(row,list):return [public_record(v) for v in row]
    return row

def prepare(root):
    records=[]
    for n in range(1,5):
        path=root/'data'/f'part{n}.json'
        rows=public_record(json.loads(path.read_text(encoding='utf-8')))
        rows=[row for row in rows if row.get('sku') not in UNPUBLISHED_SKUS]
        path.write_text(json.dumps(rows,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        records+=rows
    assert records and len({r['sku'] for r in records})==len(records)
    from urllib.parse import urlsplit
    for row in records:
        for url in [row.get('image')]+(row.get('images') or []):
            if isinstance(url,str) and url.startswith(('http:','https:','//')):
                assert urlsplit(url).hostname in {'mne2.ru','www.mne2.ru'}, 'Unmirrored image: '+str(row['sku'])
    html=with_product_content((root/'index.html').read_text(encoding='utf-8'))
    html=re.sub(r'function photoCandidates\(raw\)\{[^\n]*70\.img\.avito[^\n]*',lambda m:'function photoCandidates(raw){const u=String(raw||"").replace(/^http:/,"https:");if(u.includes("/CEHPPRO3838FLB_02.jpg"))return Array.from({length:9},(_,i)=>"https://mne2.ru/catalog/images/CEHPPRO3838FLB_"+String(i+2).padStart(2,"0")+".jpg");return [u]}',html)
    payload=json.dumps(records,ensure_ascii=False,separators=(',',':')).replace('<','\\u003c')
    pattern=r'(<script id="catalogBootstrap" type="application/json">)[\s\S]*?(</script>)'
    html,count=re.subn(pattern,lambda m:m[1]+payload+m[2],html,count=1)
    assert count==1,'Missing embedded catalog snapshot'
    (root/'index.html').write_text(with_footer_edge(html),encoding='utf-8')
    print('COMPLETE_CATALOG_SNAPSHOT',len(records),flush=True)
    return records

def read(ftp,name):
    out=io.BytesIO();ftp.retrbinary('RETR '+name,out.write);return out.getvalue()

def publish(ftp,name,body,run):
    try:
        if read(ftp,name)==body:
            print('UNCHANGED_SKIPPED',name,flush=True);return
    except ftplib.error_perm as e:
        if not str(e).startswith('550'):raise
    temp='.'+name+'.upload-'+run
    ftp.storbinary('STOR '+temp,io.BytesIO(body))
    assert hashlib.sha256(read(ftp,temp)).digest()==hashlib.sha256(body).digest(),'Incomplete FTP upload'
    # Rename only after the entire temporary file is verified. Never truncate live files.
    ftp.rename(temp,name)
    assert read(ftp,name)==body
    print('ATOMIC_CATALOG_PUBLISHED',name,flush=True)

def live_snapshot_skus():
    """Reject replacing a larger live catalog with an old repository recovery snapshot."""
    with ftplib.FTP('p1057897.ftp.ihc.ru',timeout=40) as ftp:
        ftp.login('p1057897_chatgpt',os.environ['FTP_PASSWORD'])
        ftp.cwd('www/mne2.ru/catalog')
        observed=set()
        found=False
        try:
            html=read(ftp,'index.html').decode()
            m=re.search(r'<script[^>]*id="catalogBootstrap"[^>]*>(.*?)</script>',html,re.S)
            if m:
                observed.update(r['sku'] for r in json.loads(m[1]));found=True
        except ftplib.error_perm as e:
            if not str(e).startswith('550'):raise
        for n in range(1,5):
            try:
                observed.update(r['sku'] for r in json.loads(read(ftp,f'data/part{n}.json')));found=True
            except ftplib.error_perm as e:
                if not str(e).startswith('550'):raise
        return observed,found

def main(root):
    records=prepare(root)
    proposed={r['sku'] for r in records}
    observed,found=live_snapshot_skus()
    if found and observed-proposed:
        print('STALE_SNAPSHOT_PROTECTED',len(observed),'live SKUs;',len(proposed),'repository SKUs;',len(observed-proposed),'live-only SKUs. No FTP writes.',flush=True)
        return
    gallery_dir = 'images/fulei-bu-1600e-cold'
    gallery = sorted(str(path.relative_to(root)) for path in (root/gallery_dir).glob('*.webp'))
    gallery += sorted(str(path.relative_to(root)) for path in (root/'images/reviewed-galleries').glob('*/*.webp'))
    for relative in gallery+[f'data/part{n}.json' for n in range(1,5)]+['index.html']:
        for attempt in range(5):
            ftp=None
            try:
                ftp=ftplib.FTP('p1057897.ftp.ihc.ru',timeout=40)
                ftp.login('p1057897_chatgpt',os.environ['FTP_PASSWORD'])
                ftp.cwd('www/mne2.ru/catalog')
                if relative.startswith('images/'):
                    directories = relative.split('/')[:-1]
                    for depth in range(2,len(directories)+1):
                        try:
                            ftp.mkd('/'.join(directories[:depth]))
                        except ftplib.error_perm as error:
                            if not str(error).startswith('550'):raise
                if '/' in relative:ftp.cwd(relative.rsplit('/',1)[0])
                payload=(root/relative).read_bytes()
                if relative=='index.html':
                    payload=sync_header(payload.decode(),read(ftp,'../index.html').decode()).encode()
                publish(ftp,relative.rsplit('/',1)[-1],payload,os.environ.get('GITHUB_RUN_ID','manual'))
                break
            except Exception as e:
                print('CATALOG_RETRY',relative,attempt+1,repr(e),flush=True)
                if attempt==4:raise
                time.sleep(3)
            finally:
                if ftp:ftp.close()
if __name__=='__main__':main(Path(sys.argv[1] if len(sys.argv)>1 else 'catalog'))
