from pathlib import Path
import ftplib,os,io,sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from catalog_header import sync_header
from catalog_navigation import apply_navigation
from catalog_prices import apply_catalog_prices
def apply_category_reset(page):
    """Reuse the catalog reset when a visitor switches categories."""
    handler = """ document.querySelectorAll('[data-category]').forEach(button => {
   button.onclick = () => {
     const category = active === button.dataset.category ? '' : button.dataset.category;
     pickerStep = 0;
     pickerAnswers = {};
     document.getElementById('pickerBody').hidden = true;
     document.getElementById('pickerStart').hidden = false;
     resetFilters(category);
     document.getElementById('resultTitle').scrollIntoView({behavior:'smooth',block:'start'});
   };
 });"""
    changes = [
        ("function resetFilters(){\n wizardApplied=false;active='';",
         "function resetFilters(category = ''){\n wizardApplied=false;active=category;"),
        ("document.getElementById('f-reset').onclick=resetFilters;",
         "document.getElementById('f-reset').onclick=()=>resetFilters();"),
        (" document.querySelectorAll('[data-category]').forEach(b=>b.onclick=()=>{"
         "wizardApplied=false;active=active===b.dataset.category?'':b.dataset.category;"
         "pageSize=24;showCategories();showProducts();"
         "document.getElementById('resultTitle').scrollIntoView({behavior:'smooth',block:'start'})});",
         handler),
    ]
    for old, new in changes:
        if page.count(new) == 1 and old not in page:
            continue
        if page.count(old) != 1 or new in page:
            raise ValueError("Unexpected category navigation markup: " + old[:80])
        page = page.replace(old, new, 1)
    return page


def patch(s, homepage=None):
    if homepage is not None:
        s = sync_header(s, homepage)
    s = apply_catalog_prices(s)
    s = apply_category_reset(s)
    if 'function restoreSelection()' in s:return apply_navigation(s)
    def once(a,b):
        nonlocal s
        assert s.count(a)==1,a;s=s.replace(a,b)
    once('<p class="resultMeta" id="resultMeta">','<button type="button" id="shareSelection">Скопировать ссылку на подборку</button> <span role="status" id="shareSelectionStatus"></span><p class="resultMeta" id="resultMeta">')
    js=Path(__file__).with_name('selection.js').read_text()
    once('const onLoaded=()=>',js+'\nconst onLoaded=()=>')
    once("textContent='Подобрать по шагам →';showCategories();showProducts()", "textContent='Подобрать по шагам →';restoreSelection();showCategories();showProducts()")
    once('showProducts=function(){\n syncStockView();','showProducts=function(){\n syncStockView();syncSelection();')
    once('brand=e.target.value;showProducts()', 'brand=e.target.value;pageSize=brand?Math.max(24,items.length):24;showProducts()')
    return apply_navigation(s)
if __name__=='__main__':
    if len(sys.argv)>1:Path(sys.argv[2]).write_text(patch(Path(sys.argv[1]).read_text()))
    else:
        with ftplib.FTP_TLS('p1057897.ftp.ihc.ru',timeout=90) as ftp:
            ftp.login('p1057897_chatgpt',os.environ['FTP_PASSWORD']);ftp.prot_p();ftp.cwd('www/mne2.ru/catalog')
            def read(p):
                b=io.BytesIO();ftp.retrbinary('RETR '+p,b.write);return b.getvalue()
            old=read('index.html');new=patch(old.decode(),read('../index.html').decode()).encode()
            if old!=new:
                tmp='index.html.selection-next';ftp.storbinary('STOR '+tmp,io.BytesIO(new));assert read(tmp)==new and read('index.html')==old;ftp.rename(tmp,'index.html')
            assert read('index.html')==new
