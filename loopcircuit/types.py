"""Core enums, data models, and metrics for loopcircuit."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional


class CircuitState(str, Enum):
    """Current state of the agent execution circuit breaker."""
    CLOSED = "closed"          # Healthy: normal agent execution
    HALF_OPEN = "half_open"    # Warning: probation mode following detected repetition
    OPEN = "open"              # Tripped: execution halted to prevent runaway spend/thrash
    RECOVERING = "recovering"  # Active: corrective recovery prompt injected into loop


class ThrashType(str, Enum):
    """Categorization of agent loop failure patterns."""
    EXACT_REPETITION = "exact_repetition"          # Same tool + arguments executed consecutively
    SEMANTIC_OSCILLATION = "semantic_oscillation"  # Alternating between actions (A -> B -> A -> B)
    CYCLIC_WANDERING = "cyclic_wandering"          # Periodic loop cycle (e.g. A -> B -> C -> A -> B -> C)
    ERROR_VORTEX = "error_vortex"                  # Same error pattern encountered repeatedly
    STAGNANT_PROGRESS = "stagnant_progress"        # Successive actions producing zero state entropy
    STEP_LIMIT_EXCEEDED = "step_limit_exceeded"    # Step execution depth limit reached
    BUDGET_EXCEEDED = "budget_exceeded"            # Financial cost or token threshold exceeded


@dataclass(frozen=True)
class ActionRecord:
    """An immutable audit snapshot of a single agent step."""
    step_index: int
    tool_name: str
    arguments: Dict[str, Any]
    result: Any
    error: Optional[str] = None
    cost_usd: float = 0.0
    tokens_used: int = 0
    timestamp: float = 0.0
    action_hash: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "step_index": self.step_index,
            "tool_name": self.tool_name,
            "arguments": self.arguments,
            "result": str(self.result)[:200] if self.result is not None else None,
            "error": self.error,
            "cost_usd": self.cost_usd,
            "tokens_used": self.tokens_used,
            "timestamp": self.timestamp,
            "action_hash": self.action_hash,
        }


@dataclass
class Intervention:
    """Actionable decision returned by the circuit breaker following an action record."""
    should_trip: bool
    is_warning: bool = False
    thrash_type: Optional[ThrashType] = None
    reason: str = ""
    recovery_prompt: str = ""
    confidence: float = 1.0
    details: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "should_trip": self.should_trip,
            "is_warning": self.is_warning,
            "thrash_type": self.thrash_type.value if self.thrash_type else None,
            "reason": self.reason,
            "recovery_prompt": self.recovery_prompt,
            "confidence": self.confidence,
            "details": self.details,
        }


@dataclass
class CircuitMetrics:
    """Comprehensive performance and health telemetry for an agent loop."""
    total_steps: int
    total_cost_usd: float
    total_tokens: int
    thrash_events_count: int
    interventions_count: int
    state: CircuitState
    history_length: int
    violations: List[Dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "total_steps": self.total_steps,
            "total_cost_usd": round(self.total_cost_usd, 5),
            "total_tokens": self.total_tokens,
            "thrash_events_count": self.thrash_events_count,
            "interventions_count": self.interventions_count,
            "state": self.state.value,
            "history_length": self.history_length,
            "violations": self.violations,
        }

    def to_json(self, indent: int = 2) -> str:
        return json.dumps(self.to_dict(), indent=indent)
