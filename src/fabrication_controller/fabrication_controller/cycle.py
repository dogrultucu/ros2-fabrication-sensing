"""Deterministic fabrication transitions driven by monotonic timestamps."""

from enum import Enum, IntEnum, auto
from math import isfinite


SECOND = 1_000_000_000
MAX_SAMPLE_GAP_NS = SECOND // 2


class Gesture(IntEnum):
    NO_HAND = 0
    OPEN_HAND = 1
    CLOSED_FIST = 2
    ROCK_SIGN = 3
    UNKNOWN = 4


class State(IntEnum):
    READY = 0
    PRINTING = 1
    PRINTED = 2
    SCANNING = 3
    SCANNED = 4
    COMPLETE = 5


class Decision(Enum):
    ACCEPTED = auto()
    REJECTED = auto()
    INVALID = auto()


COMMAND_TRANSITIONS = {
    State.READY: (Gesture.OPEN_HAND, State.PRINTING),
    State.PRINTED: (Gesture.CLOSED_FIST, State.SCANNING),
    State.SCANNED: (Gesture.ROCK_SIGN, State.COMPLETE),
}
TIMER_TRANSITIONS = {
    State.PRINTING: State.PRINTED,
    State.SCANNING: State.SCANNED,
}
OPERATION_DURATION_NS = {
    State.PRINTING: 5 * SECOND,
    State.SCANNING: 4 * SECOND,
}


class FabricationCycle:
    """Accept each stable gesture once and advance simulated jobs by time."""

    def __init__(self, stability_s: float = 0.30):
        if not isfinite(stability_s) or stability_s <= 0:
            raise ValueError('gesture_stability_s must be positive and finite')
        self.stability_ns = round(stability_s * SECOND)
        self.state = State.READY
        self._deadline = None
        self._gesture = None
        self._gesture_start_state = State.READY
        self._decided = False
        self._stable_since = 0
        self._last_sample = None

    def observe(self, value: int, now_ns: int) -> Decision | None:
        """Process one hand sample and report a decision when warranted."""
        try:
            gesture = Gesture(value)
        except ValueError:
            self._last_sample = None
            return Decision.INVALID

        if gesture is Gesture.NO_HAND:
            self._gesture = None
        if gesture in (Gesture.NO_HAND, Gesture.UNKNOWN):
            self._last_sample = None
            return None

        if gesture is not self._gesture:
            self._gesture = gesture
            self._gesture_start_state = self.state
            self._decided = False
            self._last_sample = None

        if self._last_sample is None or now_ns - self._last_sample > MAX_SAMPLE_GAP_NS:
            self._stable_since = now_ns
            self._last_sample = now_ns
            return None

        self._last_sample = now_ns
        if self._decided or now_ns - self._stable_since < self.stability_ns:
            return None

        self._decided = True
        transition = COMMAND_TRANSITIONS.get(self.state)
        if (
            self.state is not self._gesture_start_state
            or transition is None
            or gesture is not transition[0]
        ):
            return Decision.REJECTED

        _, self.state = transition
        duration = OPERATION_DURATION_NS.get(self.state)
        self._deadline = None if duration is None else now_ns + duration
        return Decision.ACCEPTED

    def advance(self, now_ns: int) -> bool:
        """Finish a timed operation once its deadline has been reached."""
        if self._deadline is None or now_ns < self._deadline:
            return False

        self.state = TIMER_TRANSITIONS[self.state]
        self._deadline = None
        return True

    def progress(self, now_ns: int) -> float:
        """Return the controller's single-cycle progress fraction."""
        if self.state is State.READY:
            return 0.0
        if self.state is State.PRINTED:
            return 0.5
        if self.state in (State.SCANNED, State.COMPLETE):
            return 1.0

        duration = OPERATION_DURATION_NS[self.state]
        remaining = max(0, min(duration, self._deadline - now_ns))
        operation_fraction = 1.0 - remaining / duration
        start = 0.0 if self.state is State.PRINTING else 0.5
        return start + 0.5 * operation_fraction
