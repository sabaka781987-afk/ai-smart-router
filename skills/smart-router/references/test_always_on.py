import unittest
from dataclasses import replace
from pathlib import Path
from always_on import HostState, Turn, assess_activation, assess_turn
from router import Task
from optimizer import ModelOption

H=HostState(plugin_enabled=True,implicit_allowed=True,global_instructions_enabled=True,instant_available=True)
S=Turn(task=Task())
class ActivationTests(unittest.TestCase):
    def test_idle(self): self.assertEqual(assess_turn(H,Turn())["policy"],"idle")
    def test_idle_no_background(self): self.assertEqual(assess_turn(H,Turn())["background_jobs"],0)
    def test_opt_out(self): self.assertEqual(assess_activation(H,replace(S,opt_out=True))["skill_activation"],"do_not_invoke")
    def test_opt_out_dont_route(self): self.assertNotIn("recommended",assess_turn(H,replace(S,opt_out=True)))
    def test_simple_skip(self): self.assertEqual(assess_activation(H,S)["skill_activation"],"skip_extra_load")
    def test_simple_global(self): self.assertEqual(assess_activation(H,S)["policy"],"global_guidance")
    def test_loaded(self): self.assertEqual(assess_activation(replace(H,skill_loaded=True),S)["policy"],"skill")
    def test_loaded_disabled_conflict(self): self.assertEqual(assess_activation(replace(H,skill_loaded=True,plugin_enabled=False),S)["skill_activation"],"unavailable")
    def test_unknown_not_loaded(self): self.assertEqual(assess_activation(HostState(),S)["skill_activation"],"unknown")
    def test_unknown_not_global(self): self.assertEqual(assess_activation(HostState(),S)["policy"],"advisory_only")
    def test_complex_eligible(self): self.assertEqual(assess_activation(H,Turn(Task(complexity="complex")))["skill_activation"],"eligible_implicit")
    def test_complex_not_observed_active(self): self.assertEqual(assess_activation(H,Turn(Task(complexity="complex")))["policy"],"global_guidance")
    def test_project_eligible(self): self.assertEqual(assess_activation(H,replace(S,project_work=True))["skill_activation"],"eligible_implicit")
    def test_prompt_optimization_eligible(self): self.assertEqual(assess_activation(H,replace(S,needs_optimization=True))["skill_activation"],"eligible_implicit")
    def test_repeat_tool_work(self): self.assertEqual(assess_activation(H,replace(S,repeated_tool_work=True))["skill_activation"],"eligible_implicit")
    def test_audit_eligible(self): self.assertEqual(assess_activation(H,replace(S,audit_requested=True))["skill_activation"],"eligible_implicit")
    def test_risk_eligible(self): self.assertEqual(assess_activation(H,Turn(Task(risk="high")))["skill_activation"],"eligible_implicit")
    def test_tool_eligible(self): self.assertEqual(assess_activation(H,Turn(Task(tool_floor="medium")))["skill_activation"],"eligible_implicit")
    def test_implicit_off(self): self.assertEqual(assess_activation(replace(H,implicit_allowed=False),Turn(Task(complexity="complex")))["skill_activation"],"unknown")
    def test_explicit_eligible(self): self.assertEqual(assess_activation(H,replace(S,explicit_router_request=True))["skill_activation"],"eligible_explicit")
    def test_no_extra_calls(self): 
        self.assertEqual(assess_turn(H,Turn(Task(complexity="complex")))["extra_calls"],0)
        self.assertEqual(assess_turn(H,S)["extra_calls"],0)

