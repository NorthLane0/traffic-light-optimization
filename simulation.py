"""Discrete-time simulation of one two-direction intersection.

The module builds Poisson arrival arrays, runs both controllers on the same
arrivals, and calculates queue and waiting-time metrics.
"""

from collections import deque
from dataclasses import dataclass
from typing import Deque, Dict, List, Tuple

import numpy as np


FIXED_GREEN_SECONDS = 30
CLEARANCE_SECONDS = 3
ADAPTIVE_MIN_GREEN_SECONDS = 10
ADAPTIVE_MAX_GREEN_SECONDS = 50
SERVICE_INTERVAL_SECONDS = 2
ADAPTIVE_QUEUE_DIFFERENCE = 2

NS = "NS"
EW = "EW"
CLEARANCE_PHASE = "CLEARANCE"


@dataclass
class SimulationResult:
    controller: str
    queue_history_ns: List[int]
    queue_history_ew: List[int]
    total_queue_history: List[int]
    phase_history: List[str]
    waits_ns: List[int]
    waits_ew: List[int]

    def metrics(self) -> Dict[str, float | int | None]:
        wait_ns = np.asarray(self.waits_ns, dtype=float)
        wait_ew = np.asarray(self.waits_ew, dtype=float)
        all_waits = np.concatenate((wait_ns, wait_ew))
        queue_ns = np.asarray(self.queue_history_ns)
        queue_ew = np.asarray(self.queue_history_ew)

        return {
            "controller": self.controller,
            "average_wait_ns_seconds": float(wait_ns.mean()) if wait_ns.size else None,
            "average_wait_ew_seconds": float(wait_ew.mean()) if wait_ew.size else None,
            "average_wait_overall_seconds": float(all_waits.mean()) if all_waits.size else None,
            "max_queue_ns": int(queue_ns.max()),
            "max_queue_ew": int(queue_ew.max()),
            "served_ns": int(wait_ns.size),
            "served_ew": int(wait_ew.size),
            "remaining_ns": int(queue_ns[-1]),
            "remaining_ew": int(queue_ew[-1]),
            "average_queue_ns": float(queue_ns.mean()),
            "average_queue_ew": float(queue_ew.mean()),
            "total_delay_ns": int(queue_ns.sum()),
            "total_delay_ew": int(queue_ew.sum()),
            "total_delay": int(sum(self.total_queue_history)),
        }


def generate_arrivals(
    duration_seconds: int,
    ns_arrivals_per_minute: float,
    ew_arrivals_per_minute: float,
    seed: int,
) -> Tuple[np.ndarray, np.ndarray]:
    """Generate per-second Poisson arrivals for both directions."""
    rng = np.random.default_rng(seed)
    ns = rng.poisson(ns_arrivals_per_minute / 60.0, size=duration_seconds)
    ew = rng.poisson(ew_arrivals_per_minute / 60.0, size=duration_seconds)
    return ns.astype(int), ew.astype(int)


def validate_arrivals(
    arrivals_ns: np.ndarray,
    arrivals_ew: np.ndarray,
    duration_seconds: int,
) -> None:
    if duration_seconds <= 0:
        raise ValueError("Duration must be positive.")
    if len(arrivals_ns) != duration_seconds or len(arrivals_ew) != duration_seconds:
        raise ValueError("Arrival arrays must contain exactly duration_seconds entries.")
    if np.any(arrivals_ns < 0) or np.any(arrivals_ew < 0):
        raise ValueError("Arrival counts cannot be negative.")


def other_direction(direction: str) -> str:
    return EW if direction == NS else NS


def _should_switch_fixed(
    phase_elapsed: int,
    queues: Dict[str, Deque[int]],
    active_direction: str,
) -> bool:
    return phase_elapsed >= FIXED_GREEN_SECONDS


