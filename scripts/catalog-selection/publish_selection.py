from pathlib import Path
import ftplib,os,io,sys
def patch(s):
    if 'function restoreSelection()' in s:return s
    def once(a,b):
        nonlocal s
        assert s.count(a)==1,a;s=s.replace(a,b)
    once('<p class="resultMeta" id="resultMeta">','<button type="button" id="shareSelection">Скопировать ссылку на подборку</button> <span role="status" id="shareSelectionStatus"></span><p class="resultMeta" id="resultMeta">')
    js=Path(__file__).with_name('selection.js').read_text()
    once('const onLoaded=()=>',js+'\nconst onLoaded=()=>')
    once("textContent='Подобрать по шагам →';showCategories();showProducts()", "textContent='Подобрать по шагам →';restoreSelection();showCategories();showProducts()")
    once('showProducts=function(){\n syncStockView();','showProducts=function(){\n syncStockView();syncSelection();')
    once('brand=e.target.value;showProducts()', 'brand=e.target.value;pageSize=brand?Math.max(24,items.length):24;showProducts()')
    return s
if __name__=='__main__':
    if len(sys.argv)>1:Path(sys.argv[2]).write_text(patch(Path(sys.argv[1]).read_text()))
    else:
        with ftplib.FTP_TLS('p1057897.ftp.ihc.ru',timeout=90) as ftp:
            ftp.login('p1057897_chatgpt',os.environ['FTP_PASSWORD']);ftp.prot_p();ftp.cwd('www/mne2.ru/catalog')
            def read(p):
                b=io.BytesIO();ftp.retrbinary('RETR '+p,b.write);return b.getvalue()
            old=read('index.html');new=patch(old.decode()).encode()
            if old!=new:
                tmp='index.html.selection-next';ftp.storbinary('STOR '+tmp,io.BytesIO(new));assert read(tmp)==new and read('index.html')==old;ftp.rename(tmp,'index.html')
            assert read('index.html')==new
