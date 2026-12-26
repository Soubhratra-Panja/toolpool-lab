"""Verify the web model against Python with common and extreme policies."""
import json
from pathlib import Path
import shutil
import subprocess
import unittest

import toolpool


@unittest.skipUnless(shutil.which("node"), "Node.js needed for browser parity checks")
class BrowserSimulationTests(unittest.TestCase):
    def test_comparison_and_capacity(self):
        root = Path(__file__).resolve().parent
        example = json.loads((root / "scenario.json").read_text())
        for changes in [
            {},
            {"seed": 0, "trials": 12, "days": 18, "patience_days": 0},
            {"seed": 123, "trials": 1, "days": 1, "daily_rate": 0.01},
            {"seed": 2**40 + 3, "trials": 7, "days": 30,
             "candidate": {**example["candidate"], "repair_probability": 1}},
        ]:
            cfg = {**example, **changes}
            with self.subTest(seed=cfg["seed"]):
                raw = subprocess.check_output(
                    ["node", "-e",
                     "console.log(JSON.stringify(require('./simulation.js').run("
                     "JSON.parse(require('node:fs').readFileSync(0,'utf8')))))"],
                    input=json.dumps(cfg), cwd=root, text=True,
                )
                web = json.loads(raw)
                _, candidate, pairs = toolpool.compare(cfg)
                plan = toolpool.capacity_plan(cfg, candidate)
                self.assertEqual(web["minimum"], plan["minimum"])
                self.assertEqual(web["rates"], plan["rates"])
                self.assertEqual(web["pairs"], [[a.fill_percent, b.fill_percent]
                                               for a, b in pairs if a.requests])
                for rows, actual in zip(zip(*pairs), web["totals"]):
                    for field, value in toolpool.summarize(rows).items():
                        self.assertAlmostEqual(value, actual[field])
