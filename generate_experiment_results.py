from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go

from simulation import generate_arrivals, run_comparison


SCENARIOS = [
    ("Balanced", 10, 10),
    ("Unbalanced", 18, 5),
    ("High demand", 20, 20),
    ("Zero traffic", 0, 0),
]
DURATION_SECONDS = 900
SEEDS = range(1, 11)
OUTPUT_DIR = Path("results")


def relative_change(fixed: float, adaptive: float) -> float | None:
    if fixed == 0:
        return None
    return (fixed - adaptive) / fixed * 100.0


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    repeated_rows = []
    relative_rows = []

    for scenario, ns_rate, ew_rate in SCENARIOS:
        for seed in SEEDS:
            arrivals_ns, arrivals_ew = generate_arrivals(
                DURATION_SECONDS,
                ns_rate,
                ew_rate,
                seed,
            )
            fixed, adaptive = run_comparison(
                arrivals_ns,
                arrivals_ew,
                DURATION_SECONDS,
            )

            fixed_metrics = fixed.metrics()
            adaptive_metrics = adaptive.metrics()

            for controller, result, metrics in (
                ("Fixed", fixed, fixed_metrics),
                ("Adaptive", adaptive, adaptive_metrics),
            ):
                repeated_rows.append(
                    {
                        "scenario": scenario,
                        "seed": seed,
                        "ns_arrivals_per_minute": ns_rate,
                        "ew_arrivals_per_minute": ew_rate,
                        "controller": controller,
                        **metrics,
                    }
                )

            fixed_delay = fixed_metrics["total_delay"]
            adaptive_delay = adaptive_metrics["total_delay"]
            relative_rows.append(
                {
                    "scenario": scenario,
                    "seed": seed,
                    "fixed_total_delay": fixed_delay,
                    "adaptive_total_delay": adaptive_delay,
                    "total_delay_change_percent": relative_change(
                        fixed_delay,
                        adaptive_delay,
                    ),
                }
            )

    repeated = pd.DataFrame(repeated_rows)
    repeated.to_csv(OUTPUT_DIR / "experiment_results.csv", index=False)

    metric_columns = [
        "average_wait_ns_seconds",
        "average_wait_ew_seconds",
        "average_wait_overall_seconds",
        "max_queue_ns",
        "max_queue_ew",
        "served_ns",
        "served_ew",
        "remaining_ns",
        "remaining_ew",
        "average_queue_ns",
        "average_queue_ew",
        "total_delay_ns",
        "total_delay_ew",
        "total_delay",
    ]

    aggregate_rows = []
    for (scenario, controller), group in repeated.groupby(
        ["scenario", "controller"],
        sort=True,
    ):
        row = {"scenario": scenario, "controller": controller}
        for metric in metric_columns:
            values = group[metric].dropna()
            row[f"{metric}_mean"] = float(values.mean()) if len(values) else None
            row[f"{metric}_std"] = float(values.std(ddof=1)) if len(values) > 1 else None
        aggregate_rows.append(row)

    aggregate = pd.DataFrame(aggregate_rows)
    aggregate.to_csv(OUTPUT_DIR / "experiment_summary.csv", index=False)

    relative = pd.DataFrame(relative_rows)
    relative.to_csv(OUTPUT_DIR / "relative_total_delay_change.csv", index=False)

    delay_summary = (
        relative.groupby("scenario", sort=True)["total_delay_change_percent"]
        .agg(["mean", "std"])
        .reset_index()
    )
    delay_summary.to_csv(
        OUTPUT_DIR / "relative_delay_summary.csv",
        index=False,
    )

    fig = go.Figure()
    for controller in ("Fixed", "Adaptive"):
        values = []
        scenarios = []
        for scenario, _, _ in SCENARIOS:
            subset = repeated[
                (repeated["scenario"] == scenario)
                & (repeated["controller"] == controller)
            ]
            values.append(subset["total_delay"].mean())
            scenarios.append(scenario)
        fig.add_trace(
            go.Bar(
                name=controller,
                x=scenarios,
                y=values,
            )
        )
    fig.update_layout(
        title="Mean total queue delay by scenario",
        xaxis_title="Scenario",
        yaxis_title="Machine-seconds",
        barmode="group",
    )
    fig.write_html(
        OUTPUT_DIR / "scenario_total_delay.html",
        include_plotlyjs="cdn",
    )

    print(aggregate.to_string(index=False))
    print("\nRelative total-delay change (fixed to adaptive):")
    print(delay_summary.to_string(index=False))


if __name__ == "__main__":
    main()
