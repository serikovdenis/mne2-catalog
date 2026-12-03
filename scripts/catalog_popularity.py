"""Publish only aggregate product-page views from the site's rotated access logs."""
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from functools import lru_cache
import ftplib
import gzip
import io
import json
import os
import re
import ssl
import tempfile
from urllib.parse import unquote
from zoneinfo import ZoneInfo

ROOT='www/mne2.ru/catalog/'
CACHE='data/mne2-catalog-access-rollups-v1.json'
PUBLIC=ROOT+'data/popularity.json'
ARCHIVE=re.compile(r'mne2\.ru_access\.log-(\d{8})\.gz$')
ENTRY=re.compile(rb'\[(\d\d/\w{3}/\d{4}:\d\d):\d\d:\d\d ([+-]\d{4})\]\s+"GET /catalog/product/([^/\s?#"]+)/(?:index\.html)?(?:\?[^\s"]*)? HTTP/[\d.]+" (200|304)\s+(?:\d+|-)\s+"[^"]*"\s+"([^"]*)"')
ROBOT=re.compile(rb'bot\b|\bbot|spider|crawl|slurp|yandex|bytespider|headless|playwright|puppeteer|python|curl/|wget/|go-http-client|httpclient|facebookexternalhit|lighthouse|httpx|uptimerobot|preview|whatsapp|monitoring|petalsearch|bingpreview',re.I)
MOSCOW=ZoneInfo('Europe/Moscow')

@lru_cache(maxsize=2048)
def local_day(stamp,offset):
    return datetime.strptime((stamp+b' '+offset).decode(),'%d/%b/%Y:%H %z').astimezone(MOSCOW).date().isoformat()

def count_log(lines):
    days=defaultdict(Counter)
    product_requests=0
    recognized=0
    for line in lines:
        if b'GET /catalog/product/' not in line:continue
        product_requests+=1
        m=ENTRY.search(line)
        if not m:continue
        recognized+=1
        agent=m[5]
        if agent in (b'',b'-') or ROBOT.search(agent):continue
        slug=unquote(m[3].decode('ascii','replace')).lower()
        days[local_day(m[1],m[2])][slug]+=1
    return {'days':dict(days),'product_requests':product_requests,'recognized':recognized}

def read(ftp,path):
    b=io.BytesIO()
    ftp.retrbinary('RETR '+path,b.write)
    return b.getvalue()

def put(ftp,path,payload):
    temp=path+'.ranking-'+os.environ['GITHUB_RUN_ID']+'.tmp'
    ftp.storbinary('STOR '+temp,io.BytesIO(payload))
    if read(ftp,temp)!=payload:raise RuntimeError('Incomplete aggregate upload')
    ftp.rename(temp,path)

def main():
    today=datetime.now(MOSCOW).date();first=today-timedelta(days=29)
    with ftplib.FTP_TLS('p1057897.ftp.ihc.ru',context=ssl.create_default_context(),timeout=100) as ftp:
        ftp.login('p1057897_chatgpt',os.environ['FTP_PASSWORD']);ftp.prot_p()
        s=read(ftp,ROOT+'index.html').decode()
        rows=json.loads(re.search(r'<script id="catalogBootstrap"[^>]*>(.*?)</script>',s,re.S)[1])
        slugs={p['sku'].lower():p['sku'] for p in rows}
        # Use the same non-ASCII slug mapping as catalogProductPath().
        paths=re.search(r'Object\.hasOwn\((\{[^}]*\}),p\.sku',s)
        if paths:
            slugs.update({slug:sku for sku,slug in json.loads(paths[1]).items()})
        try:cached=json.loads(read(ftp,CACHE))
        except ftplib.error_perm:cached={}
        def logfiles():
            return sorted(n.split('/')[-1] for n in ftp.nlst('logs') if n.split('/')[-1]=='mne2.ru_access.log' or (ARCHIVE.fullmatch(n.split('/')[-1]) and ARCHIVE.fullmatch(n.split('/')[-1])[1]>=first.strftime('%Y%m%d')))
        files=logfiles()
        if 'mne2.ru_access.log' not in files:raise RuntimeError('Current access log unavailable')
        cache={};total=Counter();seen=parsed=0
        for name in files:
            path='logs/'+name
            archive=bool(ARCHIVE.fullmatch(name));key=''
            if archive:
                ftp.voidcmd('TYPE I');key=name+'-'+str(ftp.size(path))+'-'+ftp.sendcmd('MDTM '+path).split()[-1]
            record=cached.get(key)
            if record is None:
                with tempfile.TemporaryFile() as temp:
                    ftp.retrbinary('RETR '+path,temp.write,blocksize=262144)
                    temp.seek(0)
                    if archive:
                        with gzip.GzipFile(fileobj=temp) as stream:record=count_log(stream)
                    else:record=count_log(temp)
            if archive:cache[key]=record
            seen+=record['product_requests'];parsed+=record['recognized']
            for date,views in record['days'].items():
                if first.isoformat()<=date<=today.isoformat():total.update(views)
        if logfiles()!=files:raise RuntimeError('Access logs rotated during refresh. Retry.')
        if seen and not parsed:raise RuntimeError('Unrecognized access log format')
        views={sku:total[slug] for slug,sku in slugs.items() if total[slug]}
        stats=dict(start=first.isoformat(),through=today.isoformat(),updated_at=datetime.now(timezone.utc).isoformat(timespec='seconds'),views=views)
        print(f'{len(files)} log files, {parsed} parsed successful page requests, {sum(views.values())} qualifying views across {len(views)} current products',flush=True)
        if not sum(views.values()) and seen:raise RuntimeError('No verified product views. Prior ranking preserved.')
        if cache!=cached:
            try:put(ftp,CACHE,json.dumps(cache,separators=(',',':')).encode())
            except ftplib.error_perm:print('Optional archive cache unavailable')
        put(ftp,PUBLIC,json.dumps(stats,ensure_ascii=False,separators=(',',':')).encode())

if __name__=='__main__':main()
