import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from simulation import generate_arrivals, run_comparison


st.set_page_config(
    page_title="Intelligent Traffic Light Optimization",
    page_icon="🚦",
    layout="wide",
)


@st.cache_data(show_spinner=False)
def run_scenario(
    duration_seconds: int,
    ns_rate: int,
    ew_rate: int,
    seed: int,
):
    arrivals_ns, arrivals_ew = generate_arrivals(
        duration_seconds,
        ns_rate,
        ew_rate,
        seed,
    )
    fixed, adaptive = run_comparison(
        arrivals_ns,
        arrivals_ew,
        duration_seconds,
    )
    return fixed, adaptive, int(arrivals_ns.sum()), int(arrivals_ew.sum())


st.title("Intelligent Traffic Light Optimization")
st.caption(
    "A discrete, rule-based comparison of fixed-time and adaptive traffic-light control."
)

with st.sidebar:
    st.header("Simulation settings")
    ns_rate = st.slider("NS arrival rate (vehicles/min)", 0, 40, 10)
    ew_rate = st.slider("EW arrival rate (vehicles/min)", 0, 40, 10)
    duration = st.number_input(
        "Duration (seconds)",
        min_value=60,
        max_value=3600,
        value=900,
        step=60,
    )
    seed = st.number_input("Random seed", min_value=0, max_value=999999, value=1)
    run_button = st.button("Run comparison", type="primary", use_container_width=True)

if run_button or "run_params" not in st.session_state:
    st.session_state["run_params"] = (int(duration), int(ns_rate), int(ew_rate), int(seed))

run_duration, run_ns_rate, run_ew_rate, run_seed = st.session_state["run_params"]
fixed, adaptive, arrival_ns, arrival_ew = run_scenario(
    run_duration,
    run_ns_rate,
    run_ew_rate,
    run_seed,
)

st.caption(
    f"Showing results for NS = {run_ns_rate}/min, EW = {run_ew_rate}/min, "
    f"duration = {run_duration} s, seed = {run_seed}."
)

fixed_metrics = fixed.metrics()
adaptive_metrics = adaptive.metrics()

labels = {
    "average_wait_ns_seconds": "Average NS wait (departed)",
    "average_wait_ew_seconds": "Average EW wait (departed)",
    "average_wait_overall_seconds": "Average wait (departed)",
    "max_queue_ns": "Max NS queue",
    "max_queue_ew": "Max EW queue",
    "served_ns": "Served NS",
    "served_ew": "Served EW",
    "remaining_ns": "Remaining NS",
    "remaining_ew": "Remaining EW",
    "average_queue_ns": "Average NS queue",
    "average_queue_ew": "Average EW queue",
    "total_delay_ns": "NS total queue delay",
    "total_delay_ew": "EW total queue delay",
    "total_delay": "Total queue delay",
}

rows = []
for key, label in labels.items():
    fixed_value = fixed_metrics[key]
    adaptive_value = adaptive_metrics[key]
    relative = None
    if (
        fixed_value is not None
        and fixed_value > 0
        and adaptive_value is not None
    ):
        relative = (float(fixed_value) - float(adaptive_value)) / float(fixed_value) * 100
    rows.append(
        {
            "Metric": label,
            "Fixed": fixed_value,
            "Adaptive": adaptive_value,
            "Adaptive vs fixed (%)": relative,
        }
    )

metrics_df = pd.DataFrame(rows)

st.subheader("Comparison")
st.dataframe(
    metrics_df.style.format(
        {
            "Fixed": lambda x: "N/A" if x is None else f"{x:.2f}",
            "Adaptive": lambda x: "N/A" if x is None else f"{x:.2f}",
            "Adaptive vs fixed (%)": lambda x: "N/A" if x is None else f"{x:+.2f}",
        }
    ),
    use_container_width=True,
    hide_index=True,
)
st.caption(
    "Average wait covers departed vehicles only. Use remaining queues and total "
    "queue delay (vehicle-seconds) to judge overload. Relative change is N/A when "
    "the fixed value is zero or missing."
)

