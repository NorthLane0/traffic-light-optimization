from collections import deque
from dataclasses import dataclass
from typing import Deque, Dict, Iterable, Tuple

import numpy as np


FIXED_GREEN_SECONDS = 30
CLEARANCE_SECONDS = 3
ADAPTIVE_MIN_GREEN_SECONDS = 10
ADAPTIVE_MAX_GREEN_SECONDS = 50
SERVICE_INTERVAL_SECONDS = 2
ADAPTIVE_QUEUE_DIFFERENCE = 2


@dataclass
class SimulationResult:
    controller: str
    queue_history_ns: list
    queue_history_ew: list
    total_queue_history: list
    phase_history: list
    waits_ns: list
    waits_ew: list

    def metrics(self) -> Dict[str, float | int | str]:
        wait_ns = np.asarray(self.waits_ns, dtype=float)
        wait_ew = np.asarray(self.waits_ew, dtype=float)
        all_waits = np.concatenate((wait_ns, wait_ew))

        return {
            "controller": self.controller,
            "average_wait_ns_seconds": float(wait_ns.mean()) if wait_ns.size else None,
            "average_wait_ew_seconds": float(wait_ew.mean()) if wait_ew.size else None,
            "average_wait_overall_seconds": float(all_waits.mean()) if all_waits.size else None,
            "max_queue_ns": int(np.max(self.queue_history_ns)),
            "max_queue_ew": int(np.max(self.queue_history_ew)),
            "served_ns": int(wait_ns.size),
            "served_ew": int(wait_ew.size),
            "remaining_ns": int(self.queue_history_ns[-1]),
            "remaining_ew": int(self.queue_history_ew[-1]),
            "average_queue_ns": float(np.mean(self.queue_history_ns)),
            "average_queue_ew": float(np.mean(self.queue_history_ew)),
            "total_delay_ns": int(sum(self.queue_history_ns)),
            "total_delay_ew": int(sum(self.queue_history_ew)),
            "total_delay": int(sum(self.total_queue_history)),
        }


def generate_arrivals(
    duration_seconds: int,
    ns_arrivals_per_minute: float,
    ew_arrivals_per_minute: float,
    seed: int,
) -> Tuple[np.ndarray, np.ndarray]:
    rng = np.random.default_rng(seed)
    ns = rng.poisson(ns_arrivals_per_minute / 60.0, size=duration_seconds)
    ew = rng.poisson(ew_arrivals_per_minute / 60.0, size=duration_seconds)
    return ns.astype(int), ew.astype(int)


def _new_state():
    return {
        "NS": deque(),
        "EW": deque(),
    }


def _add_arrivals(
    queues: Dict[str, Deque[int]],
    arrivals_ns: Iterable[int],
    arrivals_ew: Iterable[int],
    second: int,
) -> None:
    ns_count = next(arrivals_ns)
    ew_count = next(arrivals_ew)
    for _ in range(int(ns_count)):
        queues["NS"].append(second)
    for _ in range(int(ew_count)):
        queues["EW"].append(second)


def _service_queue(
    queues: Dict[str, Deque[int]],
    direction: str,
    second: int,
) -> Tuple[int | None, list]:
    if queues[direction]:
        arrival_time = queues[direction].popleft()
        return arrival_time, [second - arrival_time]
    return None, []


def validate_arrivals(arrivals_ns: np.ndarray, arrivals_ew: np.ndarray, duration_seconds: int) -> None:
    if len(arrivals_ns) != duration_seconds or len(arrivals_ew) != duration_seconds:
        raise ValueError("Arrival arrays must contain exactly duration_seconds entries.")
    if np.any(arrivals_ns < 0) or np.any(arrivals_ew < 0):
        raise ValueError("Arrival counts cannot be negative.")


