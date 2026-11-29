"""Enterprise CircuitBreaker engine for autonomous agent loop governance."""

from __future__ import annotations

import time
from typing import Any, Dict, List, Optional, Tuple

from loopcircuit.detector import ThrashDetector, canonical_action_hash
from loopcircuit.exceptions import (
    BudgetExceededError,
    CircuitTrippedError,
    ErrorVortexError,
    MaxStepsExceededError,
    ThrashDetectedError,
)
from loopcircuit.intervention import generate_recovery_prompt
from loopcircuit.types import (
    ActionRecord,
    CircuitMetrics,
    CircuitState,
    Intervention,
    ThrashType,
)


class CircuitBreaker:
    """
    Enterprise-grade, zero-dependency circuit breaker and reliability governor for AI agent loops.
    Protects against infinite loops, oscillating state traps, error cascades, and budget blowouts.
    """

    def __init__(
        self,
        max_steps: int = 30,
        max_cost_usd: float = 5.00,
        max_tokens: int = 200_000,
        repetition_threshold: int = 3,
        oscillation_threshold: int = 2,
        max_consecutive_errors: int = 3,
        on_trip: str = "raise",  # "raise", "intervene", "warn", "silent"
        window_size: int = 15,
    ) -> None:
        """
        Args:
            max_steps: Maximum allowable agent iterations before tripping (default: 30).
            max_cost_usd: Hard financial spend ceiling in USD (default: $5.00).
            max_tokens: Cumulative token consumption threshold (default: 200,000).
            repetition_threshold: Number of identical consecutive tool calls to trip (default: 3).
            oscillation_threshold: Number of repeated 2-4 step cycles to trip (default: 2).
            max_consecutive_errors: Consecutive identical error signatures to trip (default: 3).
            on_trip: Action policy when breaker trips ("raise", "intervene", "warn", "silent").
            window_size: History depth for cyclic detection.
        """
        self.max_steps = max_steps
        self.max_cost_usd = max_cost_usd
        self.max_tokens = max_tokens
        self.on_trip = on_trip

        self.detector = ThrashDetector(
            repetition_threshold=repetition_threshold,
            oscillation_threshold=oscillation_threshold,
            max_consecutive_errors=max_consecutive_errors,
            window_size=window_size,
        )

        self._state = CircuitState.CLOSED
        self._step_counter = 0
        self._total_cost_usd = 0.0
        self._total_tokens = 0
        self._thrash_events_count = 0
        self._interventions_count = 0
        self._last_intervention: Optional[Intervention] = None
        self._history: List[ActionRecord] = []
        self._violations: List[Dict[str, Any]] = []

    @property
    def state(self) -> CircuitState:
        return self._state

    @property
    def is_healthy(self) -> bool:
        return self._state in (CircuitState.CLOSED, CircuitState.HALF_OPEN)

    @property
    def is_tripped(self) -> bool:
        return self._state == CircuitState.OPEN

    def record(
        self,
        tool_name: str,
        arguments: Optional[Dict[str, Any]] = None,
        result: Any = None,
        error: Optional[str] = None,
        cost_usd: float = 0.0,
        tokens_used: int = 0,
    ) -> Intervention:
        """
        Records an agent action step, updates financial and step telemetry, and evaluates
        cycle and loop health. Returns an Intervention indicating whether the agent should halt
        or receive a corrective prompt.

        Args:
            tool_name: Name of the invoked tool or action.
            arguments: Tool parameters dictionary.
            result: Return value or observation from the action.
            error: Error message string if the action threw an exception.
            cost_usd: Financial cost incurred by this step (e.g. LLM API cost).
            tokens_used: Tokens consumed by this step.

        Returns:
            Intervention decision with status, thrash type, and recovery prompt.
        """
        self._step_counter += 1
        self._total_cost_usd += max(0.0, cost_usd)
        self._total_tokens += max(0, tokens_used)
        now = time.time()

        args = arguments or {}
        a_hash = canonical_action_hash(tool_name, args)

        record = ActionRecord(
            step_index=self._step_counter,
            tool_name=tool_name,
            arguments=args,
            result=result,
            error=error,
            cost_usd=cost_usd,
            tokens_used=tokens_used,
            timestamp=now,
            action_hash=a_hash,
        )

        self._history.append(record)
        self.detector.record_action(record)

        # 1. Budget Checks
        if self._total_cost_usd > self.max_cost_usd:
            return self._handle_trip(
                ThrashType.BUDGET_EXCEEDED,
                f"Financial budget exceeded: ${self._total_cost_usd:.4f} > ${self.max_cost_usd:.4f}",
                {"cost_usd": self._total_cost_usd, "max_cost_usd": self.max_cost_usd},
                BudgetExceededError,
            )

        if self._total_tokens > self.max_tokens:
            return self._handle_trip(
                ThrashType.BUDGET_EXCEEDED,
                f"Token budget exceeded: {self._total_tokens} > {self.max_tokens} tokens",
                {"tokens": self._total_tokens, "max_tokens": self.max_tokens},
                BudgetExceededError,
            )

        # 2. Step Limit Check
        if self._step_counter > self.max_steps:
            return self._handle_trip(
                ThrashType.STEP_LIMIT_EXCEEDED,
                f"Execution step limit exceeded: {self._step_counter} > {self.max_steps} steps",
                {"steps": self._step_counter, "max_steps": self.max_steps},
                MaxStepsExceededError,
            )

        # 3. Thrash & Loop Checks
        has_thrashed, thrash_type, reason, details = self.detector.detect_thrash()
        if has_thrashed and thrash_type:
            exc_class = ErrorVortexError if thrash_type == ThrashType.ERROR_VORTEX else ThrashDetectedError
            return self._handle_trip(thrash_type, reason, details, exc_class)

        # Healthy continuation
        self._state = CircuitState.CLOSED
        return Intervention(should_trip=False, is_warning=False)

    def _handle_trip(
        self,
        thrash_type: ThrashType,
        reason: str,
        details: Dict[str, Any],
        exc_class: type[CircuitTrippedError],
    ) -> Intervention:
        self._thrash_events_count += 1
        prompt = generate_recovery_prompt(thrash_type, details)

        violation = {
            "step": self._step_counter,
            "thrash_type": thrash_type.value,
            "reason": reason,
            "details": details,
        }
        self._violations.append(violation)

        if self.on_trip == "raise":
            self._state = CircuitState.OPEN
            intervention = Intervention(
                should_trip=True,
                thrash_type=thrash_type,
                reason=reason,
                recovery_prompt=prompt,
                details=details,
            )
            self._last_intervention = intervention
            raise exc_class(
                message=reason,
                reason=thrash_type.value,
                metrics=self.metrics.to_dict(),
                recovery_prompt=prompt,
            )

        elif self.on_trip == "intervene":
            self._state = CircuitState.RECOVERING
            self._interventions_count += 1
            intervention = Intervention(
                should_trip=False,
                is_warning=True,
                thrash_type=thrash_type,
                reason=reason,
                recovery_prompt=prompt,
                details=details,
            )
            self._last_intervention = intervention
            return intervention

        elif self.on_trip == "warn":
            self._state = CircuitState.HALF_OPEN
            intervention = Intervention(
                should_trip=False,
                is_warning=True,
                thrash_type=thrash_type,
                reason=reason,
                recovery_prompt=prompt,
                details=details,
            )
            self._last_intervention = intervention
            return intervention

        else:  # silent
            self._state = CircuitState.HALF_OPEN
            return Intervention(should_trip=False)

    @property
    def metrics(self) -> CircuitMetrics:
        """Returns comprehensive telemetry for the current breaker session."""
        return CircuitMetrics(
            total_steps=self._step_counter,
            total_cost_usd=self._total_cost_usd,
            total_tokens=self._total_tokens,
            thrash_events_count=self._thrash_events_count,
            interventions_count=self._interventions_count,
            state=self._state,
            history_length=len(self._history),
            violations=list(self._violations),
        )

    def reset(self) -> None:
        """Resets breaker state, history, and counters to fresh initialized state."""
        self._state = CircuitState.CLOSED
        self._step_counter = 0
        self._total_cost_usd = 0.0
        self._total_tokens = 0
        self._thrash_events_count = 0
        self._interventions_count = 0
        self._last_intervention = None
        self._history.clear()
        self._violations.clear()
        self.detector.history.clear()

    def __enter__(self) -> CircuitBreaker:
        return self

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> bool:
        # Pass through exceptions naturally
        return False
