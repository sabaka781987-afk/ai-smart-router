import unittest
from adaptive import *
class AdaptiveTests(unittest.TestCase):
    def test_delta(self):
        a=Record('a','1','x'); b=Record('b','1','y'); c=Record('a','2','z')
        self.assertEqual(context_delta([a,b],[c],same_scope=True,complete=True),{'full':False,'records':[c],'removed':['b']})
    def test_scope(self):
        a=Record('a','1','x'); self.assertTrue(context_delta([a],[a],complete=True)['full'])
    def test_partial(self):
        self.assertEqual(context_delta([Record('a','1','x')],[],same_scope=True)['removed'],[])
    def test_duplicate(self):
        a=Record('a','1','x')
        with self.assertRaises(ValueError): context_delta([a,a],[],same_scope=True,complete=True)
    def test_budget(self): self.assertEqual(budget(4,8,6)['optional_allowed'],2)
    def test_required(self): self.assertTrue(budget(8,2,6)['over_budget'])
    def test_negative(self):
        with self.assertRaises(ValueError): budget(-1,2,3)
    def test_progressive(self): self.assertEqual(progressive(Task())['recommended'],'instant')
    def test_failure(self): self.assertEqual(progressive(Task(),verified_failure=True)['recommended'],'medium')
    def test_no_switch(self): self.assertFalse(progressive(Task())['actual_host_switch'])
    def test_observed(self): self.assertEqual(prefer_observed([dict(case='a',verified=True,passed=True,mode='instant')]),'instant')
    def test_unknown(self): self.assertIsNone(prefer_observed([dict(case='a',passed=True,mode='instant')]))
    def test_mismatch(self): self.assertIsNone(prefer_observed([dict(case=c,verified=True,passed=True,mode='instant') for c in ('a','b')]))
