import unittest
from unittest.mock import patch
import ai_review
import ai_watch
import json
import os
import tempfile
from pathlib import Path

class AIValidationTests(unittest.TestCase):
    def test_shortlist_must_use_real_ids(self):
        with patch('ai_review.infer',return_value=({'candidates':[{'id':'made-up','model_query':'Nokia N95'}]},1,{})):
            with self.assertRaises(ValueError):
                ai_review.shortlist([{'id':'1'}])

    def test_empty_shortlist_is_valid(self):
        with patch('ai_review.infer',return_value=({'candidates':[]},1,{})):
            self.assertEqual(ai_review.shortlist([{'id':'1'}])[0],[])

    def test_duplicate_reviews_rejected(self):
        record={'id':'1','decision':'pass','score':10,'reason':'Not useful','risks':[]}
        with patch('ai_review.infer',return_value=({'reviews':[record,record]},1,{})):
            with self.assertRaises(ValueError):
                ai_review.review([{'id':'1'},{'id':'2'}])

    def test_invalid_decision_and_score_rejected(self):
        for decision,score in [('buy now',90),('collection',101),('collection','95')]:
            record={'id':'1','decision':decision,'score':score,'reason':'Test','risks':[]}
            with patch('ai_review.infer',return_value=({'reviews':[record]},1,{})):
                with self.assertRaises(ValueError):
                    ai_review.review([{'id':'1'}])

    def test_valid_review(self):
        record={'id':'1','decision':'collection','score':85,'reason':'Working collector phone at a promising price.','risks':['Shipping extra']}
        with patch('ai_review.infer',return_value=({'reviews':[record]},1,{})):
            self.assertEqual(ai_review.review([{'id':'1'}])[0],[record])

    def test_numeric_price_guard_uses_actual_comparables(self):
        candidate = {'id':'1', 'price':30, 'comparable_asks':[
            {'price':10}, {'price':15}, {'price':20}]}
        record = {'id':'1','decision':'collection','score':95,
                  'reason':'Incorrectly claims discount','risks':[]}
        with patch('ai_review.infer',return_value=({'reviews':[record]},1,{})) as inference:
            result = ai_review.review([candidate])[0][0]
        self.assertEqual(inference.call_args.args[1][0]['median_ask'],15)
        self.assertEqual(result['decision'],'pass')
        self.assertEqual(result['score'],0)
        self.assertIn('exceeds',result['reason'])

    def test_model_cannot_override_repair_budget(self):
        candidate={'id':'1','title':'Siemens SX1','price':8,'url':'https://www.vinted.lt/items/1','details':'Siemens SX1'}
        choice=[{'id':'1','model_query':''}]
        record={'id':'1','decision':'collection','score':100,'reason':'Model says buy','risks':[]}
        previous=os.getcwd()
        with tempfile.TemporaryDirectory() as directory:
            try:
                os.chdir(directory)
                with patch('watch.retrieve',return_value='<meta name="description" content="Nie wiem czy dziala. Stan nieznany">'), patch('watch.parse',return_value=[candidate]), patch('ai_review.shortlist',return_value=(choice,1,{})), patch('ai_review.review',return_value=([record],1,{})), patch('ai_watch.time.sleep'), patch.dict(os.environ,{'DISCORD_WEBHOOK_URL':'configured'}), patch('watch.send') as send:
                    ai_watch.run({'queries':['Siemens'],'price_max':35,'max_alerts_per_run':3})
                    send.assert_not_called()
                self.assertEqual(json.loads(Path('data/state.json').read_text())['seen'],[])
            finally:
                os.chdir(previous)

if __name__=='__main__':
    unittest.main()
