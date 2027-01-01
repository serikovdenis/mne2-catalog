"""Offline regression tests; never use FTP or production credentials."""
import ftplib
import unittest
from catalog_browsing import order_categories
from catalog_popularity import refresh_with_retry, LogsRotated


class MaintenanceTests(unittest.TestCase):
    def test_hierarchy_untouched(self):
        page = """function siteCategoryMenu(){return ''; }
document.getElementById('categories').innerHTML=siteCategoryMenu();
function showCategories(){document.getElementById('categories').innerHTML=catalogCategoryGroups(c=>c.id);}
"""
        self.assertEqual(order_categories(page), page)
        with self.assertRaises(ValueError):
            order_categories("function siteCategoryMenu(){}")

    def test_legacy_renderer_still_groups(self):
        page = """<html><head></head><body><script>
function showCategories(){document.getElementById('categories').innerHTML=categories.map(c=>c.id).join('');}
function another(){document.getElementById('categories').innerHTML=categories.map(c=>c.id).join('');}
</script></body></html>"""
        result = order_categories(page)
        self.assertEqual(result.count("innerHTML=catalogCategoryGroups("), 2)
        self.assertEqual(order_categories(result), result)

    def test_retry_transient_only(self):
        for error in (TimeoutError(), EOFError(), ftplib.error_temp('421'), LogsRotated()):
            attempts, delays = [], []
            def refresh():
                attempts.append(True)
                if len(attempts) == 1: raise error
                return 'done'
            self.assertEqual(refresh_with_retry(refresh, delays.append), 'done')
            self.assertEqual((len(attempts), delays), (2, [5]))
        for error in (ValueError('bad data'), ftplib.error_perm('530')):
            attempts = []
            def refresh():
                attempts.append(True)
                raise error
            with self.assertRaises(type(error)):
                refresh_with_retry(refresh, lambda _: None)
            self.assertEqual(len(attempts), 1)


if __name__ == '__main__':
    unittest.main()
