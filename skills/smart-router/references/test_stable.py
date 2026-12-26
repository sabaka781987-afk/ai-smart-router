import unittest
from stable import *
from router import Task

class ProfileTests(unittest.TestCase):
    def test_known(self):
        for name in PROFILES:
            p=personal_profile(name,verified=True)
            self.assertEqual(p["profile"],name)
            self.assertIn("verify_revision",p["checks"])
    def test_unverified(self): self.assertEqual(personal_profile("sqlite-research")["profile"],"general")
    def test_numeric(self): self.assertEqual(personal_profile("1",verified=True)["profile"],"general")
    def test_explicit(self): self.assertEqual(personal_profile("client-development",verified=True,explicit="quality")["strategy"],"quality")
    def test_invalid(self):
        with self.assertRaises(ValueError): personal_profile("client-development",explicit="other")
    def test_paper(self):
        for n in ("sqlite-research","live-research"):
            self.assertIn("retain_paper_mode",personal_profile(n,verified=True)["checks"])
    def test_no_leak(self):
        self.assertNotIn("retain_paper_mode",personal_profile("client-development",verified=True)["checks"])
    def test_instant(self):
        r=personal_route(HostState(),Turn(Task()),identity="sqlite-research",identity_verified=True)
        self.assertEqual(r["recommended"],"instant"); self.assertFalse(r["actual_host_switch"])
    def test_risk(self):
        r=personal_route(HostState(),Turn(Task(risk="high")),identity="client-development",identity_verified=True)
        self.assertEqual(r["recommended"],"medium")
    def test_opt_out(self):
        self.assertEqual(personal_route(HostState(),Turn(Task(),opt_out=True),identity="client-development",identity_verified=True)["checks"],())
    def test_idle(self):
        self.assertEqual(personal_route(HostState(),Turn(),identity="client-development",identity_verified=True)["checks"],())
    def test_no_persistence(self): self.assertFalse(personal_route(HostState(),Turn(Task()))["persisted"])

class PickerTests(unittest.TestCase):
    def observed(self,**kw):
        return assess_picker(PickerObservation(**{"before":"Instant","after":"Medium","evidence":"visible picker","authorized":True,"observed":True,**kw}))
    def test_manual(self):
        r=self.observed(actor="manual"); self.assertTrue(r["picker_changed"]); self.assertEqual(r["observed_actor"],"manual"); self.assertFalse(r["plugin_switch_proven"])
    def test_no_change(self): self.assertFalse(self.observed(after="Instant")["picker_changed"])
    def test_unknown_actor(self): self.assertEqual(self.observed()["observed_actor"],"unknown")
    def test_no_model_inference(self): self.assertIsNone(self.observed()["executed_model"])
    def test_no_evidence(self): self.assertIsNone(self.observed(evidence="")["picker_changed"])
    def test_unauthorized(self): self.assertIsNone(self.observed(authorized=False)["picker_after"])
    def test_not_observed(self): self.assertIsNone(self.observed(observed=False)["picker_before"])
    def test_no_activation_from_picker(self): self.assertIsNone(self.observed(activation=True,activation_evidence="picker")["activation"])
    def test_activation_independent(self): self.assertTrue(self.observed(activation=True,activation_evidence="host trace",activation_source="independent_host_signal")["activation"])
    def test_activation_negative(self): self.assertIs(self.observed(activation=False,activation_evidence="host trace",activation_source="independent_host_signal")["activation"],False)
    def test_native(self): self.assertFalse(self.observed(actor="native")["plugin_switch_proven"])
    def test_no_savings(self): self.assertIsNone(self.observed()["account_savings"])

class GateTests(unittest.TestCase):
    def gate(self,**kw):
        return release_gate(**{"baseline_passed":True,"new_tests_passed":True,"integrity_verified":True,"implicit_preserved":True,**kw})
    def test_policy_gate(self): self.assertTrue(self.gate()["policy_ready"])
    def test_fail_gate(self):
        for n in ("baseline_passed","new_tests_passed","integrity_verified","implicit_preserved"):
            self.assertFalse(self.gate(**{n:False})["policy_ready"])
    def test_live_unknown(self): self.assertIsNone(self.gate()["live_activation"])
    def test_not_automation(self): self.assertFalse(self.gate(live_activation=True,manual_switch=True,auto_switch=True)["full_host_automation_verified"])
