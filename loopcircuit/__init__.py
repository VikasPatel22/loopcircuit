"""
loopcircuit: Enterprise-grade autonomous agent circuit breaker and loop governor.
"""

from loopcircuit.circuit import CircuitBreaker
from loopcircuit.detector import canonical_action_hash, normalize_error_signature
from loopcircuit.exceptions import (
    BudgetExceededError,
    CircuitTrippedError,
    ErrorVortexError,
    LoopCircuitError,
    MaxStepsExceededError,
    ThrashDetectedError,
)
from loopcircuit.governor import governed
from loopcircuit.types import (
    ActionRecord,
    CircuitMetrics,
    CircuitState,
    Intervention,
    ThrashType,
)

__version__ = "0.1.1"
__author__ = "Vikas Patel"

__all__ = [
    "CircuitBreaker",
    "governed",
    "CircuitState",
    "ThrashType",
    "ActionRecord",
    "Intervention",
    "CircuitMetrics",
    "LoopCircuitError",
    "CircuitTrippedError",
    "ThrashDetectedError",
    "BudgetExceededError",
    "MaxStepsExceededError",
    "ErrorVortexError",
    "canonical_action_hash",
    "normalize_error_signature",
]
