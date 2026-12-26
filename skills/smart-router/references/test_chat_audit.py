import unittest
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from usage import ChatAudit, Usage, chat_audit, compare_chat_audits

T = datetime(2026, 12, 26, tzinfo=timezone.utc)
H = timedelta(hours=1)


class ChatAuditTests(unittest.TestCase):
    def setUp(self):
        u = Usage("credits_used", 20, 1, "Usage UI", "account",
                  T, T+H, T+2*H, True, True, "record-A", kind="chat",
                  chat_id="chat-A", cohort="matched", denominator="credits",
                  quality_passed=True)
        self.a = ChatAudit(u, "chat-A", T, T+H, T+3*H, True, True, True, True)
        self.b = replace(self.a, usage=replace(u, value=10, chat_id="chat-B",
                         evidence="record-B", window_start=T+H, window_end=T+2*H),
                         target_chat="chat-B", task_start=T+H, task_end=T+2*H)

    def rejected(self, a, reason):
        result = chat_audit(a)
        self.assertEqual(result["status"], "unknown")
        self.assertEqual(result["reason"], reason)
        self.assertIsNone(result["value"])

    def test_verified(self):
        self.assertEqual(chat_audit(self.a)["value"], 20)

    def test_explicit_zero(self):
        self.assertEqual(chat_audit(replace(self.a, usage=replace(self.a.usage, value=0)))["value"], 0)

    def test_absence_not_zero(self):
        self.rejected(replace(self.a, row_visible=False, usage=None), "row_not_observed")

    def test_absence_with_stale_value(self):
        self.rejected(replace(self.a, row_visible=False), "row_not_observed")

    def test_authorization(self):
        self.rejected(replace(self.a, authorized=False), "unauthorized_or_missing")
        self.rejected(replace(self.a, usage=replace(self.a.usage, authorized=False)), "unauthorized_or_missing")

    def test_no_usage(self):
        self.rejected(replace(self.a, usage=None), "unauthorized_or_missing")

    def test_aggregate(self):
        self.rejected(replace(self.a, usage=replace(self.a.usage, kind="snapshot")), "not_chat_level")

    def test_title_only(self):
        self.rejected(replace(self.a, identity_verified=False), "identity_unverified")

    def test_wrong_chat(self):
        self.rejected(replace(self.a, target_chat="other"), "identity_unverified")

    def test_source_time_missing(self):
        self.rejected(replace(self.a, source_as_of_verified=False), "source_time_unknown")

    def test_naive_timestamp(self):
        self.rejected(replace(self.a, observed_at=T.replace(tzinfo=None)), "invalid_timestamps")

    def test_future_source(self):
        self.rejected(replace(self.a, observed_at=T+H), "invalid_chronology")

    def test_stale_source(self):
        self.rejected(replace(self.a, usage=replace(self.a.usage, as_of=T)), "source_predates_completion")

    def test_reversed_task(self):
        self.rejected(replace(self.a, task_start=T+2*H), "invalid_chronology")

    def test_uncovered_start(self):
        self.rejected(replace(self.a, task_start=T-H), "task_not_covered")

    def test_uncovered_end(self):
        self.rejected(replace(self.a, task_end=T+2*H), "task_not_covered")

    def test_incomplete(self):
        self.rejected(replace(self.a, usage=replace(self.a.usage, complete=False)), "incomplete_window")

    def test_window_not_final(self):
        self.rejected(replace(self.a, usage=replace(self.a.usage, window_end=T+3*H)), "incomplete_window")

    def test_quality_failed(self):
        self.rejected(replace(self.a, usage=replace(self.a.usage, quality_passed=False)), "invalid_metric_or_quality")

    def test_invalid_metric(self):
        self.rejected(replace(self.a, usage=replace(self.a.usage, value=float("nan"))), "invalid_metric_or_quality")

    def test_pair(self):
        r = compare_chat_audits(self.a, self.b)
        self.assertTrue(r["comparable"])
        self.assertEqual(r["difference"], -10)
        self.assertIsNone(r["token_savings"])
        self.assertIsNone(r["causal_attribution"])

    def test_missing_pair(self):
        r = compare_chat_audits(self.a, replace(self.b, row_visible=False))
        self.assertFalse(r["comparable"])
        self.assertIsNone(r["difference"])
        self.assertEqual(r["reason"], "missing_verified_pair")

    def test_overlapping_pair(self):
        r = compare_chat_audits(self.a, self.a)
        self.assertFalse(r["comparable"])
        self.assertEqual(r["reason"], "tasks_not_sequential")

    def test_mismatch(self):
        r = compare_chat_audits(self.a, replace(self.b, usage=replace(self.b.usage, cohort="other")))
        self.assertFalse(r["comparable"])
        self.assertEqual(r["reason"], "pair_mismatch")

    def test_duplicate_evidence(self):
        r = compare_chat_audits(self.a, replace(self.b, usage=replace(self.b.usage, evidence="record-A")))
        self.assertFalse(r["comparable"])


if __name__ == "__main__":
    unittest.main()
