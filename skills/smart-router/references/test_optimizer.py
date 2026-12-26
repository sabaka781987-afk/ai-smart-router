import unittest
from optimizer import (ModelOption, PromptBlock, choose_available, optimize_blocks,
                       count_text, evaluate_sequence)
from router import Task

OPTIONS = [ModelOption("Visible Instant", "instant", frozenset({"text","search"})),
           ModelOption("Visible Medium", "medium", frozenset({"text","search","files"})),
           ModelOption("Visible High", "high", frozenset({"text","search","files","code"}))]

class OptimizerTests(unittest.TestCase):
    def test_instant(self): self.assertEqual(choose_available(Task(),OPTIONS)["available_label"],"Visible Instant")
    def test_medium(self): self.assertEqual(choose_available(Task(complexity="multi"),OPTIONS)["available_mode"],"medium")
    def test_high(self): self.assertEqual(choose_available(Task(complexity="complex"),OPTIONS)["available_mode"],"high")
    def test_required_capability(self): self.assertEqual(choose_available(Task(),OPTIONS,{"files"})["available_mode"],"medium")
    def test_capability_updates_recommendation(self):
        r=choose_available(Task(current_mode="high"),OPTIONS,{"files"})
        self.assertEqual(r["recommended"],"medium")
        self.assertFalse(r["return_to_instant_advice"])
    def test_no_instant_available_no_return_advice(self):
        r=choose_available(Task(current_mode="high"),OPTIONS[1:])
        self.assertFalse(r["return_to_instant_advice"])
    def test_capability_explicit_preference_conflict(self):
        self.assertTrue(choose_available(Task(requested_mode="instant"),OPTIONS,{"files"})["preference_conflict"])
    def test_capability_missing(self): self.assertEqual(choose_available(Task(),OPTIONS,{"vision"})["availability"],"no_suitable_option")
    def test_unknown_options(self): self.assertIsNone(choose_available(Task(),[])["available_label"])
    def test_unavailable_options(self):
        opts=[ModelOption("Disabled", "instant", available=False), OPTIONS[1]]
        self.assertEqual(choose_available(Task(),opts)["available_mode"],"medium")
    def test_no_fake_label(self): self.assertIsNone(choose_available(Task(complexity="complex"),OPTIONS[:1])["available_label"])
    def test_economy_respects_risk(self): self.assertEqual(choose_available(Task(risk="high"),OPTIONS,profile="economy")["recommended"],"medium")
    def test_quality_verification(self): self.assertEqual(choose_available(Task(),OPTIONS,profile="quality")["verification"],"expanded")
    def test_quality_no_unnecessary_escalation(self): self.assertEqual(choose_available(Task(),OPTIONS,profile="quality")["available_mode"],"instant")
    def test_bad_profile(self):
        with self.assertRaises(ValueError): choose_available(Task(),OPTIONS,profile="imagined")
    def test_invalid_option(self):
        with self.assertRaises(ValueError): choose_available(Task(),[ModelOption("fake","pro")])
    def test_duplicate_only_explicit(self):
        b=PromptBlock("Сохрани историю",dedup_safe=True)
        a=optimize_blocks([b,b])
        self.assertEqual(a["optimized_text"], b.text)
        self.assertGreater(a["characters_removed"],0)
    def test_duplicate_unspecified_preserved(self):
        b=PromptBlock("повтори дважды")
        self.assertEqual(len(optimize_blocks([b,b])["retained"]),2)
    def test_differing_sources(self):
        a=PromptBlock("1.2",source="repo",dedup_safe=True)
        b=PromptBlock("1.2",source="deployment",dedup_safe=True)
        self.assertEqual(len(optimize_blocks([a,b])["retained"]),2)
    def test_irrelevant(self):
        a=PromptBlock("noise",essential=False,verified_irrelevant=True)
        self.assertEqual(optimize_blocks([a])["optimized_text"],"")
    def test_uncertain_keep(self):
        a=PromptBlock("Possible contradiction",essential=False,verified_irrelevant=True,uncertain=True,dedup_safe=True)
        self.assertEqual(len(optimize_blocks([a,a])["retained"]),2)
    def test_essential_keep(self):
        a=PromptBlock("must preserve",verified_irrelevant=True)
        self.assertEqual(optimize_blocks([a])["optimized_text"],a.text)
    def test_order_and_text(self):
        a=PromptBlock("Version 7.41"); b=PromptBlock("PAPER only")
        self.assertEqual(optimize_blocks([a,b])["optimized_text"],a.text+"\n\n"+b.text)
    def test_empty(self): self.assertEqual(optimize_blocks([])["character_reduction_pct"],0)
    def test_unicode(self): self.assertEqual(count_text("Привет")["characters"],6)
    def test_unicode_bytes(self): self.assertEqual(count_text("Привет")["utf8_bytes"],12)
    def test_no_hidden_metrics(self):
        a=optimize_blocks([PromptBlock("test")])
        self.assertIsNone(a["token_count"]); self.assertIsNone(a["actual_account_savings"])
    def test_sequence_simple_complex_simple(self):
        r=evaluate_sequence([Task(),Task(complexity="complex"),Task(current_mode="high")],OPTIONS)
        self.assertEqual([x["available_mode"] for x in r],["instant","high","instant"])
        self.assertTrue(r[2]["return_to_instant_advice"])
        self.assertFalse(any(x["actual_host_switch"] for x in r))
    def test_recommendation_not_actual_mode(self):
        r=evaluate_sequence([Task(complexity="complex"),Task()],OPTIONS)
        self.assertFalse(r[1]["return_to_instant_advice"])
    def test_pending_continuation(self):
        r=evaluate_sequence([Task(complexity="complex"),Task(elevated_pending=True,current_mode="high")],OPTIONS)
        self.assertEqual(r[1]["available_mode"],"medium")
        self.assertFalse(r[1]["return_to_instant_advice"])
    def test_explicit_user_pref(self):
        self.assertEqual(choose_available(Task(requested_mode="high"),OPTIONS)["available_mode"],"high")

if __name__ == "__main__": unittest.main()
