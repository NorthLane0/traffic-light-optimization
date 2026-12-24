# Intelligent Traffic Light Optimization

This project is a reproducible, discrete-time simulation of one intersection with two conflicting approaches: North-South (NS) and East-West (EW). It compares fixed-time signal control with a rule-based adaptive controller that reacts to queue lengths.

The implementation is intentionally simplified and is **not** designed to control a real intersection. It does not use SUMO, reinforcement learning, cameras, or physics-based road models.

## Preview

![Intelligent Traffic Light Optimization dashboard](results/project_3_traffic_light_optimization.png)

## Project roadmap

![Intelligent Traffic Light Optimization architecture roadmap](results/roadmap_3_traffic_light_optimization_en.png)

## Problem Statement

Cars arrive independently in two FIFO queues. Only one direction receives a green signal at a time. The baseline alternates between fixed 30-second green phases and 3-second clearance intervals. The adaptive controller uses a 10-second minimum green, a 50-second maximum green, and switches when the opposing queue is at least two vehicles larger or when the active queue is empty and the opposing queue is non-empty.

The project investigates whether queue-reactive adaptation reduces queue delay across balanced, unbalanced, high-demand, and zero-traffic scenarios. The goal is a comparison, not a guarantee that adaptive control is always better.

## Simulation Model

```mermaid
flowchart LR
    A[Arrival generator] --> Q[NS and EW FIFO queues]
    Q --> C[Fixed or adaptive controller]
    C --> M[Metrics]
```

Text form: `Arrival generator -> Queues -> Controller -> Metrics`.

- Two directions: NS and EW. Both controllers start with NS green.
- Arrivals are generated before the run: `numpy.random.default_rng(seed).poisson(rate_per_minute / 60)` for each second of each direction. The same arrays are passed to both controllers.
- Each vehicle arrival time is stored in a `collections.deque` (one FIFO queue per direction).
- One vehicle departs from the active queue on every second second of green (interval 2 s). Clearance intervals serve no vehicles.
- Clearance interval: 3 seconds, both directions closed.
- Default duration: 900 seconds.
- Step order, identical for both controllers:
  1. Add arrivals for the current second.
  2. Process the phase: serve the active queue on 2-second intervals in green, or advance the clearance timer.
  3. Save phase and queue history for the current second. The history stores the phase that controls that second.

## Control Algorithms

### Fixed-time controller (baseline)

1. NS green for 30 seconds.
2. Clearance: both directions closed for 3 seconds.
3. EW green for 30 seconds.
4. Clearance: both directions closed for 3 seconds.
5. Repeat.

### Adaptive controller

The adaptive controller is **rule-based adaptive control**, not AI or reinforcement learning.

1. NS is green initially.
2. Green lasts at least 10 seconds.
3. After the minimum green, switch if the opposing queue is at least two vehicles larger than the active queue (`opposing >= active + 2`).
4. Also switch after the minimum if the active queue is empty and the opposing queue is not empty.
5. At 50 seconds, switch regardless of queue lengths. The maximum green limits starvation.
6. Use the same 3-second clearance interval and 2-second service interval as the fixed controller.

Both controllers use one shared simulation loop in `simulation.py`; only the switch rule differs.

## Metrics

- **Average waiting time** of departed vehicles: `departure time - arrival time`. It is `N/A` when no vehicle departs (zero traffic). This metric alone can mislead in overload, because it ignores vehicles still waiting.
- **Maximum queue** for each direction and the maximum total queue, in vehicles.
- **Served vehicles** for each direction.
- **Remaining queue** at the end of the simulation, for each direction.
- **Average queue length** over all seconds, for each direction.
- **Total queue delay**: `sum(NS queue + EW queue)` at the end of every second, in vehicle-seconds. It includes unserved vehicles.
- **Relative change**: `(fixed - adaptive) / fixed * 100%`, only when the fixed value is greater than zero. Positive means adaptive control gave a smaller value.

Accounting invariant for each direction and controller: `arrived = served + remaining`.

## Project Structure

```text
simulation.py                   arrival generation, queues, both controllers, metrics
app.py                          Streamlit interface and Plotly charts
generate_experiment_results.py  runs the predefined experiments and writes results/
requirements.txt                dependencies
tests/test_simulation.py        automated checks
results/                        CSV files, tables, HTML charts
REPORT.md                       short report (2-3 pages)
README.md                       this file
```

## Installation

```bash
pip install -r requirements.txt
```

## Run the app

```bash
streamlit run app.py
```

