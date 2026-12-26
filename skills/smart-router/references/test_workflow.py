import unittest
from dataclasses import replace
from workflow import (ReadKey, Evidence, EvidenceCache, CallKey, LoopGuard,
                      public_https_candidate, choose_web_route, WorkItem, plan_batches, ProjectCheckpoint, resume_plan)

K = ReadKey("session:project:auth","uwa","read","fp","v1")
E = Evidence(K,"observed-result",100,60,True,True,True)
def lookup(cache, key=K, now=120, age=50, **overrides):
    args=dict(read_only=True,permission_confirmed=True,result_still_accessible=True)
    args.update(overrides)
    return cache.get(key,now,age,**args)

class CacheTests(unittest.TestCase):
    def setUp(self):
        self.cache=EvidenceCache(2)
        assert self.cache.put(E,100)
    def test_valid(self): self.assertEqual(lookup(self.cache),"observed-result")
    def test_expired_ttl(self): self.assertIsNone(lookup(self.cache,now=160,age=100))
    def test_expired_max_age(self): self.assertIsNone(lookup(self.cache,age=20))
    def test_scope_mismatch(self): self.assertIsNone(lookup(self.cache,replace(K,scope="other")))
    def test_version_mismatch(self): self.assertIsNone(lookup(self.cache,replace(K,version="v2")))
    def test_params_mismatch(self): self.assertIsNone(lookup(self.cache,replace(K,fingerprint="other")))
    def test_provider_mismatch(self): self.assertIsNone(lookup(self.cache,replace(K,provider="other")))
    def test_fresh_requested(self): self.assertIsNone(lookup(self.cache,fresh_required=True))
    def test_no_permission(self): self.assertIsNone(lookup(self.cache,permission_confirmed=False))
    def test_inaccessible_result(self): self.assertIsNone(lookup(self.cache,result_still_accessible=False))
    def test_action_not_cached(self): self.assertIsNone(lookup(self.cache,read_only=False))
    def test_future_observation(self): self.assertIsNone(lookup(self.cache,now=99))
    def test_unknown_freshness(self): self.assertIsNone(lookup(self.cache,age=0))
    def test_unverified(self): self.assertFalse(self.cache.put(replace(E,verified=False),100))
    def test_incomplete(self): self.assertFalse(self.cache.put(replace(E,complete=False),100))
    def test_sensitive(self): self.assertFalse(self.cache.put(replace(E,shareable_in_scope=False),100))
    def test_write_evidence_rejected(self): self.assertFalse(self.cache.put(replace(E,read_only=False),100))
    def test_error(self): self.assertFalse(self.cache.put(replace(E,success=False),100))
    def test_expired_on_insert(self): self.assertFalse(self.cache.put(E,161))
    def test_older_does_not_replace(self): self.assertFalse(self.cache.put(replace(E,observed_at=90),100))
    def test_bounded_lru(self):
        b=replace(K,fingerprint="b"); c=replace(K,fingerprint="c")
        self.cache.put(replace(E,key=b),100); self.cache.put(replace(E,key=c),100)
        self.assertIsNone(lookup(self.cache)); self.assertEqual(lookup(self.cache,c),"observed-result")
    def test_invalidate_scope(self):
        self.assertEqual(self.cache.invalidate_scope(K.scope),1)
        self.assertIsNone(lookup(self.cache))

