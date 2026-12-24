# Experiment Summary

Each scenario uses seeds 1-10 and a 900-second simulation. Both controllers receive the same arrival arrays for every seed. `N/A` marks an undefined value (no data or division by zero).

| Scenario | NS/min | EW/min | Fixed total delay, mean +/- std | Adaptive total delay, mean +/- std | Relative delay change, mean |
|---|---:|---:|---:|---:|---:|
| Balanced | 10 | 10 | 5271.5 +/- 1005.9 | 3477.0 +/- 711.5 | +34.03% |
| Unbalanced | 18 | 5 | 34282.8 +/- 8615.7 | 5194.8 +/- 960.6 | +84.50% |
| High demand | 20 | 20 | 92163.2 +/- 13686.1 | 109285.3 +/- 14760.5 | -18.83% |
| Zero traffic | 0 | 0 | 0.0 +/- 0.0 | 0.0 +/- 0.0 | N/A |

Relative delay change is `(fixed - adaptive) / fixed * 100%`. A positive value means adaptive control gave less total queue delay. A negative value means fixed control gave less delay. In the High demand scenario adaptive control is worse; this result is kept.

Average waiting time of departed vehicles is N/A for Zero traffic.

## Files

- `experiment_results.csv`: all controller metrics for every scenario and seed
- `experiment_summary.csv`: mean and standard deviation by scenario and controller
- `relative_total_delay_change.csv`: relative change for every seed
- `relative_delay_summary.csv`: mean and standard deviation of relative change
- `scenario_total_delay.html`: chart of mean total queue delay by scenario
- `unbalanced_queue_lengths.html`: queue length over time, Unbalanced, seed 1

## Key metrics by scenario (mean over seeds)

| Scenario | Controller | Avg wait departed (s) | Max queue NS/EW | Served NS/EW | Remaining NS/EW | Avg queue NS/EW |
|---|---|---:|---:|---:|---:|---:|
| Balanced | Fixed | 17.84 | 10.9 / 11.0 | 144.1 / 145.9 | 2.4 / 3.3 | 2.73 / 3.13 |
| Balanced | Adaptive | 11.72 | 7.9 / 7.7 | 145.2 / 147.2 | 1.3 / 2.0 | 1.92 / 1.94 |
| Unbalanced | Fixed | 93.64 | 75.3 / 6.6 | 204.0 / 72.0 | 72.2 / 0.3 | 37.04 / 1.05 |
| Unbalanced | Adaptive | 14.91 | 12.8 / 6.4 | 271.3 / 71.5 | 4.9 / 0.8 | 4.29 / 1.49 |
| High demand | Fixed | 154.62 | 105.3 / 100.3 | 204.5 / 199.0 | 103.5 / 99.2 | 52.48 / 49.92 |
| High demand | Adaptive | 183.00 | 122.0 / 122.6 | 186.6 / 176.7 | 121.4 / 121.5 | 60.77 / 60.66 |
| Zero traffic | Fixed | N/A | 0.0 / 0.0 | 0.0 / 0.0 | 0.0 / 0.0 | 0.00 / 0.00 |
| Zero traffic | Adaptive | N/A | 0.0 / 0.0 | 0.0 / 0.0 | 0.0 / 0.0 | 0.00 / 0.00 |
