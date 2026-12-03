"""List available site traffic sources without reading individual visits."""
import ftplib,os,re,ssl
from pathlib import PurePosixPath
with ftplib.FTP_TLS('p1057897.ftp.ihc.ru',context=ssl.create_default_context(),timeout=30) as ftp:
    ftp.login('p1057897_chatgpt',os.environ['FTP_PASSWORD'])
    ftp.prot_p()
    root=ftp.pwd()
    def names(path):
        try:
            ftp.cwd(root);ftp.cwd(path);return [PurePosixPath(n).name for n in ftp.nlst() if PurePosixPath(n).name not in {'.','..'}]
        except ftplib.error_perm:return []
    for path in ['.','www','www/mne2.ru','www/mne2.ru/catalog','www/mne2.ru/catalog/product','logs','www/mne2.ru/logs','logs/mne2.ru','data','www_logs','www-logs','statistics','access-logs','www/mne2.ru/awstats','www/mne2.ru/stats']:
        found=names(path)
        matches=[n for n in found if re.search(r'access|webstat|awstats|webalizer|statistic|views|popularity|traffic|\.htaccess|^logs?$|mne2\.ru.*\.gz$',n,re.I)]
        print(path, 'entries',len(found),'traffic candidates',sorted(matches)[:120])
