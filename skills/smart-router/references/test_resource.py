import unittest
from dataclasses import replace
from resource import *
from router import Task

def observation(**changes):
    return replace(Observation("visible_characters",100,"characters","task1","matched run","local","a",True,True),**changes)

def sample(**changes):
    return replace(Benchmark("task1","input1",("correct","complete"),"Instant label","instant",(True,True),"a",True,True),**changes)

class MonitorTests(unittest.TestCase):
    def test_difference(self):
        r=compare_usage(observation(),observation(value=75,evidence="b"))
        self.assertEqual((r["delta"],r["percent"]),(25,25))
        self.assertIsNone(r["account_savings"])
    def test_mismatch(self):
        for k,v in [("scope","another"),("period","other"),("source","remote"),("metric","visible_words"),("unit","tokens")]:
            with self.subTest(k=k):
                self.assertIsNone(compare_usage(observation(),observation(**{k:v},evidence="b"))["delta"])
    def test_unverified(self):
        for k,v in [("authorized",False),("observed",False),("evidence",""),("value",-1),("value",float("nan")),("value",float("inf")),("value",True)]:
            with self.subTest(k=k):
                self.assertEqual(compare_usage(observation(),observation(**{k:v}))["status"],"unverified")
    def test_zero(self):
        self.assertIsNone(compare_usage(observation(value=0),observation(value=5,evidence="b"))["percent"])
    def test_increase(self):
        self.assertEqual(compare_usage(observation(),observation(value=120,evidence="b"))["delta"],-20)
    def test_duplicate(self):
        self.assertEqual(compare_usage(observation(),observation())["status"],"same_observation")
    def test_monitor_empty(self):
        self.assertEqual(monitor()["extra_calls"],0)
        self.assertIsNone(monitor()["hidden_usage"])
    def test_monitor_filters(self):
        self.assertEqual(monitor([observation(),observation(authorized=False)])["observations"],(observation(),))

class AdaptiveTests(unittest.TestCase):
    def test_exact_duplicates(self):
        b=PromptBlock("abc",dedup_safe=True)
        r=adaptive_context([b,b],3)
        self.assertEqual(r["optimized_text"],"abc")
        self.assertEqual(r["status"],"fits")
    def test_essential_over_budget(self):
        r=adaptive_context([PromptBlock("critical")],2)
        self.assertEqual(r["optimized_text"],"critical")
        self.assertEqual(r["status"],"review_required")
        self.assertEqual(r["excess_chars"],6)
    def test_uncertain_kept(self):
        b=PromptBlock("uncertain",essential=False,verified_irrelevant=True,uncertain=True,dedup_safe=True)
        self.assertEqual(len(adaptive_context([b,b],1)["retained"]),2)
    def test_irrelevant_removed(self):
        r=adaptive_context([PromptBlock("must"),PromptBlock("noise",essential=False,verified_irrelevant=True)],4)
        self.assertEqual(r["optimized_text"],"must")
    def test_different_sources(self):
        a=PromptBlock("same",source="a",dedup_safe=True)
        b=replace(a,source="b")
        self.assertEqual(len(adaptive_context([a,b],5)["retained"]),2)
    def test_zero_budget(self):
        self.assertEqual(adaptive_context([],0)["status"],"fits")
    def test_invalid_budget(self):
        for b in (-1,True,1.5):
            with self.assertRaises(ValueError): adaptive_context([],b)
    def test_no_tokens(self):
        self.assertIsNone(adaptive_context([PromptBlock("тест")],5)["token_count"])

