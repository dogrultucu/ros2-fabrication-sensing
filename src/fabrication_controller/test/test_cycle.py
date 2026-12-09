import pytest

from fabrication_controller.cycle import Decision, FabricationCycle, Gesture, State


MS = 1_000_000


def show_gesture(cycle, gesture, start_ms):
    assert cycle.observe(gesture, start_ms * MS) is None
    return cycle.observe(gesture, (start_ms + 300) * MS)


def test_full_cycle_with_exact_timer_boundaries_and_terminal_state():
    cycle = FabricationCycle()
    assert cycle.state is State.READY

    assert show_gesture(cycle, Gesture.OPEN_HAND, 0) is Decision.ACCEPTED
    assert cycle.state is State.PRINTING
    assert not cycle.advance(5299 * MS)
    assert cycle.advance(5300 * MS)
    assert cycle.state is State.PRINTED

    assert show_gesture(cycle, Gesture.CLOSED_FIST, 5400) is Decision.ACCEPTED
    assert cycle.state is State.SCANNING
    assert not cycle.advance(9699 * MS)
    assert cycle.advance(9700 * MS)
    assert cycle.state is State.SCANNED

    assert show_gesture(cycle, Gesture.ROCK_SIGN, 9800) is Decision.ACCEPTED
    assert cycle.state is State.COMPLETE
    assert not cycle.advance(15000 * MS)
    assert show_gesture(cycle, Gesture.OPEN_HAND, 15100) is Decision.REJECTED
    assert cycle.state is State.COMPLETE


def test_out_of_order_gesture_is_rejected_only_once_per_presentation():
    cycle = FabricationCycle()
    assert show_gesture(cycle, Gesture.ROCK_SIGN, 0) is Decision.REJECTED
    assert cycle.observe(Gesture.ROCK_SIGN, 600 * MS) is None
    assert cycle.observe(Gesture.ROCK_SIGN, 900 * MS) is None
    assert cycle.state is State.READY


def test_held_gesture_does_not_restart_the_operation_timer():
    cycle = FabricationCycle()
    assert show_gesture(cycle, Gesture.OPEN_HAND, 0) is Decision.ACCEPTED
    for now_ms in range(600, 5400, 300):
        assert cycle.observe(Gesture.OPEN_HAND, now_ms * MS) is None
    assert cycle.advance(5300 * MS)
    assert cycle.state is State.PRINTED


def test_early_gesture_requires_release_even_across_a_gap_or_unknown():
    cycle = FabricationCycle()
    assert show_gesture(cycle, Gesture.OPEN_HAND, 0) is Decision.ACCEPTED
    assert cycle.observe(Gesture.CLOSED_FIST, 5200 * MS) is None
    assert cycle.advance(5300 * MS)
    assert cycle.observe(Gesture.UNKNOWN, 5500 * MS) is None
    assert show_gesture(cycle, Gesture.CLOSED_FIST, 5800) is Decision.REJECTED
    assert cycle.state is State.PRINTED
    assert cycle.observe(Gesture.NO_HAND, 6200 * MS) is None
    assert show_gesture(cycle, Gesture.CLOSED_FIST, 6300) is Decision.ACCEPTED


@pytest.mark.parametrize(
    ('interruption', 'decision'),
    [(Gesture.NO_HAND, None), (Gesture.UNKNOWN, None), (99, Decision.INVALID)],
)
def test_noncommand_sample_breaks_stability(interruption, decision):
    cycle = FabricationCycle()
    assert cycle.observe(Gesture.OPEN_HAND, 0) is None
    assert cycle.observe(interruption, 200 * MS) is decision
    assert cycle.observe(Gesture.OPEN_HAND, 300 * MS) is None
    assert cycle.observe(Gesture.OPEN_HAND, 599 * MS) is None
    assert cycle.state is State.READY
    assert cycle.observe(Gesture.OPEN_HAND, 600 * MS) is Decision.ACCEPTED


def test_stability_can_be_configured_and_restarts_after_a_long_gap():
    cycle = FabricationCycle(stability_s=0.20)
    assert cycle.observe(Gesture.OPEN_HAND, 0) is None
    assert cycle.observe(Gesture.OPEN_HAND, 501 * MS) is None
    assert cycle.observe(Gesture.OPEN_HAND, 700 * MS) is None
    assert cycle.observe(Gesture.OPEN_HAND, 701 * MS) is Decision.ACCEPTED


def test_progress_follows_the_authoritative_operation_deadlines():
    cycle = FabricationCycle()
    assert cycle.progress(0) == 0
    assert show_gesture(cycle, Gesture.OPEN_HAND, 0) is Decision.ACCEPTED
    assert cycle.progress(300 * MS) == 0
    assert cycle.progress(2800 * MS) == 0.25
    assert cycle.advance(5300 * MS)
    assert cycle.progress(5300 * MS) == 0.5

    assert show_gesture(cycle, Gesture.CLOSED_FIST, 5500) is Decision.ACCEPTED
    assert cycle.progress(5800 * MS) == 0.5
    assert cycle.progress(7800 * MS) == 0.75
    assert cycle.advance(9800 * MS)
    assert cycle.progress(9800 * MS) == 1
    assert show_gesture(cycle, Gesture.ROCK_SIGN, 9900) is Decision.ACCEPTED
    assert cycle.progress(10200 * MS) == 1
