import unittest
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from usage import Activity, Usage, activity_status, compare, installation_status, valid

T = datetime(2026, 12, 25, tzinfo=timezone.utc)
H = timedelta(hours=1)


class UsageTests(unittest.TestCase):
    def setUp(self):
        self.a = Usage("five_hour_used_pct", 20, 1, "Usage UI", "account-A",
                       T, T+5*H, T+H, True, True, "record-A", denominator="verified same quota")
        self.b = replace(self.a, value=25, as_of=T+2*H, evidence="record-B")
        self.chat = replace(self.a, kind="chat", as_of=T+6*H, chat_id="chat-A",
                            cohort="same task/revision/config/criteria",
                            denominator="verified same quota", quality_passed=True)
        self.chat2 = replace(self.chat, chat_id="chat-B", value=15, evidence="record-C")

    def test_ui_over_endpoint(self):
        result = installation_status(ui_toggle=True, ui_version="1.0.0",
                                     expected_version="1.0.0", app_permission_status="not_installed")
        self.assertEqual(result["installation"], "enabled")
        self.assertTrue(result["expected_version_confirmed"])
        self.assertEqual(result["per_turn_activation"], "unknown")
        self.assertEqual(result["automatic_switch"], "unknown")

    def test_endpoint_only(self):
        self.assertEqual(installation_status(app_permission_status="not_installed")["installation"], "unknown")

    def test_disabled(self):
        self.assertEqual(installation_status(ui_toggle=False, ui_version="1")["installation"], "disabled")

    def test_version_mismatch(self):
        self.assertFalse(installation_status(ui_toggle=True, ui_version="1", expected_version="2")["expected_version_confirmed"])

    def test_no_version(self):
        self.assertEqual(installation_status(ui_toggle=True)["installation"], "unknown")

    def test_nonboolean_toggle(self):
        self.assertEqual(installation_status(ui_toggle=1, ui_version="1")["installation"], "unknown")

    def test_recorded_activity(self):
        a = Activity("plug", "plug", T, T+H, T+2*H, T, True, False, "record")
        self.assertEqual(activity_status(a), "recorded_activity")

    def test_activity_unknown(self):
        a = Activity("plug", "plug", T, T+H, T+2*H, T, True, True, "record")
        for updates in (dict(event_time=None), dict(observed_plugin_id="other"),
                        dict(as_of=T), dict(evidence=""), dict(authorized=False),
                        dict(event_time=T+H), dict(start=T.replace(tzinfo=None))):
            with self.subTest(updates=updates):
                self.assertEqual(activity_status(replace(a, **updates)), "unknown")

    def test_usage_greater_than_100(self):
        self.assertTrue(valid(replace(self.a, value=112)))

    def test_invalid_values(self):
        for value in (True, -1, float("nan"), float("inf"), 10**400, "25"):
            with self.subTest(value=value):
                self.assertFalse(valid(replace(self.a, value=value)))

    def test_remaining_range(self):
        self.assertTrue(valid(replace(self.a, metric="weekly_remaining_pct", value=100)))
        self.assertFalse(valid(replace(self.a, metric="weekly_remaining_pct", value=101)))

    def test_invalid_observations(self):
        for updates in (dict(complete=False), dict(authorized=1), dict(evidence=" "),
                        dict(as_of=T+5*H), dict(as_of=T-H), dict(window_end=T),
                        dict(window_start=T.replace(tzinfo=None)), dict(resolution=0),
                        dict(metric="tokens"), dict(metric=[]), dict(source=""), dict(denominator=""),
                        dict(account_scope=""), dict(kind="invalid"),
                        dict(metric="message_count", value=2.5)):
            with self.subTest(updates=updates):
                self.assertFalse(valid(replace(self.a, **updates)))

    def test_snapshot_difference(self):
        r = compare(self.a, self.b)
        self.assertEqual((r["difference"], r["unit"], r["direction"]), (5, "percentage_points", "increased"))
        self.assertIsNone(r["token_savings"])
        self.assertIsNone(r["causal_attribution"])

    def test_precision(self):
        self.assertEqual(compare(self.a, replace(self.b, value=19))["direction"], "within_display_precision")

    def test_snapshot_mismatch(self):
        for updates in (dict(window_end=T+6*H), dict(window_start=T-H),
                        dict(as_of=T+H), dict(source="other"), dict(account_scope="B"),
                        dict(metric="weekly_used_pct"), dict(evidence=self.a.evidence), dict(denominator="changed"),
                        dict(complete=False)):
            with self.subTest(updates=updates):
                self.assertFalse(compare(self.a, replace(self.b, **updates))["comparable"])

    def test_snapshot_decrease_not_savings(self):
        r = compare(self.a, replace(self.b, value=10))
        self.assertEqual(r["direction"], "decreased")
        self.assertIsNone(r["causal_attribution"])

    def test_matched_chats(self):
        r = compare(self.chat, self.chat2)
        self.assertTrue(r["comparable"])
        self.assertEqual(r["difference"], -5)
        self.assertIsNone(r["token_savings"])

    def test_chat_mismatch(self):
        for updates in (dict(chat_id="chat-A"), dict(cohort="another task"),
                        dict(denominator="different"), dict(quality_passed=False),
                        dict(as_of=T+H), dict(window_end=T+4*H),
                        dict(evidence=self.chat.evidence), dict(chat_id=""),
                        dict(metric="weekly_remaining_pct")):
            with self.subTest(updates=updates):
                self.assertFalse(compare(self.chat, replace(self.chat2, **updates))["comparable"])

    def test_credit_unit(self):
        r = compare(replace(self.chat, metric="credits_used"), replace(self.chat2, metric="credits_used"))
        self.assertEqual(r["unit"], "credits")

    def test_messages_unit(self):
        r = compare(replace(self.chat, metric="message_count"), replace(self.chat2, metric="message_count"))
        self.assertEqual(r["unit"], "messages")

    def test_chat_snapshot_mismatch(self):
        self.assertFalse(compare(self.a, self.chat2)["comparable"])


if __name__ == "__main__":
    unittest.main()
