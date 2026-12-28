import unittest
import smart
import json
import os
import tempfile
from pathlib import Path
from unittest.mock import patch
import watch

def item(title, price=5, ident='1'):
    return {'title': title, 'price': price, 'id': ident, 'url': 'https://www.vinted.lt/items/'+ident, 'details': title}

class SmartTests(unittest.TestCase):
    def test_modern_accessories_and_bundles(self):
        for title in ['Nokia 4.2', 'Samsung Galaxy S23', 'Etui Nokia N95',
                      'HTC Desire 21 Pro', 'Nokia 3310 2017', 'Nokia 8110 4G',
                      'Zestaw 9 starych telefonow Nokia', 'Motorola Razr 5G']:
            self.assertIsNone(smart.identify(item(title)), title)

    def test_collectible_models(self):
        for title in ['Nokia N95', 'Sony Ericsson W995', 'Samsung SGH-D900',
                      'Samsung Galaxy S3 mini', 'HTC HD2', 'Nokia Lumia 1020', 'Motorola V3']:
            self.assertIsNotNone(smart.identify(item(title)), title)

    def test_no_alert_just_for_being_under_35(self):
        candidate = smart.preselect(item('Nokia N95', 30))
        self.assertIsNone(smart.assess(candidate, 'Telefon sprawny', []))

    def test_description_exposes_defects(self):
        candidate = smart.preselect(item('Nokia 5200', 5.03))
        self.assertIsNone(smart.assess(candidate, 'Stara Nokia 5200 , nie ma ladowarki, mozna na czesci lub jako retro telefon', []))

    def test_cheap_repair_limit(self):
        self.assertIsNotNone(smart.assess(smart.preselect(item('HTC HD2', 2)), 'Nie dziala, do naprawy', []))
        self.assertIsNone(smart.assess(smart.preselect(item('HTC HD2', 4)), 'Nie dziala, do naprawy', []))
        self.assertIsNone(smart.assess(smart.preselect(item('Samsung SGH-E330', 2)), 'Sprawny, spuchnieta bateria', []))

    def test_comparables_exclude_self_wrong_model_and_parts(self):
        candidate = smart.preselect(item('Nokia N95', 12))
        others = [item('Nokia N95', p, str(n)) for n,p in enumerate([25,30,30,35],10)]
        others += [item('Nokia N95', 12), item('Nokia N95 na czesci', 1, '30'), item('Nokia N73', 100, '31')]
        result = smart.assess(candidate, 'Telefon sprawny', others)
        self.assertEqual(result['median_ask'], 30)
        self.assertEqual(result['comparison_count'], 4)
        self.assertIn('Asking prices do not establish resale', result['reason'])

    def test_unknown_condition_needs_larger_discount(self):
        others = [item('Nokia N95', 30, str(n)) for n in range(10,14)]
        self.assertIsNone(smart.assess(smart.preselect(item('Nokia N95', 18)), 'Telefon z szuflady', others))

    def test_uncertainty_is_not_positive_working_evidence(self):
        for desc in ['Nie wiem czy działa bo nie mam ładowarki. Stan nieznany.',
                     'Stan nieznany, nie mam do niego baterii więc nie wiem czy działa. Brak tylnej klapki. Możliwy simlock Orange.',
                     'Nežinau ar veikia']:
            self.assertIsNone(smart.assess(smart.preselect(item('Samsung SGH-C300', 3.43)), desc, []))

    def test_repair_never_outscores_working_collection(self):
        others = [item('HTC HD2', 30, str(n)) for n in range(10,14)]
        result = smart.assess(smart.preselect(item('HTC HD2', 2)), 'Nietestowany, stan nieznany', others)
        self.assertLess(result['score'], 60)

    def test_lithuanian_repair_and_swollen_battery(self):
        self.assertIsNone(smart.assess(smart.preselect(item('Nokia E51',8)), 'Įsijungia, išplyšusi įjungimo guma. Remontui arba atsarginėms dalims.', []))
        self.assertIsNone(smart.assess(smart.preselect(item('Nokia E51',2)), 'Įsijungia, išsipūtusi baterija', []))

    def test_metadata_description(self):
        self.assertEqual(smart.description('<meta name="description" content="Telefon działa &amp; ładowarka">'), 'Telefon działa & ładowarka')

    def test_delivery_failure_retries_without_marking_seen(self):
        catalogue = '<img data-testid="product-item-id-1--image--img" alt="Nokia N95, būklė: Gera, 5.00 €, 6.00 €"><a href="/items/1-nokia-n95">'
        def retrieve(url):
            if '/items/' in url:
                return '<meta name="description" content="Nokia N95. Telefon sprawny">'
            return catalogue
        config = {'queries':['Nokia'], 'price_max':35, 'exclude_title':[], 'max_alerts_per_run':3}
        previous = os.getcwd()
        with tempfile.TemporaryDirectory() as directory:
            try:
                os.chdir(directory)
                Path('data').mkdir()
                Path('data/state.json').write_text(json.dumps({'seen':[], 'pending':{'junk':item('Nokia 4.2')}}))
                with patch('watch.retrieve',side_effect=retrieve), patch('watch.time.sleep'), patch.dict(os.environ,{'DISCORD_WEBHOOK_URL':'configured'}), patch('watch.send',side_effect=RuntimeError('delivery failed')):
                    with self.assertRaises(RuntimeError):
                        watch.run(config)
                state = json.loads(Path('data/state.json').read_text())
                self.assertEqual(state['seen'], [])
                self.assertEqual(state['pending'], {})
                with patch('watch.retrieve',side_effect=retrieve), patch('watch.time.sleep'), patch.dict(os.environ,{'DISCORD_WEBHOOK_URL':'configured'}), patch('watch.send') as send:
                    watch.run(config)
                    self.assertEqual(send.call_count,1)
                self.assertEqual(json.loads(Path('data/state.json').read_text())['seen'],['1'])
            finally:
                os.chdir(previous)

if __name__ == '__main__':
    unittest.main()