C=CallKey("s","intent","uwa","read","fp")
class LoopTests(unittest.TestCase):
    def setUp(self): self.guard=LoopGuard(2)
    def test_success_not_called_again(self):
        self.assertEqual(self.guard.begin(C),"call"); self.guard.finish(C,"success")
        self.assertEqual(self.guard.begin(C),"reuse_or_review")
    def test_in_flight(self):
        self.guard.begin(C); self.assertEqual(self.guard.begin(C),"in_flight")
    def test_transient_requires_justification(self):
        self.guard.begin(C); self.guard.finish(C,"transient_failure")
        self.assertEqual(self.guard.begin(C),"review_retry")
    def test_single_justified_retry(self):
        self.guard.begin(C); self.guard.finish(C,"transient_failure")
        self.assertEqual(self.guard.begin(C,retry_justified=True),"call")
        self.guard.finish(C,"transient_failure")
        self.assertEqual(self.guard.begin(C,retry_justified=True),"review_retry")
    def test_permanent_failure(self):
        self.guard.begin(C); self.guard.finish(C,"permanent_failure")
        self.assertEqual(self.guard.begin(C,retry_justified=True),"stop_and_report")
    def test_rejection_no_fallback(self):
        self.guard.begin(C); self.guard.finish(C,"http_rejection")
        self.assertEqual(self.guard.begin(replace(C,provider="browser")),"stop_and_report")
    def test_rejection_does_not_cross_scope(self):
        self.guard.begin(C); self.guard.finish(C,"http_rejection")
        self.assertEqual(self.guard.begin(replace(C,scope="different")),"call")
    def test_action_ambiguous_no_replay(self):
        w=replace(C,read_only=False)
        self.guard.begin(w); self.guard.finish(w,"ambiguous")
        self.assertEqual(self.guard.begin(w,retry_justified=True),"stop_and_report")
        self.assertEqual(self.guard.begin(replace(w,provider="other")),"stop_and_report")
    def test_ambiguous_read_no_automatic_repeat(self):
        self.guard.begin(C); self.guard.finish(C,"ambiguous")
        self.assertEqual(self.guard.begin(C,retry_justified=True),"review_retry")
    def test_action_inflight_alternative_blocked(self):
        w=replace(C,read_only=False)
        self.guard.begin(w)
        self.assertEqual(self.guard.begin(replace(w,provider="other")),"in_flight")
    def test_successful_action_alternative_blocked(self):
        w=replace(C,read_only=False)
        self.guard.begin(w); self.guard.finish(w,"success")
        self.assertEqual(self.guard.begin(replace(w,provider="other")),"stop_and_verify_action")
    def test_successful_action_no_duplicate(self):
        w=replace(C,read_only=False)
        self.guard.begin(w); self.guard.finish(w,"success")
        self.assertEqual(self.guard.begin(w),"reuse_or_review")
    def test_budget_review(self):
        for fp in ("1","2"):
            k=replace(C,fingerprint=fp); self.guard.begin(k); self.guard.finish(k,"success")
        self.assertEqual(self.guard.attempts("s","intent"),2)
        self.assertEqual(self.guard.begin(replace(C,fingerprint="3")),"review_budget")
        self.assertEqual(self.guard.begin(replace(C,fingerprint="3"),review_acknowledged=True),"call")
    def test_no_spurious_finish(self):
        with self.assertRaises(ValueError): self.guard.finish(C,"success")

A={"uwa","search","browser","connector","public_reader"}
U="https://example.com/"
def route(**kw):
    d=dict(goal="read",available=A,url=U,public_verified=True)
    d.update(kw); return choose_web_route(**d)
class WebTests(unittest.TestCase):
    def test_uwa_text(self): self.assertEqual(route()["operation"],"read_website")
    def test_uwa_format(self): self.assertEqual(route(fmt="tables")["format"],"tables")
    def test_discovery_search(self): self.assertEqual(route(goal="discover")["route"],"search")
    def test_private_connector(self): self.assertEqual(route(goal="private")["route"],"connector")
    def test_js_browser(self): self.assertEqual(route(needs_js=True)["route"],"browser")
    def test_login_browser(self): self.assertEqual(route(requires_login=True,access_authorized=True)["route"],"browser")
    def test_login_requires_auth(self): self.assertEqual(route(requires_login=True)["status"],"authorization_required")
    def test_action_authorization(self): self.assertEqual(route(goal="action")["status"],"authorization_required")
    def test_action_browser(self): self.assertEqual(route(goal="action",action_authorized=True)["route"],"browser")
    def test_http_rejection(self): self.assertEqual(route(http_rejection=True)["status"],"stop_and_report_rejection")
    def test_explicit_missing_no_fallback(self): self.assertIsNone(route(explicit="uwa",available={"browser"})["route"])
    def test_explicit_browser(self): self.assertEqual(route(explicit="browser")["route"],"browser")
    def test_no_uwa_public_other(self): self.assertEqual(route(available={"public_reader","browser"})["route"],"public_reader")
    def test_unverified_public(self): self.assertIsNone(route(public_verified=False)["route"])
    def test_insecure_url(self): self.assertFalse(public_https_candidate("http://example.com"))
    def test_private_ip(self): self.assertFalse(public_https_candidate("https://127.0.0.1"))
    def test_credential_url(self): self.assertFalse(public_https_candidate("https://a:b@example.com"))
    def test_local_suffix(self): self.assertFalse(public_https_candidate("https://HOST.LOCAL."))
    def test_local_domain(self): self.assertFalse(public_https_candidate("https://localhost"))
    def test_unknown_format(self):
        with self.assertRaises(ValueError): route(fmt="script")
    def test_https_candidate(self): self.assertTrue(public_https_candidate(U))

