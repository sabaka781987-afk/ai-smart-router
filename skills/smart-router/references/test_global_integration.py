import unittest
from global_integration import prepare_append, verify_readback, Merge

RULE = "AI Smart Router — Instant First. Apply only when useful."


class IntegrationTests(unittest.TestCase):
    def setUp(self):
        self.old = "Existing user text.\n  Trailing space "
        self.intent = prepare_append(self.old, RULE, authorized=True)

    def test_append_exact(self):
        self.assertEqual(self.intent.text, self.old + "\n\n" + RULE)
        self.assertTrue(self.intent.added)

    def test_empty_original(self):
        self.assertEqual(prepare_append("", RULE, authorized=True).text, RULE)

    def test_no_consent(self):
        self.assertEqual(prepare_append(self.old, RULE).status, "authorization_required")

    def test_truthy_not_consent(self):
        self.assertFalse(prepare_append(self.old, RULE, authorized=1).added)

    def test_duplicate(self):
        self.assertEqual(prepare_append(self.intent.text, RULE, authorized=True).status, "already_present")

    def test_conflict(self):
        self.assertEqual(prepare_append("Earlier Instant First rule", RULE, authorized=True).status,
                         "existing_strategy_review")

    def test_invalid_rule(self):
        self.assertEqual(prepare_append(self.old, " ", authorized=True).status, "invalid_instruction")

    def test_limit(self):
        self.assertEqual(prepare_append(self.old, RULE, authorized=True,max_chars=10).text,self.old)

    def test_exact_limit(self):
        self.assertTrue(prepare_append(self.old,RULE,authorized=True,max_chars=len(self.intent.text)).added)

    def test_invalid_limit(self):
        for size in (0, -1, True, 2.5):
            with self.subTest(size=size), self.assertRaises(ValueError):
                prepare_append(self.old,RULE,authorized=True,max_chars=size)

    def test_input_types(self):
        with self.assertRaises(ValueError):
            prepare_append(None,RULE,authorized=True)

    def verify(self, text, **kw):
        opts=dict(authorized=True,reopened=True,same_account=True)
        opts.update(kw)
        return verify_readback(self.old,self.intent,text,**opts)

    def test_exact_readback(self):
        r=self.verify(self.intent.text)
        self.assertTrue(r["readback_verified"])
        self.assertTrue(r["original_preserved"])
        self.assertIsNone(r["implicit_activation"])
        self.assertIsNone(r["actual_host_switch"])
        self.assertIsNone(r["account_savings"])

    def test_truncated_readback(self):
        self.assertFalse(self.verify(self.intent.text[:-1])["readback_verified"])

    def test_changed_original(self):
        self.assertFalse(self.verify(self.intent.text.replace("Existing","Edited"))["readback_verified"])

    def test_no_reopen(self):
        self.assertFalse(self.verify(self.intent.text,reopened=False)["readback_verified"])

    def test_wrong_account(self):
        self.assertFalse(self.verify(self.intent.text,same_account=False)["readback_verified"])

    def test_unauthorized(self):
        self.assertFalse(self.verify(self.intent.text,authorized=False)["readback_verified"])

    def test_malformed_intent(self):
        self.assertFalse(verify_readback(self.old,Merge("ready_for_manual_save",RULE,True),RULE,
                         authorized=True,reopened=True,same_account=True)["readback_verified"])


if __name__ == "__main__":
    unittest.main()
