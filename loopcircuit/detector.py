"""Algorithmic repetition, cycle oscillation, and error vortex detection engine."""

from __future__ import annotations

import hashlib
import json
import re
from typing import Any, Dict, List, Optional, Sequence, Tuple
from loopcircuit.types import ActionRecord, ThrashType


def canonical_action_hash(tool_name: str, arguments: Dict[str, Any]) -> str:
    """
    Computes a deterministic, order-independent SHA256 hash for a tool call.
    Sorts dictionary keys recursively to prevent false positives from parameter ordering.
    """
    def _normalize(val: Any) -> Any:
        if isinstance(val, dict):
            return {k: _normalize(v) for k, v in sorted(val.items())}
        elif isinstance(val, (list, tuple)):
            return [_normalize(x) for x in val]
        elif isinstance(val, (int, float, str, bool)) or val is None:
            return val
        return str(val)

    payload = {
        "tool": tool_name.strip().lower(),
        "args": _normalize(arguments)
    }
    encoded = json.dumps(payload, sort_keys=True, separators=(',', ':'), ensure_ascii=True).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()[:16]


def normalize_error_signature(error: str) -> str:
    """
    Strips transient pointers, line numbers, memory addresses, and timestamps
    to extract the structural root cause of an error.
    """
    if not error:
        return ""
    # Strip memory addresses (0x...)
    s = re.sub(r'0x[0-9a-fA-F]+', '0xADDR', error)
    # Strip line numbers and timestamps
    s = re.sub(r'line \d+', 'line N', s, flags=re.IGNORECASE)
    s = re.sub(r'\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}:\d{2}(?:\.\d+)?', 'TIMESTAMP', s)
    # Strip excessive whitespace
    s = re.sub(r'\s+', ' ', s).strip()
    if len(s) <= 150:
        return s
    tail_digest = hashlib.sha256(s[136:].encode("utf-8")).hexdigest()[:8]
    return f"{s[:136]}..#{tail_digest}"


