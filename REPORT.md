# Intelligent Traffic Light Optimization

## 1. Objective and Method

This project evaluates fixed-time and rule-based adaptive control at a simplified two-direction intersection. NS and EW arrive as independent Poisson processes. Fixed control alternates 30-second NS/EW green phases with 3-second clearance intervals. Adaptive control green phases from 10 to 50 seconds, switching after the minimum when the opposing queue is at least two vehicles larger or the active queue is empty, and switching at the maximum.

Both controllers use the same 900-second duration, 2-second service interval, random seed, and pre-generated arrivals.

## 2. Experimental Design

Four 900-second scenarios were tested:

| Scenario | NS/min | EW/min |
|---|---:|---:|
| Balanced | 10 | 10 |
| Unbalanced | 18 | 5 |
| High demand | 20 | 20 |
| Zero traffic | 0 | 0 |

The first three scenarios were repeated using seeds 1–10. Generated machine-readable results are in `results/experiment_results.csv`, means and standard deviations in `results/experiment_summary.csv`, and relative total-delay comparisons in `results/relative_total_delay_change.csv`.

## 3. Results

Run `python generate_experiment_results.py` to regenerate the exact tables and interactive chart. The generated summary reports mean and standard deviation for waiting time, queue maximums, service counts, queue remainder, average queue lengths, and total queue delay.

The 10-seed experiment produced the following mean total queue delays:

| Scenario | Fixed | Adaptive | Relative change |
|---|---:|---:|---:|
| Balanced | 5271.5 | 3477.0 | +34.03% |
| Unbalanced | 34282.8 | 5194.8 | +84.50% |
| High demand | 92163.2 | 109285.3 | -18.83% |
| Zero traffic | 0.0 | 0.0 | N/A |

The table should be interpreted together with remaining queues. Average waiting time for departed vehicles is incomplete in overload conditions because it does not describe vehicles still waiting at the end of the simulation.

The relative-delay statistic is:

`(fixed - adaptive) / fixed * 100%`

Positive values mean adaptive control produced less total queue delay; negative values mean fixed control performed better. The statistic is set to N/A for fixed total delay of zero.

## 4. Discussion and Limitations

The adaptive rule is responsive to imbalance but is constrained by minimum and maximum green durations. Fixed control is predictable and may be more suitable when demand is stable and balanced. Adaptive control may respond better to temporary queue imbalance, while the clearance intervals reduce usable green time.

This is a coarse educational model. It excludes turns, pedestrian demand, acceleration, downstream capacity, realistic road geometry, and switching costs beyond the stated 3-second clearance. It therefore demonstrates timing tradeoffs but does not establish a real-world control guarantee.