Set the NS and EW arrival rates (vehicles per minute), duration, and random seed in the sidebar, then select **Run comparison**. The interface shows:

- comparison table with the relative change;
- queue length over time for both controllers and both directions;
- bar chart of key metrics;
- final phase and accounting check;
- **Download comparison CSV** button.

The app opens in the browser at `http://localhost:8501`.

## Experimental Design

The predefined scenarios are:

| Scenario | NS arrivals/min | EW arrivals/min |
|---|---:|---:|
| Balanced | 10 | 10 |
| Unbalanced | 18 | 5 |
| High demand | 20 | 20 |
| Zero traffic | 0 | 0 |

Balanced, Unbalanced, and High demand are run for seeds 1-10, 900 seconds each. Zero traffic is a correctness check and is also run for seeds 1-10. Every seed is shared by both controllers. The script reports mean and standard deviation of all metrics and keeps negative results where adaptive control is worse.

```bash
python generate_experiment_results.py
```

Generated files in `results/`:

- `experiment_results.csv`: all controller metrics for every scenario and seed
- `experiment_summary.csv`: mean and standard deviation by scenario and controller
- `relative_total_delay_change.csv`: relative change in total delay for every seed
- `relative_delay_summary.csv`: mean and standard deviation of the relative change
- `experiment_report.md`: scenario table and key metrics table
- `scenario_total_delay.html`: chart of mean total queue delay by scenario
- `unbalanced_queue_lengths.html`: queue length over time for Unbalanced, seed 1

## Results

Mean total queue delay over seeds 1-10 (vehicle-seconds):

| Scenario | Fixed | Adaptive | Relative change |
|---|---:|---:|---:|
| Balanced | 5271.5 +/- 1005.9 | 3477.0 +/- 711.5 | +34.03% |
| Unbalanced | 34282.8 +/- 8615.7 | 5194.8 +/- 960.6 | +84.50% |
| High demand | 92163.2 +/- 13686.1 | 109285.3 +/- 14760.5 | -18.83% |
| Zero traffic | 0.0 +/- 0.0 | 0.0 +/- 0.0 | N/A |

Mean waiting time of departed vehicles (seconds):

| Scenario | Fixed | Adaptive |
|---|---:|---:|
| Balanced | 17.84 | 11.72 |
| Unbalanced | 93.64 | 14.91 |
| High demand | 154.62 | 183.00 |
| Zero traffic | N/A | N/A |

Observations:

- **Balanced:** adaptive control lowers total queue delay by about 34%. Under fixed control, vehicles wait through the full opposing green phase; adaptive control ends a green phase sooner when the other queue is longer.
- **Unbalanced:** adaptive control lowers total queue delay by about 85% and leaves far fewer NS vehicles unserved (4.9 vs 72.2 on average). Fixed control gives NS only 30 seconds of green in every 66 seconds, so the queue grows.
- **High demand:** both controllers are overloaded. Adaptive control is **worse** by about 19% and leaves more vehicles in both queues. With equal high demand, queue differences cross the two-vehicle threshold soon after the minimum green, so adaptive control switches near the 10-second minimum and spends more time in clearance. Total capacity drops below the fixed-time capacity. Averages of departed vehicles hide much of this effect; remaining queues and total queue delay show it.
- **Zero traffic:** no vehicles, no delay, waiting time is N/A.

The bar chart is in `results/scenario_total_delay.html`; queue dynamics are in `results/unbalanced_queue_lengths.html`. Full tables are in `results/experiment_report.md` and the CSV files.

## Tests

```bash
python -m unittest discover -s tests -v
```

The tests cover:

- zero traffic: no vehicles, no delay, waiting time is N/A;
- accounting `arrived = served + remaining`, non-negative queues, reproducibility with the same seed;
- no simultaneous green, both controllers start with NS;
- fixed-time manual example (30 s green, 3 s clearance, service every 2 s);
- clearance blocks service;
- adaptive minimum green and early switch rule;
- adaptive holds green below the two-vehicle difference threshold;
- adaptive maximum green forces a switch.

## Limitations

- The model is a coarse educational abstraction. It excludes turns, pedestrians, acceleration, downstream capacity, real road geometry, and switching costs beyond the stated 3-second clearance.
- Arrivals are independent Poisson processes. Real traffic is often platooned and time-varying.
- The adaptive rule is a simple threshold rule. It does not predict demand and does not always beat fixed-time control.
- Results depend on the chosen rates, the seed, and the fixed parameters (30/3/10/50 seconds, queue difference 2, service interval 2 seconds).
