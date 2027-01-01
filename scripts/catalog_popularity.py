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
import time
from urllib.parse import parse_qsl, unquote
from zoneinfo import ZoneInfo
from catalog_views_report import build, REPORT

ROOT='www/mne2.ru/catalog/'
CACHE='data/mne2-catalog-access-rollups-v1.json'
PUBLIC=ROOT+'data/popularity.json'
ARCHIVE=re.compile(r'mne2\.ru_access\.log-(\d{8})\.gz$')
STAMP=re.compile(rb'(\d\d/\w{3}/\d{4}:\d\d):\d\d:\d\d(?: ([+-]\d{4}))?')
REQUEST=re.compile(rb'"GET /catalog/product/([^/\s?#"]+)(?:/(?:index\.html)?)?(?:\?([^\s"]*))? HTTP/[\d.]+"\s+(200|304)\b')
SHAPE_SAMPLES=set()
def note_format(line):
    if len(SHAPE_SAMPLES)>=5:return
    def mask(m):
        v=m[0]
        if v.startswith(b'"GET '):
            return b'"GET /catalog/product/SLUG'+(b'/index.html' if b'/index.html' in v else b'')+(b'/' if b'/ HTTP' in v else b'')+(b'?Q' if b'?' in v else b'')+b' HTTP"'
        if v.startswith(b'['):return b'[TIMESTAMP]' if STAMP.search(v) else b'[FIELD]'
        if v.startswith(b'"'):return b'"FIELD"'
        if v in {b'200',b'304',b'301',b'404',b'302'}:return v
        return b'N' if v.isdigit() else b'X'
    SHAPE_SAMPLES.add(re.sub(rb'"[^"]*"|\[[^\]]*\]|[^\s]+',mask,line).strip()[:300].decode('ascii','replace'))
ROBOT=re.compile(rb'bot\b|\bbot|spider|crawl|slurp|yandex|bytespider|headless|playwright|puppeteer|python|curl/|wget/|go-http-client|httpclient|facebookexternalhit|lighthouse|httpx|uptimerobot|preview|whatsapp|monitoring|petalsearch|bingpreview',re.I)
# Identifiers used by MNE2 maintenance scripts, including older checks.
FILTER_VERSION = 2
MAINTENANCE_AGENT = re.compile(rb'\bMNE2(?:-Catalog-QA|-single-product-check|-Gallery-Audit|-Reviewed-Prepare|PhotoAudit|CatalogPhotoMirror|PhotoReview)\b', re.I)

def maintenance_request(agent, query):
    if MAINTENANCE_AGENT.search(agent):
        return True
    if not query:
        return False
    return any((key == 'mne2_qa' and value == '1') or
               (key == 'hjd_check' and re.fullmatch(r'\d{10}(?:\.\d+)?', value))
               for key, value in parse_qsl(query.decode('ascii', 'replace'), keep_blank_values=True))

MOSCOW=ZoneInfo('Europe/Moscow')

@lru_cache(maxsize=2048)
def local_day(stamp,offset):
    return datetime.strptime((stamp+b' '+offset).decode(),'%d/%b/%Y:%H %z').astimezone(MOSCOW).date().isoformat()

def count_log(lines):
    days=defaultdict(Counter)
    product_requests=0
    recognized=0
    maintenance=0
    earliest=None
    for line in lines:
        if earliest is None:
            timestamp=STAMP.search(line)
            if timestamp:earliest=local_day(timestamp[1],timestamp[2] or b'+0300')
        if b'GET /catalog/product/' not in line:continue
        product_requests+=1
        m=REQUEST.search(line);stamp=STAMP.search(line)
        if not (m and stamp):
            note_format(line)
            continue
        recognized+=1
        fields=re.findall(rb'"([^"]*)"',line[m.end():])
        agent=fields[1] if len(fields)>1 else (fields[0] if fields else b'')
        if maintenance_request(agent, m[2]):
            maintenance += 1
            continue
        if not agent or agent==b'-' or ROBOT.search(agent):
            note_format(line)
            continue
        slug=unquote(m[1].decode('ascii','replace')).lower()
        days[local_day(stamp[1],stamp[2] or b'+0300')][slug]+=1
    return {'filter_version': FILTER_VERSION, 'maintenance': maintenance, 'days':dict(days),'product_requests':product_requests,'recognized':recognized,'first_log_day':earliest}

def read(ftp,path):
    b=io.BytesIO()
    ftp.retrbinary('RETR '+path,b.write)
    return b.getvalue()

def put(ftp,path,payload):
    temp=path+'.ranking-'+os.environ['GITHUB_RUN_ID']+'.tmp'
    ftp.storbinary('STOR '+temp,io.BytesIO(payload))
    if read(ftp,temp)!=payload:raise RuntimeError('Incomplete aggregate upload')
    ftp.rename(temp,path)
    if read(ftp,path)!=payload:raise RuntimeError('Aggregate readback mismatch')