class TurnTests(unittest.TestCase):
    def test_instant(self): self.assertEqual(assess_turn(H,S)["recommended"],"instant")
    def test_silent_simple(self): self.assertFalse(assess_turn(H,S)["show_routing_report"])
    def test_default_economy(self): self.assertEqual(assess_turn(H,S)["profile"],"economy")
    def test_quality_verification(self): self.assertEqual(assess_turn(H,replace(S,profile="quality"))["verification"],"expanded")
    def test_quality_no_fake_escalation(self): self.assertEqual(assess_turn(H,replace(S,profile="quality"))["recommended"],"instant")
    def test_risk_not_downgraded(self): self.assertEqual(assess_turn(H,Turn(Task(risk="high")))["recommended"],"medium")
    def test_complex_high(self): self.assertEqual(assess_turn(H,Turn(Task(complexity="complex")))["recommended"],"high")
    def test_downgrade_known_mode(self):
        r=assess_turn(H,Turn(Task(current_mode="high")))
        self.assertTrue(r["return_to_instant_advice"]); self.assertTrue(r["show_routing_report"])
    def test_no_downgrade_pending(self): self.assertFalse(assess_turn(H,Turn(Task(current_mode="high",elevated_pending=True)))["return_to_instant_advice"])
    def test_no_downgrade_unavailable(self): self.assertFalse(assess_turn(replace(H,instant_available=False),Turn(Task(current_mode="high")))["return_to_instant_advice"])
    def test_unknown_actual_never_claim(self):
        r=assess_turn(H,Turn(Task(complexity="complex",work_complete=True,next_simple=True)))
        self.assertIsNone(r["actual_mode"]); self.assertFalse(r["return_to_instant_advice"])
    def test_never_host_switch(self): self.assertFalse(assess_turn(H,Turn(Task(current_mode="high")))["actual_host_switch"])
    def test_account_savings_unknown(self): self.assertIsNone(assess_turn(H,S)["account_savings"])
    def test_explicit_high_preserved(self): self.assertEqual(assess_turn(H,Turn(Task(requested_mode="high")))["recommended"],"high")
    def test_explicit_report(self): self.assertTrue(assess_turn(H,replace(S,explicit_router_request=True))["show_routing_report"])
    def test_audit_report(self): self.assertTrue(assess_turn(H,replace(S,audit_requested=True))["show_routing_report"])
    def test_observed_mode_not_inferred(self): self.assertIsNone(assess_turn(H,Turn(Task(complexity="complex")))["actual_mode"])
    def test_three_turns(self):
        results=[assess_turn(H,t) for t in (S,Turn(Task(complexity="complex")),Turn(Task(current_mode="high")))]
        self.assertEqual([r["recommended"] for r in results],["instant","high","instant"])
        self.assertTrue(results[-1]["return_to_instant_advice"])
        self.assertTrue(all(not r["actual_host_switch"] for r in results))
    def test_available_label(self): self.assertEqual(assess_turn(H,S,[ModelOption("Verified label","instant")])["available_label"],"Verified label")
    def test_no_label_when_unknown(self): self.assertIsNone(assess_turn(H,S)["available_label"])
    def test_known_unavailable_instant_not_selected(self):
        r=assess_turn(replace(H,instant_available=False),S,[ModelOption("Instant","instant"),ModelOption("Medium","medium")])
        self.assertEqual(r["available_label"],"Medium")
        self.assertEqual(r["recommended"],"medium")
    def test_no_option_after_availability_filter(self):
        r=assess_turn(replace(H,instant_available=False),S,[ModelOption("Instant","instant")])
        self.assertIsNone(r["available_label"])
        self.assertEqual(r["availability"],"no_suitable_option")
    def test_unavailable_instant_without_list(self):
        r=assess_turn(replace(H,instant_available=False),S)
        self.assertEqual(r["availability"],"instant_unavailable")
        self.assertTrue(r["show_routing_report"])
    def test_bad_profile(self):
        with self.assertRaises(ValueError): assess_turn(H,replace(S,profile="made_up"))
    def test_global_text_budget(self):
        s=(Path(__file__).parent/"global-instructions.ru.txt").read_text().strip()
        self.assertLessEqual(len(s),1500)
        self.assertIn("Instant First",s)
        self.assertTrue("без подтверждения" in s or "не имитируй переключение" in s)
