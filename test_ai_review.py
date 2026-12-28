import unittest
from unittest.mock import patch
import ai_review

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

if __name__=='__main__':
    unittest.main()
