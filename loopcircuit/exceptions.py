"""Custom exception hierarchy for loopcircuit."""

from typing import Any, Dict, Optional


class LoopCircuitError(Exception):
    """Base exception for all loopcircuit errors."""
    pass


class CircuitTrippedError(LoopCircuitError):
    """Raised when the agent circuit breaker trips and interrupts execution."""

    def __init__(
        self,
        message: str,
        reason: str,
        metrics: Optional[Dict[str, Any]] = None,
        recovery_prompt: Optional[str] = None
    ) -> None:
        super().__init__(message)
        self.reason = reason
        self.metrics = metrics or {}
        self.recovery_prompt = recovery_prompt or ""


class ThrashDetectedError(CircuitTrippedError):
    """Raised when repetitive loops or oscillation patterns are identified."""
    pass


class BudgetExceededError(CircuitTrippedError):
    """Raised when cumulative dollar spend or token limits are exceeded."""
    pass


class MaxStepsExceededError(CircuitTrippedError):
    """Raised when the loop exceeds maximum permissible execution steps."""
    pass


class ErrorVortexError(CircuitTrippedError):
    """Raised when an agent gets trapped repeatedly triggering the same error."""
    pass
