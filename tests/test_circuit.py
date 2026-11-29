"""Tests for CircuitBreaker engine, telemetry, and trip actions."""

from loopcircuit.circuit import CircuitBreaker
from loopcircuit.exceptions import (
    BudgetExceededError,
    CircuitTrippedError,
    MaxStepsExceededError,
    ThrashDetectedError,
)
from loopcircuit.types import CircuitState, ThrashType


def test_circuit_breaker_healthy_execution():
    breaker = CircuitBreaker(max_steps=10, max_cost_usd=1.00)
    assert breaker.is_healthy is True

    for i in range(5):
        intervention = breaker.record(f"tool_{i}", {"param": i}, result=f"ok_{i}")
        assert intervention.should_trip is False

    assert breaker.metrics.total_steps == 5
    assert breaker.state == CircuitState.CLOSED


def test_circuit_breaker_exact_repetition_trip():
    breaker = CircuitBreaker(repetition_threshold=3, on_trip="raise")

    breaker.record("read_file", {"path": "main.py"}, result="data")
    breaker.record("read_file", {"path": "main.py"}, result="data")

    try:
        breaker.record("read_file", {"path": "main.py"}, result="data")
        assert False, "Should have raised ThrashDetectedError"
    except ThrashDetectedError as e:
        assert e.reason == ThrashType.EXACT_REPETITION.value
        assert "read_file" in str(e)
        assert breaker.is_tripped is True
        assert breaker.state == CircuitState.OPEN


def test_circuit_breaker_budget_exceeded_trip():
    breaker = CircuitBreaker(max_cost_usd=0.50, on_trip="raise")

    breaker.record("expensive_model", {"prompt": "p1"}, cost_usd=0.30)
    try:
        breaker.record("expensive_model", {"prompt": "p2"}, cost_usd=0.30)
        assert False, "Should have raised BudgetExceededError"
    except BudgetExceededError:
        assert breaker.is_tripped is True
        assert breaker.metrics.total_cost_usd >= 0.60


def test_circuit_breaker_max_steps_trip():
    breaker = CircuitBreaker(max_steps=3, on_trip="raise")

    breaker.record("step_1", {})
    breaker.record("step_2", {})
    breaker.record("step_3", {})
    try:
        breaker.record("step_4", {})
        assert False, "Should have raised MaxStepsExceededError"
    except MaxStepsExceededError:
        assert breaker.is_tripped is True


def test_circuit_breaker_intervene_mode_does_not_raise():
    breaker = CircuitBreaker(repetition_threshold=3, on_trip="intervene")

    breaker.record("call_api", {"endpoint": "/status"})
    breaker.record("call_api", {"endpoint": "/status"})
    intervention = breaker.record("call_api", {"endpoint": "/status"})

    # Should not raise exception, but return intervention prompt
    assert intervention.should_trip is False
    assert intervention.is_warning is True
    assert intervention.thrash_type == ThrashType.EXACT_REPETITION
    assert "STOP calling 'call_api'" in intervention.recovery_prompt
    assert breaker.state == CircuitState.RECOVERING


def test_circuit_breaker_context_manager():
    with CircuitBreaker(max_steps=5) as cb:
        cb.record("action", {"k": "v"})
        assert cb.metrics.total_steps == 1