csv_bytes = metrics_df.to_csv(index=False).encode("utf-8")
st.download_button(
    "Download comparison CSV",
    data=csv_bytes,
    file_name=f"traffic_comparison_ns{run_ns_rate}_ew{run_ew_rate}_seed_{run_seed}.csv",
    mime="text/csv",
)

col1, col2 = st.columns(2)

with col1:
    st.subheader("Queue length over time")
    fig_queue = go.Figure()
    for trace_name, values, color, dash in (
        ("Fixed NS", fixed.queue_history_ns, "#1f77b4", "solid"),
        ("Fixed EW", fixed.queue_history_ew, "#ff7f0e", "dash"),
        ("Adaptive NS", adaptive.queue_history_ns, "#2ca02c", "solid"),
        ("Adaptive EW", adaptive.queue_history_ew, "#d62728", "dash"),
    ):
        fig_queue.add_trace(
            go.Scatter(
                x=list(range(run_duration)),
                y=values,
                name=trace_name,
                line=dict(dash=dash, color=color),
            )
        )
    fig_queue.update_layout(
        xaxis_title="Simulation time (seconds)",
        yaxis_title="Vehicles in queue",
        legend=dict(orientation="h"),
        height=430,
    )
    st.plotly_chart(fig_queue, use_container_width=True)

with col2:
    st.subheader("Key metric comparison")
    chart_labels = [
        "Max NS queue",
        "Max EW queue",
        "Remaining NS",
        "Remaining EW",
        "Average NS queue",
        "Average EW queue",
        "Total queue delay",
    ]
    chart_df = metrics_df[metrics_df["Metric"].isin(chart_labels)].copy()
    fig_metrics = go.Figure(
        data=[
            go.Bar(
                name="Fixed",
                x=chart_df["Metric"],
                y=chart_df["Fixed"],
            ),
            go.Bar(
                name="Adaptive",
                x=chart_df["Metric"],
                y=chart_df["Adaptive"],
            ),
        ]
    )
    fig_metrics.update_layout(
        barmode="group",
        yaxis_title="Value (vehicles or vehicle-seconds)",
        height=430,
        margin=dict(b=100),
    )
    st.plotly_chart(fig_metrics, use_container_width=True)

st.subheader("Phase overview")
phase_col1, phase_col2 = st.columns(2)
with phase_col1:
    st.metric("Fixed final phase", fixed.phase_history[-1].replace("_", " "))
with phase_col2:
    st.metric("Adaptive final phase", adaptive.phase_history[-1].replace("_", " "))

st.subheader("Accounting check")
fixed_ns = fixed_metrics["served_ns"] + fixed_metrics["remaining_ns"]
fixed_ew = fixed_metrics["served_ew"] + fixed_metrics["remaining_ew"]
adaptive_ns = adaptive_metrics["served_ns"] + adaptive_metrics["remaining_ns"]
adaptive_ew = adaptive_metrics["served_ew"] + adaptive_metrics["remaining_ew"]

accounting_df = pd.DataFrame(
    [
        ["Fixed", "NS", arrival_ns, fixed_metrics["served_ns"], fixed_metrics["remaining_ns"], fixed_ns],
        ["Fixed", "EW", arrival_ew, fixed_metrics["served_ew"], fixed_metrics["remaining_ew"], fixed_ew],
        ["Adaptive", "NS", arrival_ns, adaptive_metrics["served_ns"], adaptive_metrics["remaining_ns"], adaptive_ns],
        ["Adaptive", "EW", arrival_ew, adaptive_metrics["served_ew"], adaptive_metrics["remaining_ew"], adaptive_ew],
    ],
    columns=[
        "Controller",
        "Direction",
        "Arrived",
        "Served",
        "Remaining",
        "Served + remaining",
    ],
)
accounting_df["Accounting OK"] = (
    accounting_df["Arrived"] == accounting_df["Served + remaining"]
)
st.dataframe(accounting_df, use_container_width=True, hide_index=True)
