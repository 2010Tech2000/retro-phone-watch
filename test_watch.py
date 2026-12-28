import unittest
from unittest.mock import patch
import watch

class WatchTests(unittest.TestCase):
    def test_listing_price_is_not_buyer_total(self):
        html = '<img data-testid="product-item-id-123--image--img" alt="Nokia 5200, būklė: Gera, 5.03 €, 5.98 €"><a href="/items/123-nokia?referrer=catalog">'
        item = watch.parse(html)[0]
        self.assertEqual(item['price'], 5.03)
        self.assertEqual(item['url'], 'https://www.vinted.lt/items/123-nokia')
        self.assertEqual(item['title'], 'Nokia 5200')

    def test_challenge_is_not_empty_success(self):
        with self.assertRaises(RuntimeError):
            watch.parse('<html>Verify you are human</html>')

    def test_price_boundary_and_accessories(self):
        config = {'price_max': 35, 'exclude_title': ['etui']}
        self.assertTrue(watch.eligible({'price': 35, 'title': 'Nokia'}, config))
        self.assertFalse(watch.eligible({'price': 35.01, 'title': 'Nokia'}, config))
        self.assertFalse(watch.eligible({'price': 3, 'title': 'ETUI Nokia'}, config))

    def test_delivery_error_does_not_expose_webhook(self):
        secret = 'https://discord.com/api/webhooks/123/private-token'
        with patch('watch.urlopen', side_effect=Exception(secret)):
            with self.assertRaises(RuntimeError) as raised:
                watch.send(secret, [])
        self.assertNotIn('private-token', str(raised.exception))

if __name__ == '__main__':
    unittest.main()
