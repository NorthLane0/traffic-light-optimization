import unittest

import numpy as np

from simulation import generate_arrivals, run_comparison


class SimulationTests(unittest.TestCase):
    def test_zero_traffic(self):
        ns, ew = generate_arrivals(900, 0, 0, 1)
        fixed, adaptive = run_comparison(ns, ew, 900)

        for result in (fixed, adaptive):
            metrics = result.metrics()
            self.assertEqual(metrics["served_ns"], 0)
            self.assertEqual(metrics["served_ew"], 0)
            self.assertEqual(metrics["remaining_ns"], 0)
            self.assertEqual(metrics["remaining_ew"], 0)
            self.assertEqual(metrics["total_delay"], 0)
            self.assertIsNone(metrics["average_wait_overall_seconds"])

    def test_accounting_and_reproducibility(self):
        ns, ew = generate_arrivals(900, 18, 5, 7)
        fixed, adaptive = run_comparison(ns, ew, 900)
        fixed_again, adaptive_again = run_comparison(ns, ew, 900)

        for controller in (fixed, adaptive):
            metrics = controller.metrics()
            self.assertEqual(
                metrics["served_ns"] + metrics["remaining_ns"],
                int(ns.sum()),
            )
            self.assertEqual(
                metrics["served_ew"] + metrics["remaining_ew"],
                int(ew.sum()),
            )

        self.assertEqual(fixed.metrics(), fixed_again.metrics())
        self.assertEqual(adaptive.metrics(), adaptive_again.metrics())

    def test_no_green_overlap(self):
        ns, ew = generate_arrivals(900, 10, 10, 3)
        fixed, adaptive = run_comparison(ns, ew, 900)

        for result in (fixed, adaptive):
            for phase in result.phase_history:
                if phase == "CLEARANCE":
                    continue
                self.assertIn(phase, ("NS_GREEN", "EW_GREEN"))

    def test_seed_produces_identical_arrivals(self):
        ns1, ew1 = generate_arrivals(60, 12, 8, 42)
        ns2, ew2 = generate_arrivals(60, 12, 8, 42)
        np.testing.assert_array_equal(ns1, ns2)
        np.testing.assert_array_equal(ew1, ew2)


if __name__ == "__main__":
    unittest.main()