class ThrashDetector:
    """
    High-performance, sliding-window detector for agent execution loops and stalls.
    Evaluates cycles, error clustering, and stagnation with zero external dependencies.
    """

    def __init__(
        self,
        repetition_threshold: int = 3,
        oscillation_threshold: int = 2,
        max_consecutive_errors: int = 3,
        window_size: int = 12
    ) -> None:
        """
        Args:
            repetition_threshold: Number of consecutive identical actions to trip breaker (default: 3).
            oscillation_threshold: Number of repeated multi-step cycles to trip breaker (default: 2).
            max_consecutive_errors: Number of consecutive similar errors before triggering error vortex (default: 3).
            window_size: Maximum sliding window of past steps maintained in memory (default: 12).
        """
        self.repetition_threshold = max(2, repetition_threshold)
        self.oscillation_threshold = max(2, oscillation_threshold)
        self.max_consecutive_errors = max(2, max_consecutive_errors)
        self.window_size = window_size
        self.history: List[ActionRecord] = []

    def record_action(self, action: ActionRecord) -> None:
        """Appends an immutable action record to sliding history window."""
        self.history.append(action)
        if len(self.history) > self.window_size:
            self.history.pop(0)

    def detect_thrash(self) -> Tuple[bool, Optional[ThrashType], str, Dict[str, Any]]:
        """
        Scans history window for failure patterns.
        Returns: (has_thrashed: bool, thrash_type: Optional[ThrashType], reason: str, details: dict)
        """
        n = len(self.history)
        if n < 2:
            return False, None, "", {}

        # 1. Error Vortex Check (Consecutive identical error signatures)
        error_check = self._check_error_vortex()
        if error_check[0]:
            return error_check

        # 2. Exact Repetition Check (Period = 1)
        rep_check = self._check_exact_repetition()
        if rep_check[0]:
            return rep_check

        # 3. Multi-Step Cycle Oscillation Check (Period = 2..4)
        osc_check = self._check_cycle_oscillation()
        if osc_check[0]:
            return osc_check

        # 4. Result Stagnation Check
        stag_check = self._check_result_stagnation()
        if stag_check[0]:
            return stag_check

        return False, None, "", {}

    def _check_exact_repetition(self) -> Tuple[bool, Optional[ThrashType], str, Dict[str, Any]]:
        n = len(self.history)
        target_hash = self.history[-1].action_hash
        tool = self.history[-1].tool_name
        repeat_count = 1

        for i in range(n - 2, -1, -1):
            if self.history[i].action_hash == target_hash:
                repeat_count += 1
            else:
                break

        if repeat_count >= self.repetition_threshold:
            return (
                True,
                ThrashType.EXACT_REPETITION,
                f"Agent executed tool '{tool}' with identical arguments {repeat_count} times in a row.",
                {"repeat_count": repeat_count, "tool_name": tool, "action_hash": target_hash}
            )
        return False, None, "", {}

    def _check_cycle_oscillation(self) -> Tuple[bool, Optional[ThrashType], str, Dict[str, Any]]:
        """
        Detects periodic cycles of length 2, 3, or 4 (e.g. A-B-A-B or A-B-C-A-B-C).
        """
        hashes = [rec.action_hash for rec in self.history]
        n = len(hashes)

        for period in (2, 3, 4):
            required_len = period * self.oscillation_threshold
            if n < required_len:
                continue

            # Check if last (period * threshold) matches repeated cycle of length `period`
            cycle_candidate = hashes[-period:]
            matches_cycle = True

            for offset in range(period, required_len, period):
                segment = hashes[-offset - period : -offset]
                if segment != cycle_candidate:
                    matches_cycle = False
                    break

            if matches_cycle:
                tools_in_cycle = [rec.tool_name for rec in self.history[-period:]]
                thrash_type = ThrashType.SEMANTIC_OSCILLATION if period == 2 else ThrashType.CYCLIC_WANDERING
                cycle_str = " -> ".join(tools_in_cycle)
                return (
                    True,
                    thrash_type,
                    f"Agent is stuck in an oscillating loop of period {period}: [{cycle_str}] repeated {self.oscillation_threshold} times.",
                    {"period": period, "cycle_tools": tools_in_cycle, "repetitions": self.oscillation_threshold}
                )

        return False, None, "", {}

    def _check_error_vortex(self) -> Tuple[bool, Optional[ThrashType], str, Dict[str, Any]]:
        """Detects if agent is trapped encountering the same normalized error repeatedly."""
        n = len(self.history)
        latest_error = self.history[-1].error
        if not latest_error:
            return False, None, "", {}

        latest_sig = normalize_error_signature(latest_error)
        consecutive_errors = 1

        for i in range(n - 2, -1, -1):
            if self.history[i].error and normalize_error_signature(self.history[i].error) == latest_sig:
                consecutive_errors += 1
            else:
                break

        if consecutive_errors >= self.max_consecutive_errors:
            tool = self.history[-1].tool_name
            return (
                True,
                ThrashType.ERROR_VORTEX,
                f"Agent trapped in error vortex: tool '{tool}' failed {consecutive_errors} consecutive times with error: '{latest_sig}'.",
                {"consecutive_errors": consecutive_errors, "error_signature": latest_sig, "tool": tool}
            )

        return False, None, "", {}

    def _check_result_stagnation(self) -> Tuple[bool, Optional[ThrashType], str, Dict[str, Any]]:
        """Detects when 3+ actions produce completely identical non-empty outputs."""
        if len(self.history) < 3:
            return False, None, "", {}

        last_3 = self.history[-3:]
        res_strs = [str(r.result)[:200] for r in last_3 if r.result is not None]
        if len(res_strs) == 3 and res_strs[0] == res_strs[1] == res_strs[2] and len(res_strs[0]) > 10:
            return (
                True,
                ThrashType.STAGNANT_PROGRESS,
                "Agent progress is stagnant: consecutive actions produced identical output with zero state delta.",
                {"stagnant_steps": 3}
            )

        return False, None, "", {}