def run_fixed_time(
    arrivals_ns: np.ndarray,
    arrivals_ew: np.ndarray,
    duration_seconds: int,
) -> SimulationResult:
    validate_arrivals(arrivals_ns, arrivals_ew, duration_seconds)
    queues = _new_state()
    waits = {"NS": [], "EW": []}

    queue_history_ns = []
    queue_history_ew = []
    total_queue_history = []
    phase_history = []

    state = "NS_GREEN"
    active_direction = "NS"
    phase_elapsed = 0

    for second in range(duration_seconds):
        ns_arrival_count = int(arrivals_ns[second])
        ew_arrival_count = int(arrivals_ew[second])
        for _ in range(ns_arrival_count):
            queues["NS"].append(second)
        for _ in range(ew_arrival_count):
            queues["EW"].append(second)

        if state in ("NS_GREEN", "EW_GREEN"):
            direction = "NS" if state == "NS_GREEN" else "EW"
            active_direction = direction
            next_elapsed = phase_elapsed + 1
            if next_elapsed % SERVICE_INTERVAL_SECONDS == 0:
                _, wait = _service_queue(queues, direction, second)
                waits[direction].extend(wait)
            phase_elapsed = next_elapsed

            if phase_elapsed >= FIXED_GREEN_SECONDS:
                state = "CLEARANCE"
                phase_elapsed = 0
        else:
            phase_elapsed += 1
            if phase_elapsed >= CLEARANCE_SECONDS:
                state = "EW_GREEN" if active_direction == "NS" else "NS_GREEN"
                phase_elapsed = 0

        phase_history.append(state)
        queue_history_ns.append(len(queues["NS"]))
        queue_history_ew.append(len(queues["EW"]))
        total_queue_history.append(len(queues["NS"]) + len(queues["EW"]))

    return SimulationResult(
        controller="Fixed",
        queue_history_ns=queue_history_ns,
        queue_history_ew=queue_history_ew,
        total_queue_history=total_queue_history,
        phase_history=phase_history,
        waits_ns=waits["NS"],
        waits_ew=waits["EW"],
    )


def run_adaptive(
    arrivals_ns: np.ndarray,
    arrivals_ew: np.ndarray,
    duration_seconds: int,
) -> SimulationResult:
    validate_arrivals(arrivals_ns, arrivals_ew, duration_seconds)
    queues = _new_state()
    waits = {"NS": [], "EW": []}

    queue_history_ns = []
    queue_history_ew = []
    total_queue_history = []
    phase_history = []

    state = "NS_GREEN"
    active_direction = "NS"
    phase_elapsed = 0

    for second in range(duration_seconds):
        for _ in range(int(arrivals_ns[second])):
            queues["NS"].append(second)
        for _ in range(int(arrivals_ew[second])):
            queues["EW"].append(second)

        if state in ("NS_GREEN", "EW_GREEN"):
            direction = "NS" if state == "NS_GREEN" else "EW"
            active_direction = direction
            other = "EW" if direction == "NS" else "NS"

            next_elapsed = phase_elapsed + 1
            if next_elapsed % SERVICE_INTERVAL_SECONDS == 0:
                _, wait = _service_queue(queues, direction, second)
                waits[direction].extend(wait)
            phase_elapsed = next_elapsed

            should_switch = phase_elapsed >= ADAPTIVE_MAX_GREEN_SECONDS
            if phase_elapsed >= ADAPTIVE_MIN_GREEN_SECONDS and not should_switch:
                should_switch = (
                    len(queues[other]) >= len(queues[direction]) + ADAPTIVE_QUEUE_DIFFERENCE
                    or (len(queues[direction]) == 0 and len(queues[other]) > 0)
                )

            if should_switch:
                state = "CLEARANCE"
                phase_elapsed = 0
        else:
            phase_elapsed += 1
            if phase_elapsed >= CLEARANCE_SECONDS:
                state = "EW_GREEN" if active_direction == "NS" else "NS_GREEN"
                phase_elapsed = 0

        phase_history.append(state)
        queue_history_ns.append(len(queues["NS"]))
        queue_history_ew.append(len(queues["EW"]))
        total_queue_history.append(len(queues["NS"]) + len(queues["EW"]))

    return SimulationResult(
        controller="Adaptive",
        queue_history_ns=queue_history_ns,
        queue_history_ew=queue_history_ew,
        total_queue_history=total_queue_history,
        phase_history=phase_history,
        waits_ns=waits["NS"],
        waits_ew=waits["EW"],
    )


def run_comparison(
    arrivals_ns: np.ndarray,
    arrivals_ew: np.ndarray,
    duration_seconds: int,
) -> Tuple[SimulationResult, SimulationResult]:
    fixed = run_fixed_time(arrivals_ns, arrivals_ew, duration_seconds)
    adaptive = run_adaptive(arrivals_ns, arrivals_ew, duration_seconds)
    return fixed, adaptive
