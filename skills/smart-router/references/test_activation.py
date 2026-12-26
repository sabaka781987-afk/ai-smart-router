import unittest
from dataclasses import replace
from activation import InvocationObservation, assess_invocation, summarize_invocations, PLUGIN_ID, SKILL_NAME


class ActivationTests(unittest.TestCase):
    def setUp(self):
        self.obs = InvocationObservation("chat-a", "response-1", "chat-a", "response-1",
            "host response Sources > Skills", source="response_sources_skills",
            observed_plugin_id=PLUGIN_ID, observed_skill_name=SKILL_NAME,
            identity_verified=True, authorized=True, observed=True, listed=True,
            explicit_mention=False, fresh_ordinary_chat=True, prior_explicit_selection=False)

    def test_implicit(self):
        r=assess_invocation(self.obs)
        self.assertEqual(r["activation"],"confirmed")
        self.assertEqual(r["invocation"],"implicit_confirmed")
        self.assertFalse(r["always_on_verified"])
        self.assertIsNone(r["actual_host_switch"])

    def test_explicit(self):
        self.assertEqual(assess_invocation(replace(self.obs,explicit_mention=True))["invocation"],"explicit")

    def test_prior_explicit(self):
        self.assertEqual(assess_invocation(replace(self.obs,prior_explicit_selection=True))["invocation"],"explicit")

    def test_unknown_mention(self):
        self.assertEqual(assess_invocation(replace(self.obs,explicit_mention=None))["invocation"],"unknown")

    def test_not_fresh(self):
        self.assertEqual(assess_invocation(replace(self.obs,fresh_ordinary_chat=False))["invocation"],"unknown")

    def test_unknown_prior(self):
        self.assertEqual(assess_invocation(replace(self.obs,prior_explicit_selection=None))["invocation"],"unknown")

    def test_missing_trace(self):
        r=assess_invocation(replace(self.obs,listed=False))
        self.assertEqual(r["activation"],"unknown")

    def test_unknown_trace(self):
        self.assertEqual(assess_invocation(replace(self.obs,listed=None))["activation"],"unknown")

    def test_self_report_not_evidence(self):
        self.assertEqual(assess_invocation(replace(self.obs,source="assistant_text"))["activation"],"unknown")

    def test_aggregate_not_evidence(self):
        self.assertEqual(assess_invocation(replace(self.obs,source="usage_analytics"))["activation"],"unknown")

    def test_install_not_evidence(self):
        self.assertEqual(assess_invocation(replace(self.obs,source="installed_toggle"))["activation"],"unknown")

    def test_invalid_identity(self):
        for changes in (dict(observed_plugin_id="other"),dict(observed_skill_name="other"),
                        dict(identity_verified=False),dict(observed_plugin_id="")):
            with self.subTest(changes=changes):
                self.assertEqual(assess_invocation(replace(self.obs,**changes))["activation"],"unknown")

    def test_wrong_response(self):
        self.assertEqual(assess_invocation(replace(self.obs,observed_response_id="response-2"))["activation"],"unknown")

    def test_wrong_chat(self):
        self.assertEqual(assess_invocation(replace(self.obs,observed_conversation_id="other"))["activation"],"unknown")

    def test_blank_evidence(self):
        self.assertEqual(assess_invocation(replace(self.obs,evidence=" "))["activation"],"unknown")

    def test_authorized(self):
        self.assertEqual(assess_invocation(replace(self.obs,authorized=False))["activation"],"unknown")

    def test_not_observed(self):
        self.assertEqual(assess_invocation(replace(self.obs,observed=False))["activation"],"unknown")

    def test_truthy_not_boolean(self):
        self.assertEqual(assess_invocation(replace(self.obs,listed=1))["activation"],"unknown")

    def test_invalid_object(self):
        self.assertEqual(assess_invocation(None)["activation"],"unknown")

    def test_release_unknown(self):
        self.assertIsNone(assess_invocation(replace(self.obs,release="1.3.0"))["release"])

    def test_release_verified(self):
        self.assertEqual(assess_invocation(replace(self.obs,release="1.3.0",release_verified=True))["release"],"1.3.0")

    def test_summary_dedup(self):
        r=summarize_invocations([self.obs,self.obs])
        self.assertEqual((r["confirmed"],r["implicit_confirmed"]),(1,1))
        self.assertFalse(r["always_on_verified"])

    def test_summary_distinct(self):
        r=summarize_invocations([self.obs,replace(self.obs,response_id="r2",observed_response_id="r2",explicit_mention=True)])
        self.assertEqual((r["confirmed"],r["implicit_confirmed"],r["explicit"]),(2,1,1))

    def test_conflicting_context(self):
        r=summarize_invocations([self.obs,replace(self.obs,explicit_mention=True)])
        self.assertEqual((r["confirmed"],r["unclassified"]),(1,1))

    def test_no_observations(self):
        self.assertEqual(summarize_invocations([])["confirmed"],0)


if __name__ == "__main__":
    unittest.main()
