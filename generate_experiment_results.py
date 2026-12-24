"""Run the predefined experiments and write tables and charts to results/."""

from pathlib import Path

import pandas as pd
import plotly.graph_objects as go

from simulation import SimulationResult, generate_arrivals, run_comparison


SCENARIOS = [
    ("Balanced", 10, 10),
    ("Unbalanced", 18, 5),
    ("High demand", 20, 20),
    ("Zero traffic", 0, 0),
]
DURATION_SECONDS = 900
SEEDS = range(1, 11)
OUTPUT_DIR = Path("results")

METRIC_COLUMNS = [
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


def relative_change(
    fixed: float | None,
    adaptive: float | None,
) -> float | None:
    """Return (fixed - adaptive) / fixed * 100, or None when undefined."""
    if fixed is None or adaptive is None or fixed <= 0:
        return None
    return (fixed - adaptive) / fixed * 100.0


def _or_na(value):
    return "N/A" if value is None or pd.isna(value) else value


def _queue_chart(fixed, adaptive: SimulationResult, duration: int) -> go.Figure:
    fig = go.Figure()
    for result, label, color in (
        (fixed, "Fixed", "#1f77b4"),
        (adaptive, "Adaptive", "#2ca02c"),
    ):
        fig.add_trace(
            go.Scatter(
                x=list(range(duration)),
                y=result.queue_history_ns,
                name=f"{label} NS",
                line=dict(dash="solid", color=color),
            )
        )
        fig.add_trace(
            go.Scatter(
                x=list(range(duration)),
                y=result.queue_history_ew,
                name=f"{label} EW",
                line=dict(dash="dash", color=color),
            )
        )
    fig.update_layout(
        title="Unbalanced scenario (seed 1): queue length over time",
        xaxis_title="Simulation time (seconds)",
        yaxis_title="Vehicles in queue",
        legend=dict(orientation="h"),
    )
    return fig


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

            for controller, metrics in (
                ("Fixed", fixed_metrics),
                ("Adaptive", adaptive_metrics),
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

            relative_rows.append(
                {
                    "scenario": scenario,
                    "seed": seed,
                    "fixed_total_delay": fixed_metrics["total_delay"],
                    "adaptive_total_delay": adaptive_metrics["total_delay"],
                    "total_delay_change_percent": relative_change(
                        fixed_metrics["total_delay"],
                        adaptive_metrics["total_delay"],
                    ),
                }
            )

    repeated = pd.DataFrame(repeated_rows)
    repeated.to_csv(OUTPUT_DIR / "experiment_results.csv", index=False)

    aggregate_rows = []
    for (scenario, controller), group in repeated.groupby(
        ["scenario", "controller"],
        sort=True,
    ):
        row = {"scenario": scenario, "controller": controller}
        for metric in METRIC_COLUMNS:
            values = group[metric].dropna()
            row[f"{metric}_mean"] = float(values.mean()) if len(values) else "N/A"
            row[f"{metric}_std"] = (
                float(values.std(ddof=1)) if len(values) > 1 else "N/A"
            )
        aggregate_rows.append(row)

    aggregate = pd.DataFrame(aggregate_rows)
    aggregate.to_csv(OUTPUT_DIR / "experiment_summary.csv", index=False)

    relative = pd.DataFrame(relative_rows)
    relative_out = relative.copy()
    relative_out["total_delay_change_percent"] = relative_out[
        "total_delay_change_percent"
    ].map(_or_na)
    relative_out.to_csv(
        OUTPUT_DIR / "relative_total_delay_change.csv",
        index=False,
    )

    delay_summary = (
        relative.groupby("scenario", sort=True)["total_delay_change_percent"]
        .agg(["mean", "std"])
        .reindex([scenario for scenario, _, _ in SCENARIOS])
        .reset_index()
    )
    delay_summary_out = delay_summary.copy()
    for column in ("mean", "std"):
        delay_summary_out[column] = delay_summary_out[column].map(_or_na)
    delay_summary_out.to_csv(
        OUTPUT_DIR / "relative_delay_summary.csv",
        index=False,
    )

    fig = go.Figure()
    for controller in ("Fixed", "Adaptive"):
        fig.add_trace(
            go.Bar(
                name=controller,
                x=[scenario for scenario, _, _ in SCENARIOS],
                y=[
                    repeated.loc[
                        (repeated["scenario"] == scenario)
                        & (repeated["controller"] == controller),
                        "total_delay",
                    ].mean()
                    for scenario, _, _ in SCENARIOS
                ],
            )
        )
    fig.update_layout(
        title="Mean total queue delay by scenario (seeds 1-10)",
        xaxis_title="Scenario",
        yaxis_title="Vehicle-seconds",
        barmode="group",
    )
    fig.write_html(
        OUTPUT_DIR / "scenario_total_delay.html",
        include_plotlyjs="cdn",
    )

    sample_ns, sample_ew = generate_arrivals(
        DURATION_SECONDS,
        18,
        5,
        1,
    )
    sample_fixed, sample_adaptive = run_comparison(
        sample_ns,
        sample_ew,
        DURATION_SECONDS,
    )
    _queue_chart(sample_fixed, sample_adaptive, DURATION_SECONDS).write_html(
        OUTPUT_DIR / "unbalanced_queue_lengths.html",
        include_plotlyjs="cdn",
    )

    lines = [
        "# Experiment Summary",
        "",
        "Each scenario uses seeds 1-10 and a 900-second simulation. "
        "Both controllers receive the same arrival arrays for every seed. "
        "`N/A` marks an undefined value (no data or division by zero).",
        "",
        "| Scenario | NS/min | EW/min | Fixed total delay, mean +/- std | "
        "Adaptive total delay, mean +/- std | Relative delay change, mean |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for scenario, ns_rate, ew_rate in SCENARIOS:
        row_parts = [f"| {scenario} | {ns_rate} | {ew_rate} "]
        for controller in ("Fixed", "Adaptive"):
            subset = repeated.loc[
                (repeated["scenario"] == scenario)
                & (repeated["controller"] == controller),
                "total_delay",
            ]
            row_parts.append(f"| {subset.mean():.1f} +/- {subset.std(ddof=1):.1f} ")
        rel = relative.loc[
            relative["scenario"] == scenario,
            "total_delay_change_percent",
        ]
        if rel.notna().any():
            row_parts.append(f"| {rel.mean():+.2f}% |")
        else:
            row_parts.append("| N/A |")
        lines.append("".join(row_parts))

    lines += [
        "",
        "Relative delay change is `(fixed - adaptive) / fixed * 100%`. "
        "A positive value means adaptive control gave less total queue delay. "
        "A negative value means fixed control gave less delay. "
        "In the High demand scenario adaptive control is worse; this result is kept.",
        "",
        "Average waiting time of departed vehicles is N/A for Zero traffic.",
        "",
        "## Files",
        "",
        "- `experiment_results.csv`: all controller metrics for every scenario and seed",
        "- `experiment_summary.csv`: mean and standard deviation by scenario and controller",
        "- `relative_total_delay_change.csv`: relative change for every seed",
        "- `relative_delay_summary.csv`: mean and standard deviation of relative change",
        "- `scenario_total_delay.html`: chart of mean total queue delay by scenario",
        "- `unbalanced_queue_lengths.html`: queue length over time, Unbalanced, seed 1",
        "",
        "## Key metrics by scenario (mean over seeds)",
        "",
        "| Scenario | Controller | Avg wait departed (s) | Max queue NS/EW | "
        "Served NS/EW | Remaining NS/EW | Avg queue NS/EW |",
        "|---|---|---:|---:|---:|---:|---:|",
    ]
    for scenario, _, _ in SCENARIOS:
        for controller in ("Fixed", "Adaptive"):
            group = repeated.loc[
                (repeated["scenario"] == scenario)
                & (repeated["controller"] == controller)
            ]
            wait = group["average_wait_overall_seconds"].mean()
            wait_text = "N/A" if pd.isna(wait) else f"{wait:.2f}"
            lines.append(
                f"| {scenario} | {controller} | {wait_text} "
                f"| {group['max_queue_ns'].mean():.1f} / {group['max_queue_ew'].mean():.1f} "
                f"| {group['served_ns'].mean():.1f} / {group['served_ew'].mean():.1f} "
                f"| {group['remaining_ns'].mean():.1f} / {group['remaining_ew'].mean():.1f} "
                f"| {group['average_queue_ns'].mean():.2f} / {group['average_queue_ew'].mean():.2f} |"
            )
    lines.append("")

    (OUTPUT_DIR / "experiment_report.md").write_text(
        "\n".join(lines),
        encoding="utf-8",
    )

    print("Mean total delay and relative change by scenario:")
    for scenario, _, _ in SCENARIOS:
        for controller in ("Fixed", "Adaptive"):
            subset = repeated.loc[
                (repeated["scenario"] == scenario)
                & (repeated["controller"] == controller),
                "total_delay",
            ]
            print(
                f"{scenario:>13} {controller:>9}: "
                f"{subset.mean():.1f} +/- {subset.std(ddof=1):.1f}"
            )
        row = delay_summary_out.loc[delay_summary_out["scenario"] == scenario].iloc[0]
        rel_text = (
            "N/A"
            if row["mean"] == "N/A"
            else f"{row['mean']:+.2f}% +/- {row['std']:.2f}"
        )
        print(f"{scenario:>13} relative change: {rel_text}")


if __name__ == "__main__":
    main()
