import unittest

import numpy as np

from simulation import (
    ADAPTIVE_MAX_GREEN_SECONDS,
    ADAPTIVE_MIN_GREEN_SECONDS,
    FIXED_GREEN_SECONDS,
    generate_arrivals,
    run_adaptive,
    run_comparison,
    run_fixed_time,
)


def arrivals_from_events(duration, events):
    """Build per-second arrival arrays from {second: (ns_count, ew_count)}."""
    ns = np.zeros(duration, dtype=int)
    ew = np.zeros(duration, dtype=int)
    for second, (ns_count, ew_count) in events.items():
        ns[second] = ns_count
        ew[second] = ew_count
    return ns, ew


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
            self.assertGreaterEqual(min(controller.queue_history_ns), 0)
            self.assertGreaterEqual(min(controller.queue_history_ew), 0)

        self.assertEqual(fixed.metrics(), fixed_again.metrics())
        self.assertEqual(adaptive.metrics(), adaptive_again.metrics())

    def test_no_green_overlap(self):
        ns, ew = generate_arrivals(900, 10, 10, 3)
        fixed, adaptive = run_comparison(ns, ew, 900)

        for result in (fixed, adaptive):
            for phase in result.phase_history:
                self.assertIn(phase, ("NS_GREEN", "EW_GREEN", "CLEARANCE"))
            self.assertIn(result.phase_history[0], ("NS_GREEN",))

    def test_seed_produces_identical_arrivals(self):
        ns1, ew1 = generate_arrivals(60, 12, 8, 42)
        ns2, ew2 = generate_arrivals(60, 12, 8, 42)
        np.testing.assert_array_equal(ns1, ns2)
        np.testing.assert_array_equal(ew1, ew2)

    def test_fixed_time_manual_example(self):
        # Cycle: NS green 0-29, clearance 30-32, EW green 33-62,
        # clearance 63-65, NS green from 66.
        duration = 80
        ns, ew = arrivals_from_events(duration, {0: (1, 0), 30: (1, 0)})
        result = run_fixed_time(ns, ew, duration)

        # First car departs at second 1. Second car arrives during clearance,
        # waits through clearance and EW green, and departs at second 67.
        self.assertEqual(result.waits_ns, [1, 37])
        self.assertEqual(
            result.phase_history[:36],
            ["NS_GREEN"] * 30 + ["CLEARANCE"] * 3 + ["EW_GREEN"] * 3,
        )
        self.assertEqual(
            result.phase_history[FIXED_GREEN_SECONDS : FIXED_GREEN_SECONDS + 3],
            ["CLEARANCE"] * 3,
        )
        self.assertEqual(result.phase_history[66], "NS_GREEN")
        self.assertEqual(result.queue_history_ns[30], 1)
        self.assertEqual(result.queue_history_ns[65], 1)
        self.assertEqual(result.queue_history_ns[66], 1)
        self.assertEqual(result.queue_history_ns[67], 0)

    def test_clearance_blocks_service(self):
        duration = 40
        ns, ew = arrivals_from_events(duration, {0: (1, 0), 30: (1, 0)})
        result = run_fixed_time(ns, ew, duration)

        # First car leaves at second 1. Second car arrives during clearance
        # (seconds 30-32) and cannot leave before the next NS green.
        self.assertEqual(result.waits_ns[0], 1)
        self.assertEqual(result.queue_history_ns[32], 1)
        self.assertEqual(len(result.waits_ns), 1)

    def test_adaptive_min_green_and_switch_rule(self):
        # A single EW car arrives at second 0. NS is empty, so adaptive control
        # must hold NS for the minimum green and then switch.
        duration = 60
        ns, ew = arrivals_from_events(duration, {0: (0, 1)})
        result = run_adaptive(ns, ew, duration)

        self.assertEqual(
            result.phase_history[: ADAPTIVE_MIN_GREEN_SECONDS + 3],
            ["NS_GREEN"] * ADAPTIVE_MIN_GREEN_SECONDS
            + ["CLEARANCE"] * 3,
        )
        self.assertEqual(result.phase_history[ADAPTIVE_MIN_GREEN_SECONDS + 3], "EW_GREEN")
        # EW car arrived at second 0, green starts at second 13, served at 14.
        self.assertEqual(result.waits_ew, [14])

    def test_adaptive_holds_green_below_difference_threshold(self):
        # NS always has at least one waiting car, so the active queue is never
        # empty. EW has one car, so the opposing queue is never 2 cars larger.
        # No early switch is allowed after the minimum green.
        duration = 120
        events = {0: (1, 1)}
        events.update({second: (1, 0) for second in range(1, 60)})
        ns, ew = arrivals_from_events(duration, events)
        result = run_adaptive(ns, ew, duration)

        first_green = 0
        while result.phase_history[first_green] == "NS_GREEN":
            first_green += 1
        self.assertEqual(first_green, ADAPTIVE_MAX_GREEN_SECONDS)
        self.assertEqual(
            result.phase_history[first_green : first_green + 3],
            ["CLEARANCE"] * 3,
        )
        self.assertEqual(result.phase_history[first_green + 3], "EW_GREEN")

    def test_adaptive_max_green_forces_switch(self):
        # NS has a large queue, EW has one car. The adaptive switch rule is
        # never satisfied, so the controller must switch at the maximum green.
        duration = 120
        ns, ew = arrivals_from_events(duration, {0: (30, 1)})
        result = run_adaptive(ns, ew, duration)

        self.assertEqual(
            result.phase_history[:ADAPTIVE_MAX_GREEN_SECONDS],
            ["NS_GREEN"] * ADAPTIVE_MAX_GREEN_SECONDS,
        )
        self.assertEqual(
            result.phase_history[ADAPTIVE_MAX_GREEN_SECONDS : ADAPTIVE_MAX_GREEN_SECONDS + 3],
            ["CLEARANCE"] * 3,
        )


if __name__ == "__main__":
    unittest.main()
