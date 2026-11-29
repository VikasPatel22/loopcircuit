"""Tests for context-aware recovery prompt synthesis."""

from loopcircuit.intervention import generate_recovery_prompt
from loopcircuit.types import ThrashType


def test_recovery_prompt_exact_repetition():
    prompt = generate_recovery_prompt(
        ThrashType.EXACT_REPETITION,
        {"tool_name": "list_files", "repeat_count": 4}
    )
    assert "list_files" in prompt
    assert "4 times" in prompt
    assert "STOP calling" in prompt


def test_recovery_prompt_oscillation():
    prompt = generate_recovery_prompt(
        ThrashType.SEMANTIC_OSCILLATION,
        {"cycle_tools": ["write_patch", "revert_patch"]}
    )
    assert "write_patch -> revert_patch" in prompt
    assert "ping-pong" in prompt


def test_recovery_prompt_budget():
    prompt = generate_recovery_prompt(
        ThrashType.BUDGET_EXCEEDED,
        {"cost_usd": 2.50, "max_cost_usd": 2.00}
    )
    assert "$2.5000" in prompt
    assert "Cease all further" in prompt
