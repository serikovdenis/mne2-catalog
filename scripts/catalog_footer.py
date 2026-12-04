"""Keep the shared storefront boundary when publishing a standalone catalog snapshot."""
import re

FOOTER = re.compile(r'<footer\b[^>]*>.*?</footer>', re.I | re.S)
OLD_GUARD = re.compile(r'<script id="product-footer-scroll-limit">.*?</script>\s*', re.S)
ASSETS = (
    ('/footer-edge.css', '<link rel="stylesheet" href="/footer-edge.css?v=1">'),
    ('/footer-edge.js', '<script defer src="/footer-edge.js?v=1"></script>'),
)


def with_footer_edge(html):
    html = OLD_GUARD.sub('', html)

    def add_assets(match):
        footer = match[0]
        missing = ''.join(tag for path, tag in ASSETS if path not in footer)
        return footer[:-len('</footer>')] + missing + '</footer>'

    html, count = FOOTER.subn(add_assets, html)
    if count != 1:
        raise ValueError(f'Expected one catalog footer, found {count}')
    return html
