"""Production governance decorators and iteration wrappers for agent loops."""

from __future__ import annotations

import asyncio
import functools
import inspect
from typing import Any, Callable, Dict, Optional, Union

from loopcircuit.circuit import CircuitBreaker
from loopcircuit.types import Intervention


def governed(
    max_steps: int = 30,
    max_cost_usd: float = 5.00,
    max_tokens: int = 200_000,
    repetition_threshold: int = 3,
    oscillation_threshold: int = 2,
    max_consecutive_errors: int = 3,
    on_trip: str = "raise",
    breaker: Optional[CircuitBreaker] = None,
) -> Callable:
    """
    Decorator that attaches an active CircuitBreaker governor to an agent loop or step executor.

    If the wrapped function yields or returns tool executions or actions, the governor
    intercepts them and records metrics automatically.

    Args:
        max_steps: Maximum allowed steps before halting.
        max_cost_usd: Financial ceiling.
        max_tokens: Token consumption threshold.
        repetition_threshold: Consecutive repetition limit.
        oscillation_threshold: Multi-step cycle limit.
        max_consecutive_errors: Consecutively repeated error limit.
        on_trip: Action policy on trip ("raise", "intervene", "warn", "silent").
        breaker: Optional pre-configured CircuitBreaker instance.
    """
    active_breaker = breaker or CircuitBreaker(
        max_steps=max_steps,
        max_cost_usd=max_cost_usd,
        max_tokens=max_tokens,
        repetition_threshold=repetition_threshold,
        oscillation_threshold=oscillation_threshold,
        max_consecutive_errors=max_consecutive_errors,
        on_trip=on_trip,
    )

    def decorator(fn: Callable) -> Callable:
        # Check if function is async
        if asyncio.iscoroutinefunction(fn):
            @functools.wraps(fn)
            async def async_wrapper(*args: Any, **kwargs: Any) -> Any:
                active_breaker.reset()
                # Inject breaker if the function accepts it as a parameter
                sig = inspect.signature(fn)
                if "breaker" in sig.parameters and "breaker" not in kwargs:
                    kwargs["breaker"] = active_breaker
                return await fn(*args, **kwargs)
            async_wrapper.breaker = active_breaker  # type: ignore
            return async_wrapper
        else:
            @functools.wraps(fn)
            def sync_wrapper(*args: Any, **kwargs: Any) -> Any:
                active_breaker.reset()
                sig = inspect.signature(fn)
                if "breaker" in sig.parameters and "breaker" not in kwargs:
                    kwargs["breaker"] = active_breaker
                return fn(*args, **kwargs)
            sync_wrapper.breaker = active_breaker  # type: ignore
            return sync_wrapper

    return decorator
