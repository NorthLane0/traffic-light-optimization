# Intelligent Traffic Light Optimization

This project is a reproducible, discrete-time simulation of one intersection with two conflicting approaches: North-South (NS) and East-West (EW). It compares fixed-time signal control with a rule-based adaptive controller that reacts to queue lengths.

The implementation is intentionally simplified and is **not** designed to control a real intersection. It does not use SUMO, reinforcement learning, cameras, or physics-based road models.

## Problem Statement

Cars arrive independently in two FIFO queues. Only one direction receives a green signal at a time. The baseline alternates between fixed 30-second green phases and 3-second clearance intervals. The adaptive controller uses a 10-second minimum green, a 50-second maximum green, and switches when the opposing queue is at least two vehicles larger or when the active queue is empty and the opposing queue is non-empty.

The project investigates whether queue-reactive adaptation reduces queue delay across balanced, unbalanced, high-demand, and zero-traffic scenarios.

## Simulation Model

```mermaid
flowchart LR
    A[Poisson arrival generator] --> Q[NS and EW FIFO queues]
    Q --> C[Fixed or adaptive controller]
    C --> M[Waiting, service, and queue metrics]
    M --> V[Streamlit tables and Plotly charts]
```

One vehicle may leave an active queue every 2 seconds of green. Arrivals are added before phase processing in each second. Clearance intervals prohibit departures and keep both approaches closed.

Both controllers begin with NS green and receive the exact same pre-generated arrival arrays. The Poisson arrival rate is entered in vehicles per minute and converted to vehicles per second for `numpy.random.default_rng(seed).poisson(...)`.

Waiting time is measured only for vehicles that depart:

`departure time - arrival time`

For fairness and overload diagnostics, the program also reports vehicles remaining after 900 seconds and **total queue delay**:

`sum of NS queue length + sum of EW queue length at the end of every second`

The latter is measured in machine-seconds and includes unserved vehicles.

## Control Algorithms

### Fixed-time controller

1. NS green for 30 seconds.
2. Clearance: both directions closed for 3 seconds.
3. EW green for 30 seconds.
4. Clearance: both directions closed for 3 seconds.
5. Repeat.

### Adaptive controller

1. NS is green initially.
2. Green duration is at least 10 seconds and at most 50 seconds.
3. After the minimum, switch if the opposing queue is at least two vehicles larger than the active queue.
4. Also switch if the active queue is empty and the opposing queue contains vehicles.
5. At 50 seconds, switch regardless of queue lengths.
6. Use the same 3-second clearance interval and 2-second service interval.

The adaptive controller is **rule-based adaptive control**, not AI or reinforcement learning.

## Installation

```bash
pip install -r requirements.txt
```

## Run the demo

```bash
streamlit run app.py
```

Choose NS and EW arrival rates, duration, and seed, then select **Run comparison**. The interface shows queue histories, comparison metrics, invariant accounting, and CSV export.

## Experiments

The predefined scenarios are:

| Scenario | NS arrivals/min | EW arrivals/min |
|---|---:|---:|
| Balanced | 10 | 10 |
| Unbalanced | 18 | 5 |
| High demand | 20 | 20 |
| Zero traffic | 0 | 0 |

For Balanced, Unbalanced, and High demand, run seeds 1 through 10 for 900 seconds. Every seed is shared by both controllers. The experiment script also runs the zero-traffic check.

```bash
python generate_experiment_results.py
```

Generated files are written to `results/`:

- `experiment_results.csv`: all controller results for every scenario and seed
- `experiment_summary.csv`: mean and standard deviation by scenario and controller
- `relative_total_delay_change.csv`: per-seed relative change in total delay
- `relative_delay_summary.csv`: average relative change by scenario
- `scenario_total_delay.html`: interactive Plotly summary chart

Relative total-delay change is calculated as:

`(fixed total delay - adaptive total delay) / fixed total delay * 100%`

It is only calculated when fixed total delay is greater than zero.

## Tests

```bash
python -m unittest discover -s tests -v
```

The tests cover zero traffic, reproducibility, queue/arrival accounting, and overlap prevention.

## Accounting and Limitations

For each direction and controller:

`arrived = served + remaining`

The model tracks no negative queues. The timing convention is explicit and identical for both controllers: arrivals occur, then green service is evaluated; a vehicle is discharged when the green has reached 2-second intervals. Clearance intervals never discharge vehicles.

Limitations include a zero-acceleration FIFO queue, no turns or pedestrians, no road capacity outside the queue, no lost time beyond the specified clearance, and no assumption that adaptive control always improves delay.
