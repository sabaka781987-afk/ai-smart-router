import unittest
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from always_on import HostState, Turn
from efficiency import PlannedCall
from router import Task
from budget import adaptive_plan, pressure
from usage import Usage

T = datetime(2026, 12, 25, 12, tzinfo=timezone.utc)
H = timedelta(hours=1)
M = timedelta(minutes=1)


class BudgetTests(unittest.TestCase):
    def setUp(self):
        self.five = Usage("five_hour_remaining_pct", 65, 1, "Usage UI", "account",
                          T-H, T+4*H, T-M, True, True, "e1", denominator="quota-five")
        self.week = replace(self.five, metric="weekly_remaining_pct",
                            window_start=T-24*H, window_end=T+144*H,
                            denominator="quota-week", evidence="e2")
        self.optional = PlannedCall("opt", "scope", "provider", "read", "a", "r", "auth",
                                    required=False, authorized=True, available=True)
        self.required = replace(self.optional,id="req",fingerprint="b",required=True)
        self.turn = Turn(task=Task())

    def p(self, *obs, **kw):
        return pressure(obs, scope="account", now=T, **kw)["pressure"]

    def plan(self, *obs, turn=None, calls=None, limit=3, **kwargs):
        return adaptive_plan(turn or self.turn, [self.optional,self.required] if calls is None else calls,
                             optional_limit=limit, observations=obs, scope="account", now=T, **kwargs)

    def test_normal(self): self.assertEqual(self.p(self.five,self.week),"normal")
    def test_one_normal_unknown(self): self.assertEqual(self.p(self.five),"unknown")
    def test_no_data(self): self.assertEqual(self.p(),"unknown")
    def test_five_low(self): self.assertEqual(self.p(replace(self.five,value=25),self.week),"low")
    def test_week_critical(self): self.assertEqual(self.p(self.five,replace(self.week,value=10)),"critical")
    def test_one_low(self): self.assertEqual(self.p(replace(self.week,value=18)),"low")
    def test_resolution(self): self.assertEqual(self.p(replace(self.week,value=11,resolution=1)),"critical")
    def test_just_above_low(self): self.assertEqual(self.p(replace(self.five,value=27),self.week),"normal")
    def test_latest_value(self): self.assertEqual(self.p(replace(self.five,value=1,as_of=T-2*M),self.five,self.week),"normal")
    def test_stale(self): self.assertEqual(self.p(replace(self.five,value=1,as_of=T-16*M)),"unknown")
    def test_future(self): self.assertEqual(self.p(replace(self.five,value=1,as_of=T+M)),"unknown")
    def test_reset(self): self.assertEqual(self.p(replace(self.five,value=1,window_end=T)),"unknown")
    def test_conflict(self): self.assertEqual(self.p(self.five,replace(self.five,value=0)),"unknown")
    def test_source_conflict(self): self.assertEqual(self.p(self.five,replace(self.five,source="other",value=0)),"unknown")
    def test_denominator_conflict(self): self.assertEqual(self.p(self.five,replace(self.five,denominator="new",value=0)),"unknown")
    def test_same_duplicate(self): self.assertEqual(self.p(self.five,self.five,self.week),"normal")
    def test_wrong_scope(self): self.assertEqual(self.p(replace(self.five,value=0,account_scope="other")),"unknown")

    def test_bad_evidence(self):
        for changes in (dict(authorized=False),dict(complete=False),dict(evidence=""),
                        dict(denominator=""),dict(value=101),dict(metric="credits_used"),
                        dict(metric="five_hour_used_pct")):
            with self.subTest(changes=changes):
                self.assertEqual(self.p(replace(self.five,value=0,**changes) if "value" not in changes
                                        else replace(self.five,**changes)),"unknown")

    def test_invalid_freshness(self):
        for age in (M*0,-M,H*2,15):
            with self.subTest(age=age), self.assertRaises(ValueError):
                self.p(self.five,max_age=age)

    def test_critical_optional_only(self):
        r=self.plan(replace(self.five,value=2))
        self.assertEqual(r["optional_limit"],0)
        self.assertEqual([x["action"] for x in r["plan"]["plan"]],["defer_optional","execute_if_authorized"])
        self.assertEqual(r["routing"]["recommended"],"instant")
        self.assertFalse(r["actual_host_switch"])
        self.assertIsNone(r["account_savings"])
        self.assertEqual(r["extra_usage_calls"],0)

    def test_low(self): self.assertEqual(self.plan(replace(self.five,value=20))["optional_limit"],1)
    def test_never_increase_budget(self): self.assertEqual(self.plan(replace(self.five,value=20),limit=0)["optional_limit"],0)
    def test_unknown_unchanged(self): self.assertEqual(self.plan()["optional_limit"],3)
    def test_quality_override(self):
        r=self.plan(replace(self.five,value=0),turn=replace(self.turn,profile="quality"))
        self.assertEqual(r["optional_limit"],3)
        self.assertEqual(r["routing"]["verification"],"expanded")

    def test_risk_and_capability(self):
        for task,mode in ((Task(risk="high"),"medium"),(Task(tool_floor="high"),"high"),
                          (Task(requested_mode="high"),"high"),(Task(uncertainty=True),"medium")):
            with self.subTest(task=task):
                self.assertEqual(self.plan(replace(self.five,value=0),turn=Turn(task=task))["routing"]["recommended"],mode)

    def test_reserve_dependencies(self):
        req=replace(self.required,dependencies=("opt",))
        r=self.plan(replace(self.week,value=0),calls=[self.optional,req])
        self.assertEqual(r["plan"]["required_primaries"],2)
        self.assertEqual(r["plan"]["optional_planned"],0)

    def test_no_permission_bypass(self):
        r=self.plan(replace(self.week,value=0),calls=[replace(self.required,authorized=False)])
        self.assertEqual(r["plan"]["plan"][0]["action"],"blocked")

    def test_opt_out(self):
        r=self.plan(replace(self.week,value=0),turn=replace(self.turn,opt_out=True))
        self.assertIsNone(r["plan"])
        self.assertEqual(r["optional_limit"],3)

    def test_idle(self): self.assertIsNone(self.plan(turn=Turn())["plan"])
    def test_instant_unavailable(self):
        r=self.plan(replace(self.week,value=0),host=HostState(instant_available=False))
        self.assertEqual(r["routing"]["availability"],"instant_unavailable")

    def test_without_snapshot(self):
        r=adaptive_plan(self.turn,[self.required],optional_limit=3)
        self.assertEqual(r["pressure"],"unknown")
        self.assertEqual(r["extra_usage_calls"],0)


if __name__ == "__main__":
    unittest.main()
