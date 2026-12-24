# Intelligent Traffic Light Optimization

## 1. Objective and Method

This report evaluates fixed-time signal control and rule-based adaptive control at a simplified intersection with two conflicting directions: North-South (NS) and East-West (EW). The study asks whether a controller that reacts to queue lengths reduces vehicle delay, and under which traffic conditions it does or does not.

The model is discrete and runs second by second. Each direction has a FIFO queue of arrival times. Poisson arrivals are generated in advance with `numpy.random.default_rng(seed).poisson(rate / 60)` and passed unchanged to both controllers. One vehicle can leave the active queue every second second of green. A 3-second clearance interval with both directions closed follows every green phase, and no vehicle departs during clearance. Both controllers start with NS green. The adaptive controller is rule-based adaptive control, not AI or reinforcement learning, and this simulation is not intended to control a real intersection.

The comparison uses four 900-second scenarios. Balanced, Unbalanced, and High demand use seeds 1-10; Zero traffic is a correctness check. The same seed and arrival arrays are used for both controllers in every run.

## 2. Control Algorithms

**Fixed-time (baseline):** NS green 30 s, clearance 3 s, EW green 30 s, clearance 3 s, repeat. A direction receives at most 15 departures per green phase, or 15 vehicles per 66 seconds (about 13.6 vehicles/min).

**Adaptive:** minimum green 10 s, maximum green 50 s. After the minimum green, the controller switches if the opposing queue is at least two vehicles larger than the active queue, or if the active queue is empty and the opposing queue is not empty. At 50 s it switches regardless. Clearance and service rules are identical to the baseline. The maximum green limits starvation of the other direction.

Measured quantities:

- average waiting time of departed vehicles: departure time minus arrival time;
- maximum queue length, served vehicles, and remaining queue for each direction;
- average queue length per second;
- total queue delay: sum of both queue lengths at the end of every second (vehicle-seconds);
- relative change: `(fixed - adaptive) / fixed * 100%`, calculated only when the fixed value is positive.

Average waiting time covers departed vehicles only. In overload it can look acceptable while a large queue stays unserved at the end of the run, so remaining queues and total queue delay are reported next to it.

## 3. Experimental Design

| Scenario | NS, veh/min | EW, veh/min | Seeds | Duration |
|---|---:|---:|---|---:|
| Balanced | 10 | 10 | 1-10 | 900 s |
| Unbalanced | 18 | 5 | 1-10 | 900 s |
| High demand | 20 | 20 | 1-10 | 900 s |
| Zero traffic | 0 | 0 | 1-10 | 900 s |

The experiment script `generate_experiment_results.py` writes per-run results, summary statistics (mean and standard deviation), relative changes, and charts to `results/`. All results are kept, including scenarios where adaptive control is worse. For Zero traffic, average waiting time of departed vehicles is reported as `N/A`, and relative change is `N/A` because the fixed total delay is zero.

Automated tests verify the accounting invariant `arrived = served + remaining` for both directions and controllers on random and manual inputs. Queue lengths never become negative, only one direction is green at a time, both controllers start with NS green, and the same seed produces identical arrivals and results. The app also shows the accounting check for the selected run.

## 4. Results

Mean total queue delay over seeds 1-10, in vehicle-seconds (mean +/- standard deviation):

| Scenario | Fixed | Adaptive | Relative change, mean +/- std |
|---|---:|---:|---:|
| Balanced | 5271.5 +/- 1005.9 | 3477.0 +/- 711.5 | +34.03% +/- 6.49 |
| Unbalanced | 34282.8 +/- 8615.7 | 5194.8 +/- 960.6 | +84.50% +/- 2.30 |
| High demand | 92163.2 +/- 13686.1 | 109285.3 +/- 14760.5 | -18.83% +/- 4.54 |
| Zero traffic | 0.0 +/- 0.0 | 0.0 +/- 0.0 | N/A |

Mean metrics by scenario and controller:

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

Chart: `results/scenario_total_delay.html` shows mean total queue delay by scenario. `results/unbalanced_queue_lengths.html` shows queue length over time for the Unbalanced scenario, seed 1.

## 5. Discussion

**Balanced (10/10).** Both controllers keep queues short. Adaptive control lowers total queue delay by 34% and the average wait from 17.84 s to 11.72 s. Under fixed control a vehicle that arrives just after the green phase ends can wait through the clearance and the full 30-second opposing green. Adaptive control ends a green earlier when the opposing queue becomes longer, so waiting time is spread more evenly. The maximum queue falls from about 11 to about 8 vehicles.

**Unbalanced (18/5).** This is the clearest case for adaptation. Fixed control gives NS 30 seconds of green in every 66-second cycle, which is about 13.6 vehicles/min of service capacity against 18 vehicles/min of demand. The NS queue grows to about 75 vehicles, and 72.2 vehicles remain unserved at the end on average. Adaptive control keeps NS green more often because the EW queue stays small, serves 271 NS vehicles instead of 204, and leaves only 4.9 vehicles. Total queue delay falls by 84.5%, from 34283 to 5195 vehicle-seconds. The EW direction is not starved: its average wait rises only from 13.13 s to 18.56 s and its remaining queue stays below one vehicle.

**High demand (20/20).** This scenario intentionally overloads the model. Each direction receives 300 vehicles on average in 900 seconds, while fixed control can serve about 204 vehicles per direction (15 vehicles per 66 s). Both controllers leave large queues. In this case the adaptive controller is worse: total queue delay is 18.8% higher, average wait is 31 s higher, and about 18 more vehicles remain in each queue. The reason is the switching rule under equal demand. Random variation pushes the queue difference to two vehicles soon after the minimum green. The controller then switches near 10 seconds, serves only five vehicles, and spends 3 seconds in clearance. The effective capacity falls to roughly 5 vehicles per 26 seconds per direction, below the fixed-time capacity. The minimum-green constraint limits how often the controller can react, and frequent clearance intervals cost capacity. This negative result is kept in all tables.

**Zero traffic (0/0).** No vehicles arrive for either controller. Served and remaining queues are zero, total delay is zero, and average waiting time is reported as `N/A`. This confirms that the model does not invent vehicles or delay.

**Practical takeaway.** Adaptive control helps when traffic is imbalanced or moderate and queues change slowly relative to the minimum green. Under sustained saturation with equal demand, the threshold rule can switch too often and lose capacity to clearance intervals. A larger minimum green, a hysteresis threshold, or a capacity-aware switch rule could remove this weakness, but such changes are outside the current task.

## 6. Limitations

- The model is a coarse educational abstraction. It excludes turns, pedestrians, acceleration and deceleration, downstream capacity, real road geometry, and switching costs beyond the stated 3-second clearance.
- Arrivals are independent Poisson processes. Real traffic is often platooned and time-varying.
- The adaptive controller is a simple rule-based controller. It does not predict demand, and it does not guarantee lower delay in all conditions.
- Results depend on the selected rates, random seed, and fixed parameters: 30/3/10/50 seconds, queue difference of 2 vehicles, and a 2-second service interval.
- The "average wait" metric covers departed vehicles only and must be read together with remaining queues and total queue delay.

## 7. Reproducibility

```bash
pip install -r requirements.txt
streamlit run app.py                   # interactive demo
python generate_experiment_results.py  # regenerate all tables and charts in results/
python -m unittest discover -s tests -v
```

All results above are produced by `python generate_experiment_results.py` with seeds 1-10 and a 900-second simulation.
