import unittest

from toolpool import Policy, Request, compare, report, simulate, summarize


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


if __name__ == '__main__':
    unittest.main()