class BenchmarkTests(unittest.TestCase):
    def alt(self,**changes):
        return sample(**{"mode":"high","model_label":"High label","evidence":"b",**changes})
    def test_instant_preferred(self):
        self.assertEqual(benchmark_pair(sample(),self.alt())["recommended"],"Instant label")
    def test_quality_first(self):
        self.assertEqual(benchmark_pair(sample(passed=(True,False)),self.alt())["recommended"],"High label")
    def test_no_pass(self):
        self.assertEqual(benchmark_pair(sample(passed=(False,True)),self.alt(passed=(False,False)))["status"],"neither_passed")
    def test_different_input(self):
        self.assertEqual(benchmark_pair(sample(),self.alt(revision="input2"))["status"],"not_comparable")
    def test_different_criteria(self):
        self.assertEqual(benchmark_pair(sample(),self.alt(criteria=("correct","speed")))["status"],"not_comparable")
    def test_unobserved(self):
        self.assertEqual(benchmark_pair(sample(),self.alt(observed=False))["status"],"unverified")
    def test_unauthorized(self):
        self.assertEqual(benchmark_pair(sample(),self.alt(authorized=False))["status"],"unverified")
    def test_no_criteria(self):
        self.assertFalse(valid_benchmark(sample(criteria=(),passed=())))
    def test_invalid_pass(self):
        self.assertFalse(valid_benchmark(sample(passed=(True,1))))
    def test_same_option(self):
        self.assertEqual(benchmark_pair(sample(),sample(evidence="b"))["status"],"same_option")
    def test_same_effort_tie(self):
        self.assertEqual(benchmark_pair(sample(),self.alt(mode="instant"))["status"],"tie")
    def test_same_effort_measurement(self):
        a=sample(measurement=observation())
        b=self.alt(mode="instant",measurement=observation(value=50,evidence="b"))
        self.assertEqual(benchmark_pair(a,b)["recommended"],"High label")
    def test_unrelated_measurement(self):
        a=sample(measurement=observation(scope="other"))
        b=self.alt(mode="instant",measurement=observation(scope="other",value=50,evidence="b"))
        self.assertEqual(benchmark_pair(a,b)["status"],"tie")
    def test_no_switch(self):
        self.assertFalse(benchmark_pair(sample(),self.alt())["actual_host_switch"])

class SilentProfilesTests(unittest.TestCase):
    def test_simple_silent(self):
        r=silent_route(HostState(),Turn(Task()))
        self.assertEqual(r["recommended"],"instant")
        self.assertFalse(r["show_routing_report"])
        self.assertEqual(r["extra_calls"],0)
    def test_audit(self):
        self.assertTrue(silent_route(HostState(),Turn(Task(),audit_requested=True))["show_routing_report"])
    def test_opt_out(self):
        self.assertFalse(silent_route(HostState(),Turn(Task(),opt_out=True),actual_blocker=True)["show_routing_report"])
    def test_idle(self):
        self.assertEqual(silent_route(HostState(),Turn())["profile_checks"],())
    def test_actual_blocker(self):
        self.assertTrue(silent_route(HostState(),Turn(Task()),actual_blocker=True)["show_routing_report"])
    def test_downgrade(self):
        r=silent_route(HostState(instant_available=True),Turn(Task(current_mode="high")))
        self.assertTrue(r["return_to_instant_advice"])
        self.assertFalse(r["actual_host_switch"])
    def test_unknown_actual(self):
        self.assertFalse(silent_route(HostState(),Turn(Task()))["return_to_instant_advice"])
    def test_profile_quality(self):
        self.assertEqual(silent_route(HostState(),Turn(Task(),profile="quality"),profile="project")["verification"],"expanded")
    def test_profiles(self):
        for name in PROFILES:
            self.assertFalse(project_profile(name)["persisted"])
    def test_unknown_profile(self):
        with self.assertRaises(ValueError): project_profile("other")
    def test_invalid_strategy(self):
        with self.assertRaises(ValueError): project_profile("general","other")
    def test_risk_floor(self):
        self.assertEqual(silent_route(HostState(),Turn(Task(risk="high")),profile="project")["recommended"],"medium")
    def test_checkpoint_mismatch(self):
        c=ProjectCheckpoint("a","1","objective")
        self.assertEqual(resume_profile(c,"b","1",True)["status"],"identity_mismatch")
    def test_checkpoint_ready(self):
        c=ProjectCheckpoint("a","1","objective",open_tasks=("test",))
        self.assertEqual(resume_profile(c,"a","1",True)["next_action"],"test")

