import unittest
from unittest.mock import patch

from toolpool import Policy, Request, capacity_plan, capacity_section, compare, report, simulate, summarize


class ToolpoolTests(unittest.TestCase):
    def test_ready_copy_goes_to_oldest_request_before_deadline(self):
        policy = Policy('Test', 1, 3, 0, 0)
        requests = [Request(0, 0, .5), Request(1, 2, .5), Request(2, 2, .5)]
        result = simulate(requests, policy)
        self.assertEqual((result.requests, result.served, result.waited), (3, 2, 1))
        self.assertEqual(result.wait_days, 2)

    def test_repairs_delay_inventory_without_changing_arrivals(self):
        requests = [Request(0, 0, 0), Request(2, 0, .9)]
        baseline = simulate(requests, Policy('Baseline', 1, 2, 0, .3))
        candidate = simulate(requests, Policy('Candidate', 1, 2, 2, .3))
        self.assertEqual((baseline.served, candidate.served, candidate.repairs), (2, 1, 1))

    def test_paired_runs_are_reproducible_and_escape_report_labels(self):
        policy = dict(label='<Workshop>', copies=2, loan_days=1,
                      repair_days=0, repair_probability=0)
        config = dict(daily_rate=1, days=10, trials=5, seed=15,
                      baseline=policy, candidate=policy)
        baseline, candidate, pairs = compare(config)
        self.assertEqual(pairs, compare(config)[2])
        self.assertTrue(all(a == b for a, b in pairs))
        html = report(config, baseline, candidate, pairs)
        self.assertIn('&lt;Workshop&gt;', html)
        self.assertIn('+0.0 pp', html)

    def test_zero_demand_leaves_rates_undefined(self):
        policy = Policy('Test', 1, 1, 0, 0)
        result = simulate([], policy)
        self.assertIsNone(summarize([result])['fill'])
        self.assertIsNone(summarize([result])['wait'])

    def test_invalid_policy_is_rejected(self):
        config = dict(daily_rate=1, baseline=dict(label='Invalid', copies=0))
        with self.assertRaisesRegex(ValueError, r'baseline\.copies'):
            compare(config)

    def test_inventory_target_counts_nonempty_trials_and_includes_exact_threshold(self):
        policy = Policy('Workshop', 12, 1, 0, 0)
        options = dict(target_fill=100, trial_percent=50, max_copies=3)
        request = Request(0, 0, .9)
        trials = [(), (request, request), (request, request, request)]
        with patch('toolpool.trial_stream', return_value=trials):
            plan = capacity_plan({'capacity': options}, policy)
        self.assertEqual(plan['rates'], [0, 50, 100])
        self.assertEqual(plan['minimum'], 2)
        self.assertEqual(policy.copies, 12)

    def test_planner_distinguishes_no_demand_from_an_unmet_target(self):
        policy = Policy('Workshop', 4, 2, 0, 0)
        config = dict(capacity=dict(target_fill=100, trial_percent=90, max_copies=1))
        with patch('toolpool.trial_stream', return_value=[()]):
            self.assertIn('No trials', capacity_section(capacity_plan(config, policy)))
        with patch('toolpool.trial_stream', return_value=[(Request(0, 0, .5),) * 2]):
            self.assertIn('outside the tested range', capacity_section(capacity_plan(config, policy)))

    def test_inventory_planner_replays_candidate_requests(self):
        policy = dict(label='Workshop', copies=2, loan_days=1, repair_days=0, repair_probability=.2)
        config = dict(daily_rate=2.5, trials=12, days=8, baseline=policy, candidate=policy,
                      capacity=dict(target_fill=80, trial_percent=90, max_copies=3))
        _, candidate, pairs = compare(config)
        rates = [b.fill_percent for _, b in pairs if b.requests]
        plan = capacity_plan(config, candidate)
        self.assertEqual(plan['rates'][1], 100 * sum(rate >= 80 for rate in rates) / len(rates))


if __name__ == '__main__':
    unittest.main()