def main():
    today=datetime.now(MOSCOW).date();first=today-timedelta(days=29)
    with ftplib.FTP_TLS('p1057897.ftp.ihc.ru',context=ssl.create_default_context(),timeout=100) as ftp:
        ftp.login('p1057897_chatgpt',os.environ['FTP_PASSWORD']);ftp.prot_p()
        s=read(ftp,ROOT+'index.html').decode()
        rows=json.loads(re.search(r'<script id="catalogBootstrap"[^>]*>(.*?)</script>',s,re.S)[1])
        slugs={p['sku'].lower():p['sku'] for p in rows}
        # Use the same non-ASCII slug mapping as catalogProductPath().
        paths=re.search(r'Object\.hasOwn\((\{[^}]*\}),p\.sku',s)
        special=json.loads(paths[1]) if paths else {}
        slugs.update({slug:sku for sku,slug in special.items()})
        try:cached=json.loads(read(ftp,CACHE))
        except ftplib.error_perm as error:
            if not str(error).startswith('550'): raise
            cached={}
        def logfiles():
            return sorted(n.split('/')[-1] for n in ftp.nlst('logs') if n.split('/')[-1]=='mne2.ru_access.log' or ARCHIVE.fullmatch(n.split('/')[-1]))
        files=logfiles()
        if 'mne2.ru_access.log' not in files:raise RuntimeError('Current access log unavailable')
        # Do not discard completed archives after the hosting provider rotates them out.
        cache=dict(cached);active_record=None
        for name in files:
            path='logs/'+name
            archive=bool(ARCHIVE.fullmatch(name));key=''
            if archive:
                ftp.voidcmd('TYPE I');key=name+'-'+str(ftp.size(path))+'-'+ftp.sendcmd('MDTM '+path).split()[-1]
            record=cached.get(key)
            if record is None or record.get('filter_version') != FILTER_VERSION:
                with tempfile.TemporaryFile() as temp:
                    ftp.retrbinary('RETR '+path,temp.write,blocksize=262144)
                    temp.seek(0)
                    if archive:
                        with gzip.GzipFile(fileobj=temp) as stream:record=count_log(stream)
                    else:record=count_log(temp)
            if archive:
                # A replacement archive with the same filename supersedes the older fingerprint.
                for old in [old for old in cache if old!=key and old.startswith(name+'-')]:
                    del cache[old]
                cache[key]=record
            else:active_record=record
        if logfiles()!=files or active_record is None:raise LogsRotated('Access logs rotated during refresh. Retry.')
        records = [*cache.values(), active_record]
        excluded = sum(record.get('maintenance', 0) for record in records)
        legacy = sum(record.get('filter_version') != FILTER_VERSION for record in records)
        print(f'Marked maintenance requests excluded: {excluded}. Archives retained only as older aggregates: {legacy}.')
        total=Counter();lifetime=Counter();seen=parsed=0;starts=[]
        daily = defaultdict(Counter)
        dates = [(today - timedelta(days=offset)).isoformat() for offset in range(89, -1, -1)]
        current_skus = {row['sku'] for row in rows}
        current_slugs = {slug for slug, sku in slugs.items() if sku in current_skus}
        for record in records:
            seen+=record['product_requests'];parsed+=record['recognized']
            if record.get('first_log_day'):starts.append(record['first_log_day'])
            for day,counts in record['days'].items():
                starts.append(day);lifetime.update(counts)
                if dates[0] <= day <= dates[-1]:
                    for slug, n in counts.items():
                        if slug in current_slugs:
                            daily[day][slugs[slug]] += n
                if first.isoformat()<=day<=today.isoformat():total.update(counts)
        if seen and not parsed:raise RuntimeError('Unrecognized access log format: '+repr(sorted(SHAPE_SAMPLES)))
        views={sku:total[slug] for slug,sku in slugs.items() if total[slug]}
        stats=dict(start=first.isoformat(),through=today.isoformat(),updated_at=datetime.now(timezone.utc).isoformat(timespec='seconds'),views=views)
        print(f'{len(files)} log files, {parsed} parsed successful page requests, {sum(views.values())} qualifying views across {len(views)} current products',flush=True)
        if not starts:raise RuntimeError('No verified retained traffic history.')
        lifetime_by_sku=Counter()
        for slug,n in lifetime.items():
            if slug in slugs:lifetime_by_sku[slugs[slug]]+=n
        report=build(rows,special,lifetime_by_sku,min(starts),today.isoformat(),stats['updated_at'])
        report['daily_views'] = [
            dict(date=day, views=sum(daily[day].values()), by_sku=daily[day])
            if day >= report['start'] else dict(date=day, views=None)
            for day in dates
        ]
        if cache!=cached:
            put(ftp,CACHE,json.dumps(cache,separators=(',',':')).encode())
        put(ftp,REPORT,json.dumps(report,ensure_ascii=False,separators=(',',':')).encode())
        put(ftp,PUBLIC,json.dumps(stats,ensure_ascii=False,separators=(',',':')).encode())

class LogsRotated(RuntimeError):
    pass


def refresh_with_retry(refresh=main, sleep=time.sleep, attempts=2):
    # Every retry starts a fresh FTPS connection and fresh source snapshot.
    # Never retry permission, integrity or format failures.
    for attempt in range(attempts):
        try:
            return refresh()
        except (OSError, EOFError, ftplib.error_temp, LogsRotated) as error:
            if attempt + 1 == attempts:
                raise
            print('Transient aggregate refresh failure:', type(error).__name__, '; reconnecting once', flush=True)
            sleep(5 * (attempt + 1))


if __name__=='__main__':refresh_with_retry()
