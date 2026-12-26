import unittest
from live import Turn, assess

class LiveTests(unittest.TestCase):
    def test_unknown(self):
        self.assertIsNone(assess([Turn('translation','Instant')])['rows'][0]['match'])
    def test_unsubstantiated(self):
        r=assess([Turn('translation','Instant','Instant',activation=True)])
        self.assertEqual(r['observed_modes'],0)
        self.assertEqual(r['confirmed_activations'],0)
    def test_sequence(self):
        r=assess([Turn(str(i),m,m,'picker screenshot') for i,m in enumerate(['Instant','High','Instant'])])
        self.assertEqual(r['observed_modes'],3)
        self.assertFalse(r['plugin_switch_proven'])
        self.assertIsNone(r['account_savings'])
    def test_mismatch(self):
        self.assertFalse(assess([Turn('simple','Instant','High','picker')])['rows'][0]['match'])
    def test_activation(self):
        self.assertEqual(assess([Turn('simple','Instant',activation=True,activation_evidence='host trace')])['confirmed_activations'],1)
    def test_negative_activation(self):
        self.assertIs(assess([Turn('simple','Instant',activation=False,activation_evidence='host trace')])['rows'][0]['activation'],False)