class RecoveryTests(unittest.TestCase):
    def test_rejection(self):
        self.assertEqual(recovery(last_result="http_rejection",read_only=True,attempts=1,retry_justified=True),"stop_and_report")
    def test_retry_once(self):
        self.assertEqual(recovery(last_result="transient_failure",read_only=True,attempts=1,retry_justified=True),"retry_same_read_once")
    def test_no_second_retry(self):
        self.assertEqual(recovery(last_result="transient_failure",read_only=True,attempts=2,retry_justified=True),"stop_and_review")
    def test_no_write_retry(self):
        for result in ("transient_failure","permanent_failure","ambiguous"):
            self.assertEqual(recovery(last_result=result,read_only=False,attempts=1,retry_justified=True),"verify_actual_state")
    def test_verified_write(self):
        self.assertEqual(recovery(last_result="success",read_only=False,attempts=1,verified_state=True),"resume_next_step")
    def test_wait(self):
        self.assertEqual(recovery(last_result="in_flight",read_only=True,attempts=1),"wait_or_review")
    def test_inconsistent(self):
        self.assertEqual(recovery(last_result="not_started",read_only=True,attempts=1),"review_inconsistent_state")
    def test_invalid(self):
        with self.assertRaises(ValueError): recovery(last_result="unknown",read_only=True,attempts=1)

class CoordinatorTests(unittest.TestCase):
    def choose(self,**changes):
        return coordinate(**{"goal":"read","available":{"uwa","browser","search"},"authorization_confirmed":True,
            "url":"https://example.com/","public_verified":True,**changes})
    def test_uwa(self):
        r=self.choose()
        self.assertEqual(r["route"],"uwa")
        self.assertFalse(r["executed"])
    def test_unavailable(self):
        self.assertIsNone(self.choose(available=set())["route"])
    def test_rejection(self):
        self.assertIsNone(self.choose(prior_result="http_rejection",cached_verified=True)["route"])
    def test_web_rejection(self):
        self.assertIsNone(self.choose(http_rejection=True,cached_verified=True)["route"])
    def test_authorization(self):
        self.assertEqual(self.choose(authorization_confirmed=False)["status"],"authorization_required")
    def test_explicit(self):
        self.assertEqual(self.choose(explicit="browser")["route"],"browser")
    def test_unsupported_explicit(self):
        self.assertIsNone(self.choose(explicit="search")["route"])
    def test_js(self):
        self.assertEqual(self.choose(needs_js=True,cached_verified=True)["route"],"browser")
    def test_login(self):
        self.assertIsNone(self.choose(requires_login=True,cached_verified=True)["route"])
    def test_cache(self):
        self.assertEqual(self.choose(cached_verified=True)["route"],"reuse")
    def test_fresh(self):
        self.assertEqual(self.choose(cached_verified=True,fresh_required=True)["route"],"uwa")
    def test_ambiguous(self):
        self.assertEqual(self.choose(prior_result="ambiguous")["status"],"review_recovery_first")
    def test_action_completed(self):
        self.assertIsNone(self.choose(goal="action",prior_result="success",action_authorized=True)["route"])
    def test_action_auth(self):
        self.assertIsNone(self.choose(goal="action")["route"])
    def test_code(self):
        self.assertEqual(coordinate(goal="code_files",available={"executor"},authorization_confirmed=True)["route"],"executor")
    def test_no_wrong_tool(self):
        self.assertIsNone(coordinate(goal="private",available={"browser"},authorization_confirmed=True)["route"])
    def test_no_extra_call(self):
        self.assertEqual(self.choose()["extra_calls"],0)

if __name__=="__main__":
    unittest.main()
