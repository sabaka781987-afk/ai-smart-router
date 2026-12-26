import unittest
from dataclasses import replace
from efficiency import *
from router import Task

class FastTests(unittest.TestCase):
    def test_confirmed(self):
        r=fast_path(FastCheck(Task(),simple_confirmed=True))
        self.assertTrue(r['fast_path']);self.assertEqual(r['classification_calls'],0)
    def test_unconfirmed(self): self.assertFalse(fast_path(FastCheck(Task()))['fast_path'])
    def test_flags(self):
        for name in ('current_data_needed','external_action','project_continuation','audit_requested','mandatory_verification'):
            with self.subTest(name=name): self.assertFalse(fast_path(FastCheck(Task(),True,**{name:True}))['fast_path'])
    def test_risk(self):
        for t in (Task(risk='high'),Task(uncertainty=True),Task(complexity='complex'),Task(repeated_failure=True),Task(tool_floor='medium'),Task(requested_mode='high')):
            self.assertFalse(fast_path(FastCheck(t,True))['fast_path'])
    def test_instant_unavailable(self): self.assertFalse(fast_path(FastCheck(Task(),True),HostState(instant_available=False))['fast_path'])
    def test_opt_out(self):
        r=fast_path(FastCheck(Task(),True,opt_out=True)); self.assertFalse(r["fast_path"]); self.assertEqual(r["references"],"skip")
    def test_quality(self):
        self.assertFalse(fast_path(FastCheck(Task(),True,profile="quality"))["fast_path"])
    def test_downgrade(self):
        r=fast_path(FastCheck(Task(current_mode='high'),True),HostState(instant_available=True))
        self.assertTrue(r['fast_path']); self.assertTrue(r['return_to_instant_advice']); self.assertFalse(r['actual_host_switch'])

def call(i,**kw):
    return replace(PlannedCall(i,'scope','p','read','key','rev','auth',authorized=True,available=True,dedup_safe=True),**kw)

class PlanTests(unittest.TestCase):
    def actions(self,calls,limit=0): return [r['action'] for r in plan_calls(calls,limit)['plan']]
    def test_dedup(self): self.assertEqual(self.actions([call('1'),call('2')]),['execute_if_authorized','conditional_reuse'])
    def test_conditional(self):
        r=plan_calls([call('1'),call('2')],0)
        self.assertEqual(r['plan'][1]['primary'],'1');self.assertFalse(r['executed']);self.assertIsNone(r['actual_calls'])
    def test_key_boundaries(self):
        for field in ('scope','provider','operation','fingerprint','revision','auth_epoch'):
            self.assertEqual(self.actions([call('1'),call('2',**{field:'other'})]),['execute_if_authorized']*2)
    def test_write_barrier(self): self.assertEqual(self.actions([call('1'),call('2',read_only=False),call('3')]),['execute_if_authorized']*3)
    def test_fresh_barrier(self): self.assertEqual(self.actions([call('1'),call('2',fresh_required=True),call('3')]),['execute_if_authorized']*3)
    def test_dependencies(self): self.assertEqual(self.actions([call('1'),call('2',dependencies=('1',))]),['execute_if_authorized']*2)
    def test_blocked(self):
        for field,v in [('blocked',True),('authorized',False),('available',False)]:
            self.assertEqual(self.actions([call('1'),call('2',**{field:v}),call('3')]),['execute_if_authorized','blocked','execute_if_authorized'])
    def test_blocked_dep(self): self.assertEqual(self.actions([call('1',blocked=True),call('2',dependencies=('1',))]),['blocked','blocked'])
    def test_optional_zero(self): self.assertEqual(self.actions([call('1',required=False)]),['defer_optional'])
    def test_optional_one(self): self.assertEqual(self.actions([call('1',required=False),call('2',required=False,fingerprint='other')],1),['execute_if_authorized','defer_optional'])
    def test_optional_duplicate_required(self): self.assertEqual(self.actions([call('1',required=False),call('2')]),['execute_if_authorized','conditional_reuse'])
    def test_optional_prerequisite(self): self.assertEqual(self.actions([call('1',required=False),call('2',dependencies=('1',))]),['execute_if_authorized']*2)
    def test_optional_dependent(self): self.assertEqual(self.actions([call('1',required=False),call('2',required=False,dependencies=('1',))]),['defer_optional','defer_dependency'])
    def test_deferred_reuse(self): self.assertEqual(self.actions([call('1',required=False),call('2',required=False)]),['defer_optional']*2)
    def test_bad_limit(self):
        for value in (True,-1,1.5):
            with self.assertRaises(ValueError): plan_calls([],value)
    def test_bad_identity(self):
        for calls in ([call('1'),call('1')],[call('1',scope='')],[call('1',dependencies=('2',))]):
            with self.assertRaises(ValueError): plan_calls(calls,0)
    def test_unsafe_duplicate(self): self.assertEqual(self.actions([call('1',dedup_safe=False),call('2')]),['execute_if_authorized']*2)

def response(**kw):
    return {**dict(requested_url='https://example.com/',http_status=200,access_status='success',status='ok',route='public_web',sha256='a'*64,offset=0,truncated=False,next_offset=None,text='sample'),**kw}
class UwaTests(unittest.TestCase):
    def check(self,**kw): return assess_uwa_response(response(**kw),'https://example.com/','text')
    def test_complete(self): self.assertTrue(self.check()['complete'])
    def test_http_reject(self):
        for code in (401,403,429): self.assertEqual(self.check(http_status=code)['status'],'stop_on_rejection_or_access_error')
    def test_partial(self): self.assertEqual(self.check(truncated=True,next_offset=10)['next_offset'],10)
    def test_invalid_offset(self): self.assertFalse(self.check(offset=1)['usable'])
    def test_invalid_sha(self): self.assertFalse(self.check(sha256='bad')['usable'])
    def test_sha_mismatch(self): self.assertFalse(assess_uwa_response(response(),'https://example.com/','text',expected_sha='b'*64)['usable'])
    def test_no_payload(self): self.assertFalse(self.check(text=None)['usable'])
    def test_no_pagination(self): self.assertFalse(self.check(truncated=True)['usable'])
    def test_wrong_url(self): self.assertFalse(self.check(requested_url='https://other.example/')['usable'])
    def test_missing_status(self): self.assertFalse(self.check(access_status=None)['usable'])
    def test_other_format(self): self.assertEqual(assess_uwa_response(response(),'https://example.com/','headings')['status'],'review_format')
    def test_wrong_route(self): self.assertFalse(self.check(route='unknown')['usable'])

    def test_continuation_sha_required(self):
        self.assertFalse(assess_uwa_response(response(offset=10),'https://example.com/','text',expected_offset=10)['usable'])
    def test_final_segment_not_full(self):
        r=assess_uwa_response(response(offset=10),'https://example.com/','text',expected_offset=10,expected_sha='a'*64)
        self.assertTrue(r['usable']); self.assertFalse(r['complete']); self.assertEqual(r['status'],'final_segment')
