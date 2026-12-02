"""Publish the Moscow transit checkbox on the current catalog page."""
import ftplib
import io
import os
import ssl


def change(source, before, after, count=1):
    if source.count(before) != count:
        raise ValueError(f"Unexpected catalog markup at {before[:80]}")
    return source.replace(before, after)


def update(source):
    if 'id="f-transit"' in source:
        if 'function matchesMoscowAvailability(' not in source:
            raise ValueError("Incomplete transit filter")
        return source

    stock = '<label class="check stockFilter" hidden><input id="f-stock" type="checkbox" disabled> В наличии</label>'
    transit = '<label class="check stockFilter"><input id="f-transit" type="checkbox"> В пути в Москву</label>'
    source = change(source, stock, stock + '\n' + transit)
    source = change(source, "'f-stock','f-auto'", "'f-stock','f-transit','f-auto'", 2)
    source = change(source, "(!document.getElementById('f-stock').checked||p.stock_moscow===true)", "matchesMoscowAvailability(p)", 2)
    helpers = """function isInTransitToMoscow(p){return p.in_transit_moscow===true && !p.stock_moscow}
function matchesMoscowAvailability(p){
 const stock=document.getElementById('f-stock').checked;
 const transit=document.getElementById('f-transit').checked;
 return (!stock && !transit) || (stock && p.stock_moscow===true) || (transit && isInTransitToMoscow(p));
}
"""
    source = change(source, 'function arrivalBadge(p){return p.in_transit_moscow && !p.stock_moscow', helpers + 'function arrivalBadge(p){return isInTransitToMoscow(p)')
    old = """ document.querySelector('.hero h1').textContent=checked?'Товары в наличии в Москве':'Оборудование для термопереноса';
 document.title=checked?'В наличии в Москве — MNE2':'Каталог оборудования для термопереноса — MNE2';"""
    new = """ const transit=document.getElementById('f-transit').checked;
 const status=checked && transit?'в наличии в Москве и в пути в Москву':checked?'в наличии в Москве':transit?'в пути в Москву':'';
 document.querySelector('.hero h1').textContent=status?'Товары '+status:'Оборудование для термопереноса';
 document.title=status?status.charAt(0).toUpperCase()+status.slice(1)+' — MNE2':'Каталог оборудования для термопереноса — MNE2';"""
    return change(source, old, new)


def publish():
    with ftplib.FTP_TLS('p1057897.ftp.ihc.ru', timeout=60, context=ssl.create_default_context()) as ftp:
        ftp.login('p1057897_chatgpt', os.environ['FTP_PASSWORD'])
        ftp.prot_p()
        ftp.cwd('www/mne2.ru/catalog')

        def read(name):
            result = io.BytesIO()
            ftp.retrbinary('RETR ' + name, result.write)
            return result.getvalue()

        page = 'index.html'
        original = read(page)
        updated = update(original.decode()).encode()
        if updated == original:
            return
        staged = '.catalog-transit-' + os.environ['GITHUB_RUN_ID'] + '.tmp'
        ftp.storbinary('STOR ' + staged, io.BytesIO(updated))
        if read(staged) != updated or read(page) != original:
            ftp.delete(staged)
            raise RuntimeError('Catalog changed during upload')
        ftp.rename(staged, page)
        if read(page) != updated:
            raise RuntimeError('Published catalog differs from uploaded catalog')


if __name__ == '__main__':
    publish()
