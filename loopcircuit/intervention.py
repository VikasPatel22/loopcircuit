"""Context-aware recovery prompt synthesis and pattern-breaking interventions."""

from __future__ import annotations

from typing import Any, Dict, Optional
from loopcircuit.types import ThrashType


def generate_recovery_prompt(thrash_type: ThrashType, details: Dict[str, Any]) -> str:
    """
    Synthesizes an authoritative, structured system intervention prompt designed
    to break frontier LLMs out of cyclic loops, error traps, or oscillation.
    """
    header = "[SYSTEM GOVERNANCE · LOOP INTERVENTION TRIGGERED]"

    if thrash_type == ThrashType.EXACT_REPETITION:
        tool = details.get("tool_name", "the tool")
        count = details.get("repeat_count", 3)
        return (
            f"{header}\n"
            f"You have called tool '{tool}' with identical parameters {count} times in succession.\n"
            f"ACTION MANDATE:\n"
            f"1. Immediately STOP calling '{tool}' with these parameters.\n"
            f"2. You must either try a completely different tool or strategy, or report the roadblock to the user.\n"
            f"3. Do NOT repeat the previous action."
        )

    elif thrash_type == ThrashType.SEMANTIC_OSCILLATION:
        cycle_tools = " -> ".join(details.get("cycle_tools", ["Action A", "Action B"]))
        return (
            f"{header}\n"
            f"You are caught in an alternating ping-pong loop: [{cycle_tools}].\n"
            f"ACTION MANDATE:\n"
            f"1. Break the oscillation pattern immediately.\n"
            f"2. Reflect on why the cycle is recurring instead of making progress.\n"
            f"3. Switch to a non-cyclical strategy or ask the user for clarification."
        )

    elif thrash_type == ThrashType.CYCLIC_WANDERING:
        cycle_tools = " -> ".join(details.get("cycle_tools", ["A", "B", "C"]))
        return (
            f"{header}\n"
            f"You are wandering in a periodic multi-step loop: [{cycle_tools}].\n"
            f"ACTION MANDATE:\n"
            f"1. Halt this cycle. Re-evaluate your primary objective from first principles.\n"
            f"2. Summarize what has failed so far and propose an alternative path."
        )

    elif thrash_type == ThrashType.ERROR_VORTEX:
        tool = details.get("tool", "the tool")
        err = details.get("error_signature", "unknown failure")
        count = details.get("consecutive_errors", 3)
        return (
            f"{header}\n"
            f"Tool '{tool}' has failed {count} times consecutively with the same error:\n"
            f"'{err}'\n"
            f"ACTION MANDATE:\n"
            f"1. Do NOT retry this exact command or invocation.\n"
            f"2. Diagnose why the error is persistent (e.g. invalid path, wrong syntax, or missing dependency).\n"
            f"3. Pivot to an alternate diagnostic or reporting tool."
        )

    elif thrash_type == ThrashType.STAGNANT_PROGRESS:
        return (
            f"{header}\n"
            f"Your last several actions produced identical output with zero state delta.\n"
            f"ACTION MANDATE:\n"
            f"1. Re-read the user instructions to ensure you are progressing toward the goal.\n"
            f"2. Change your query or action parameters to produce meaningful forward progress."
        )

    elif thrash_type == ThrashType.BUDGET_EXCEEDED:
        cost = details.get("cost_usd", 0.0)
        max_cost = details.get("max_cost_usd", 0.0)
        return (
            f"{header}\n"
            f"The allotted execution budget has been reached (${cost:.4f} spent / ${max_cost:.4f} cap).\n"
            f"ACTION MANDATE:\n"
            f"1. Cease all further expensive API and tool invocations immediately.\n"
            f"2. Deliver your best current answer or summary of progress to the user now."
        )

    elif thrash_type == ThrashType.STEP_LIMIT_EXCEEDED:
        steps = details.get("steps", 0)
        max_steps = details.get("max_steps", 0)
        return (
            f"{header}\n"
            f"Maximum step execution depth reached ({steps} / {max_steps} steps).\n"
            f"ACTION MANDATE:\n"
            f"1. Conclude your execution loop.\n"
            f"2. Synthesize your findings and output your final result."
        )

    return f"{header}\nExecution loop detected. Please re-evaluate your plan and change strategy."
