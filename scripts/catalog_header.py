"""Use the homepage's published header assets in the catalog."""
import re

HEADER_STYLE = re.compile(r'(<style id="catalog-header-styles">)(.*?)(</style>)', re.S)
OLD_SCRIPT = re.compile(r'<script id="catalog-header-behavior">.*?</script>', re.S)
ASSET_NAME = r'mobile-header-fix(?:-[0-9a-f]{12})?'
ASSETS = [('css', 'href'), ('js', 'src')]


def sync_header(catalog, homepage):
    for ext, attr in ASSETS:
        asset = re.compile(r'\b' + attr + r'="/?(' + ASSET_NAME + r'\.' + ext + r'(?:\?[^"]*)?)"')
        names = asset.findall(homepage)
        if len(names) != 1:
            raise ValueError(f'Expected one shared header {ext} on the homepage')
        name = names[0]
        marker = f'catalog-shared-header-{ext}'
        tag = (f'<link id="{marker}" rel="stylesheet" href="/{name}">' if ext == 'css'
               else f'<script id="{marker}" defer src="/{name}"></script>')
        if f'id="{marker}"' in catalog:
            existing = re.compile(r'<link id="' + marker + r'"[^>]*>' if ext == 'css'
                                  else r'<script id="' + marker + r'"[^>]*></script>')
            catalog, n = existing.subn(lambda _: tag, catalog)
        elif ext == 'css':
            def replace(match):
                # The shared mobile stylesheet now owns both states of the header.
                base = re.sub(r'[^{}]*(?:mobile-scrolled|catalog-scrolled)[^{}]*\{[^{}]*\}', '', match[2])
                base = re.sub(r'@media[^{}]*\{\s*\}', '', base)
                return match[1] + base + match[3] + '\n' + tag
            catalog, n = HEADER_STYLE.subn(replace, catalog)
        else:
            catalog, n = OLD_SCRIPT.subn(lambda _: tag, catalog)
        if n != 1:
            raise ValueError(f'Expected one catalog header {ext} reference')
    return catalog
