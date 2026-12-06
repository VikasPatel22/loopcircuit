"""Tests for repetition, oscillation, and error vortex detection."""

from loopcircuit.detector import (
    ThrashDetector,
    canonical_action_hash,
    normalize_error_signature,
)
from loopcircuit.types import ActionRecord, ThrashType


def test_canonical_action_hash_order_independent():
    h1 = canonical_action_hash("search", {"query": "apple", "limit": 10})
    h2 = canonical_action_hash("search", {"limit": 10, "query": "apple"})
    assert h1 == h2
    assert len(h1) == 16


def test_normalize_error_signature():
    err1 = "ValueError: invalid path at 0x7ffd98b04a on line 42"
    err2 = "ValueError: invalid path at 0x11ab83f20c on line 99"
    sig1 = normalize_error_signature(err1)
    sig2 = normalize_error_signature(err2)
    assert sig1 == sig2
    assert "0xADDR" in sig1
    assert "line N" in sig1


def test_exact_repetition_detection():
    detector = ThrashDetector(repetition_threshold=3)
    
    rec1 = ActionRecord(1, "read_file", {"path": "app.py"}, "code1", action_hash="hash_a")
    rec2 = ActionRecord(2, "read_file", {"path": "app.py"}, "code1", action_hash="hash_a")
    rec3 = ActionRecord(3, "read_file", {"path": "app.py"}, "code1", action_hash="hash_a")

    detector.record_action(rec1)
    assert detector.detect_thrash()[0] is False

    detector.record_action(rec2)
    assert detector.detect_thrash()[0] is False

    detector.record_action(rec3)
    thrashed, t_type, reason, details = detector.detect_thrash()
    assert thrashed is True
    assert t_type == ThrashType.EXACT_REPETITION
    assert details["repeat_count"] == 3


def test_semantic_oscillation_detection():
    # Ping pong loop: A -> B -> A -> B
    detector = ThrashDetector(oscillation_threshold=2)

    steps = [
        ActionRecord(1, "edit_code", {"file": "a.py"}, "res1", action_hash="edit_a"),
        ActionRecord(2, "run_tests", {"suite": "unit"}, "fail", action_hash="test_b"),
        ActionRecord(3, "edit_code", {"file": "a.py"}, "res2", action_hash="edit_a"),
        ActionRecord(4, "run_tests", {"suite": "unit"}, "fail", action_hash="test_b"),
    ]

    for s in steps[:3]:
        detector.record_action(s)
        assert detector.detect_thrash()[0] is False

    detector.record_action(steps[3])
    thrashed, t_type, reason, details = detector.detect_thrash()
    assert thrashed is True
    assert t_type == ThrashType.SEMANTIC_OSCILLATION
    assert details["period"] == 2


def test_error_vortex_detection():
    detector = ThrashDetector(max_consecutive_errors=3)

    for i in range(1, 4):
        detector.record_action(ActionRecord(
            step_index=i,
            tool_name="connect_db",
            arguments={"host": "localhost"},
            result=None,
            error=f"ConnectionRefusedError: port 5432 down at 0x{i}abc",
            action_hash=f"h_{i}"
        ))

    thrashed, t_type, reason, details = detector.detect_thrash()
    assert thrashed is True
    assert t_type == ThrashType.ERROR_VORTEX
    assert details["consecutive_errors"] == 3


def test_long_error_signatures_distinguish_progress_without_false_vortex():
    detector = ThrashDetector(max_consecutive_errors=3)
    prefix = "Exit code 1: " + ("x" * 135)
    for idx, fail_count in enumerate([3, 2, 1], start=1):
        detector.record_action(ActionRecord(
            step_index=idx,
            tool_name="run_command",
            arguments={"command": "python -m unittest"},
            result=None,
            error=f"{prefix} FAILED (failures={fail_count})",
            action_hash=f"run_{idx}",
        ))
        assert detector.detect_thrash()[0] is False
