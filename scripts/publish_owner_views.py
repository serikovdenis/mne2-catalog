"""Install the private report entry point without linking it from the public catalog."""
import ftplib,io,os,ssl
from pathlib import Path
assets=Path(__file__).resolve().parents[1]/'owner-report'
with ftplib.FTP_TLS('p1057897.ftp.ihc.ru',context=ssl.create_default_context(),timeout=60) as ftp:
    ftp.login('p1057897_chatgpt',os.environ['FTP_PASSWORD']);ftp.prot_p();ftp.cwd('www/mne2.ru/catalog')
    try:ftp.mkd('statistika')
    except ftplib.error_perm:pass
    ftp.cwd('statistika')
    def read(name):
        b=io.BytesIO();ftp.retrbinary('RETR '+name,b.write);return b.getvalue()
    for name in ['chrome.css','report.css','report.js','index.php']:
        data=(assets/name).read_bytes()
        try:old=read(name)
        except ftplib.error_perm:old=None
        if old==data:continue
        # The staging name keeps the same PHP handler as the final entry.
        temp='staged-'+os.environ['GITHUB_RUN_ID']+'-'+name
        ftp.storbinary('STOR '+temp,io.BytesIO(data))
        if read(temp)!=data:raise RuntimeError('Incomplete upload')
        ftp.rename(temp,name)
        if read(name)!=data:raise RuntimeError('Publication check failed')

    ftp.cwd('../..')
    try:
        ftp.mkd('stat')
    except ftplib.error_perm:
        ftp.cwd('stat')
        ftp.cwd('..')
    ftp.cwd('stat')
    redirect = b"<?php header('Location: /catalog/statistika/', true, 302); exit;"
    if 'index.php' in ftp.nlst():
        if read('index.php') != redirect:
            raise RuntimeError('Short URL already in use')
    else:
        ftp.storbinary('STOR index.php', io.BytesIO(redirect))
    if read('index.php') != redirect:
        raise RuntimeError('Short URL publication check failed')