class BatchTests(unittest.TestCase):
    def test_shared_read(self):
        a=WorkItem("a","s","read","fp"); b=replace(a,id="b")
        self.assertEqual(plan_batches([a,b]),[[("a","b")]])
    def test_separate_scope(self):
        a=WorkItem("a","s","read","fp"); b=replace(a,id="b",scope="other")
        self.assertEqual(plan_batches([a,b]),[[("a",),("b",)]])
    def test_no_merge_writes(self):
        a=WorkItem("a","s","write","fp",read_only=False); b=replace(a,id="b")
        self.assertEqual(plan_batches([a,b]),[[("a",),("b",)]])
    def test_no_merge_independent_fresh(self):
        a=WorkItem("a","s","read","fp",batch_safe=False); b=replace(a,id="b")
        self.assertEqual(plan_batches([a,b]),[[("a",),("b",)]])
    def test_no_merge_across_action(self):
        a=WorkItem("a","s","read","fp"); b=WorkItem("b","s","write","mutation",read_only=False); c=replace(a,id="c")
        self.assertEqual(plan_batches([a,b,c]),[[("a",),("b",),("c",)]])
    def test_dependencies(self):
        a=WorkItem("a","s","read","fp"); b=replace(a,id="b",dependencies=("a",))
        self.assertEqual(plan_batches([b,a]),[[("a",)],[("b",)]])
    def test_distinct_calls(self):
        a=WorkItem("a","s","read","fp"); b=replace(a,id="b",fingerprint="other")
        self.assertEqual(plan_batches([a,b]),[[("a",),("b",)]])
    def test_cycle_rejected(self):
        a=WorkItem("a","s","read","fp",("b",)); b=replace(a,id="b",dependencies=("a",))
        with self.assertRaises(ValueError): plan_batches([a,b])
    def test_unknown_dep(self):
        with self.assertRaises(ValueError): plan_batches([WorkItem("a","s","read","fp",("no",))])
    def test_duplicates(self):
        a=WorkItem("a","s","read","fp")
        with self.assertRaises(ValueError): plan_batches([a,a])

P=ProjectCheckpoint("UWA","rev-7","Improve read tools",("read only","preserve OAuth"),("report#1",),
                    ("updated router",),("tests:37 passed",),("verify tools","update context"),("needs auth",))
class ProjectTests(unittest.TestCase):
    def test_current_checkpoint(self):
        r=resume_plan(P,"UWA","rev-7",True)
        self.assertEqual(r["next_action"],"verify tools")
        self.assertEqual(r["constraints"],P.constraints)
        self.assertEqual(r["verified_tests"],P.verified_tests)
        self.assertEqual(r["blockers"],P.blockers)
    def test_wrong_project(self): self.assertEqual(resume_plan(P,"other-project","rev-7",True)["status"],"identity_mismatch")
    def test_stale_revision(self): self.assertEqual(resume_plan(P,"UWA","rev-8",True)["status"],"refresh_required")
    def test_unknown_revision(self): self.assertEqual(resume_plan(P,"UWA",None,True)["status"],"refresh_required")
    def test_inaccessible_evidence(self): self.assertEqual(resume_plan(P,"UWA","rev-7",False)["status"],"refresh_required")
    def test_completed_no_fake_task(self): self.assertIsNone(resume_plan(replace(P,open_tasks=()),"UWA","rev-7",True)["next_action"])