def _should_switch_adaptive(
    phase_elapsed: int,
    queues: Dict[str, Deque[int]],
    active_direction: str,
) -> bool:
    if phase_elapsed >= ADAPTIVE_MAX_GREEN_SECONDS:
        return True
    if phase_elapsed < ADAPTIVE_MIN_GREEN_SECONDS:
        return False

    active_queue = len(queues[active_direction])
    opposing_queue = len(queues[other_direction(active_direction)])
    return (
        opposing_queue >= active_queue + ADAPTIVE_QUEUE_DIFFERENCE
        or (active_queue == 0 and opposing_queue > 0)
    )


def _simulate(
    arrivals_ns: np.ndarray,
    arrivals_ew: np.ndarray,
    duration_seconds: int,
    controller: str,
    should_switch,
) -> SimulationResult:
    """Run one controller. Both controllers share this exact loop.

    Timing per second: add arrivals, process the active phase and possible
    service, save phase and queue history. A vehicle departs only on every
    second green second, after the phase clock is incremented. Clearance
    intervals serve no vehicles.
    """
    validate_arrivals(arrivals_ns, arrivals_ew, duration_seconds)
    queues: Dict[str, Deque[int]] = {NS: deque(), EW: deque()}
    waits: Dict[str, List[int]] = {NS: [], EW: []}

    queue_history_ns: List[int] = []
    queue_history_ew: List[int] = []
    total_queue_history: List[int] = []
    phase_history: List[str] = []

    active_direction = NS
    state = f"{NS}_GREEN"
    phase_elapsed = 0

    for second in range(duration_seconds):
        for direction, arrivals in ((NS, arrivals_ns), (EW, arrivals_ew)):
            count = int(arrivals[second])
            if count:
                queues[direction].extend([second] * count)

        # History uses the phase that controls this second.
        phase_history.append(state)

        if state == CLEARANCE_PHASE:
            phase_elapsed += 1
            if phase_elapsed >= CLEARANCE_SECONDS:
                active_direction = other_direction(active_direction)
                state = f"{active_direction}_GREEN"
                phase_elapsed = 0
        else:
            phase_elapsed += 1
            if (
                phase_elapsed % SERVICE_INTERVAL_SECONDS == 0
                and queues[active_direction]
            ):
                arrival_time = queues[active_direction].popleft()
                waits[active_direction].append(second - arrival_time)
            if should_switch(phase_elapsed, queues, active_direction):
                state = CLEARANCE_PHASE
                phase_elapsed = 0

        ns_length = len(queues[NS])
        ew_length = len(queues[EW])
        queue_history_ns.append(ns_length)
        queue_history_ew.append(ew_length)
        total_queue_history.append(ns_length + ew_length)

    return SimulationResult(
        controller=controller,
        queue_history_ns=queue_history_ns,
        queue_history_ew=queue_history_ew,
        total_queue_history=total_queue_history,
        phase_history=phase_history,
        waits_ns=waits[NS],
        waits_ew=waits[EW],
    )


def run_fixed_time(
    arrivals_ns: np.ndarray,
    arrivals_ew: np.ndarray,
    duration_seconds: int,
) -> SimulationResult:
    return _simulate(
        arrivals_ns,
        arrivals_ew,
        duration_seconds,
        controller="Fixed",
        should_switch=_should_switch_fixed,
    )


def run_adaptive(
    arrivals_ns: np.ndarray,
    arrivals_ew: np.ndarray,
    duration_seconds: int,
) -> SimulationResult:
    return _simulate(
        arrivals_ns,
        arrivals_ew,
        duration_seconds,
        controller="Adaptive",
        should_switch=_should_switch_adaptive,
    )


def run_comparison(
    arrivals_ns: np.ndarray,
    arrivals_ew: np.ndarray,
    duration_seconds: int,
) -> Tuple[SimulationResult, SimulationResult]:
    fixed = run_fixed_time(arrivals_ns, arrivals_ew, duration_seconds)
    adaptive = run_adaptive(arrivals_ns, arrivals_ew, duration_seconds)
    return fixed, adaptive
