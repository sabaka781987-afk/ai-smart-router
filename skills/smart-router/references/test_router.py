import unittest
from router import Task, route, select_tool, optimize_context

class PolicyTests(unittest.TestCase):
    def test_instant_default(self): self.assertEqual(route(Task())["recommended"], "instant")
    def test_instant_after_high(self): self.assertTrue(route(Task(current_mode="high"))["return_to_instant_advice"])
    def test_instant_after_medium(self): self.assertTrue(route(Task(current_mode="medium"))["return_to_instant_advice"])
    def test_no_reminder_on_instant(self): self.assertFalse(route(Task(current_mode="instant"))["return_to_instant_advice"])
    def test_unknown_no_reminder(self): self.assertFalse(route(Task())["return_to_instant_advice"])
    def test_medium(self): self.assertEqual(route(Task(complexity="multi"))["recommended"], "medium")
    def test_high(self): self.assertEqual(route(Task(complexity="complex"))["recommended"], "high")
    def test_uncertainty(self): self.assertEqual(route(Task(uncertainty=True))["recommended"], "medium")
    def test_risk(self): self.assertEqual(route(Task(risk="high"))["recommended"], "medium")
    def test_repeated_failure(self): self.assertEqual(route(Task(repeated_failure=True))["recommended"], "medium")
    def test_tool_floor(self): self.assertEqual(route(Task(tool_floor="medium"))["recommended"], "medium")
    def test_explicit_high(self): self.assertEqual(route(Task(requested_mode="high"))["recommended"], "high")
    def test_explicit_low_conflict(self): self.assertTrue(route(Task(tool_floor="medium", requested_mode="instant"))["preference_conflict"])
    def test_completed_high(self): self.assertTrue(route(Task(complexity="complex", work_complete=True,next_simple=True))["return_to_instant_advice"])
    def test_pending_no_downgrade(self): self.assertFalse(route(Task(current_mode="high", elevated_pending=True,work_complete=True,next_simple=True))["return_to_instant_advice"])
    def test_no_downgrade_for_complex(self): self.assertFalse(route(Task(complexity="complex",current_mode="high"))["return_to_instant_advice"])
    def test_preference_no_downgrade(self): self.assertFalse(route(Task(current_mode="high",requested_mode="high",work_complete=True,next_simple=True))["return_to_instant_advice"])
    def test_never_actual_switch(self):
        for mode in (None, "instant", "medium", "high"): self.assertFalse(route(Task(current_mode=mode))["actual_host_switch"])
    def test_unknown_mode_rejected(self):
        with self.assertRaises(ValueError): route(Task(current_mode="imagined"))
    def test_direct(self): self.assertEqual(select_tool("stable", set()), "direct")
    def test_cache(self): self.assertEqual(select_tool("public_fresh", {"search"}, True), "reuse")
    def test_search(self): self.assertEqual(select_tool("public_fresh", {"search","browser"}), "search")
    def test_search_fallback(self): self.assertEqual(select_tool("public_fresh", {"browser"}), "browser")
    def test_private(self): self.assertEqual(select_tool("private", {"connector", "search"}), "connector")
    def test_no_public_for_private(self): self.assertEqual(select_tool("private", {"search"}), "unavailable")
    def test_live_requires_browser(self): self.assertEqual(select_tool("live_action", {"search"}), "unavailable")
    def test_live_action_not_reused(self): self.assertEqual(select_tool("live_action", {"browser"}, True), "browser")
    def test_context_metadata_preserved(self):
        a={"text":"same","source":"file","version":1}; b={"text":"same","source":"file","version":2}
        self.assertEqual(optimize_context([a,b]),[a,b])
    def test_executor(self): self.assertEqual(select_tool("code_files", {"executor"}), "executor")
    def test_specialized(self): self.assertEqual(select_tool("specialized", {"specialized"}), "specialized")
    def test_source_preference(self): self.assertEqual(select_tool("public_fresh", {"search","browser"}, True,"browser"), "browser")
    def test_unavailable_preference(self): self.assertEqual(select_tool("public_fresh", {"search"}, False,"browser"), "unavailable")
    def test_context_dedupe(self):
        x={"text":"constraint","source":"file","essential":True}
        self.assertEqual(optimize_context([x,x]),[x])
    def test_context_irrelevant(self): self.assertEqual(optimize_context([{"text":"old","verified_irrelevant":True}]),[])
    def test_keep_uncertain(self):
        a={"text":"conflict","verified_irrelevant":True,"uncertain":True}
        self.assertEqual(optimize_context([a]),[a])
    def test_keep_essential(self):
        a={"text":"version","verified_irrelevant":True,"essential":True}
        self.assertEqual(optimize_context([a]),[a])
    def test_keep_distinct_sources(self):
        a={"text":"same","source":"one"}; b={"text":"same","source":"two"}
        self.assertEqual(optimize_context([a,b]),[a,b])

if __name__ == "__main__": unittest.main()
