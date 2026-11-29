"""Command-line interface (CLI) and trace auditor for loopcircuit."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import List, Optional

from loopcircuit.circuit import CircuitBreaker


def audit_trace_file(
    file_path: str,
    max_steps: int = 30,
    max_cost: float = 5.0,
    repetition_thresh: int = 3,
    output_json: bool = False
) -> int:
    """Replays an agent execution log (JSONL) through CircuitBreaker to identify thrash events."""
    path = Path(file_path)
    if not path.is_file():
        print(f"Error: Trace file not found: {file_path}", file=sys.stderr)
        return 1

    breaker = CircuitBreaker(
        max_steps=max_steps,
        max_cost_usd=max_cost,
        repetition_threshold=repetition_thresh,
        on_trip="intervene",
    )

    events: List[dict] = []
    line_num = 0

    with path.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            line_num += 1
            try:
                item = json.loads(line)
            except json.JSONDecodeError:
                continue

            tool = item.get("tool") or item.get("tool_name") or item.get("action") or "unknown"
            args = item.get("args") or item.get("arguments") or {}
            result = item.get("result") or item.get("observation")
            error = item.get("error")
            cost = float(item.get("cost") or item.get("cost_usd") or 0.0)
            tokens = int(item.get("tokens") or item.get("tokens_used") or 0)

            intervention = breaker.record(
                tool_name=tool,
                arguments=args,
                result=result,
                error=error,
                cost_usd=cost,
                tokens_used=tokens,
            )

            if intervention.thrash_type:
                events.append({
                    "line": line_num,
                    "step": breaker.metrics.total_steps,
                    "type": intervention.thrash_type.value,
                    "reason": intervention.reason,
                })

    metrics = breaker.metrics.to_dict()

    if output_json:
        print(json.dumps({"metrics": metrics, "thrash_events": events}, indent=2))
    else:
        print("=" * 65)
        print("loopcircuit Trace Audit Summary")
        print("=" * 65)
        print(f"Total Steps Replayed:  {metrics['total_steps']}")
        print(f"Total Cost Incurred:   ${metrics['total_cost_usd']:.4f}")
        print(f"Tokens Consumed:       {metrics['total_tokens']}")
        print(f"Thrash Events Caught:  {len(events)}")
        print(f"Final Circuit State:   {metrics['state'].upper()}")

        if events:
            print("\n[!] DETECTED FAILURE PATTERNS:")
            for ev in events:
                print(f"  - Step {ev['step']} (line {ev['line']}): [{ev['type'].upper()}] {ev['reason']}")
        else:
            print("\n✅ Trace is clean: No repetitive loops, oscillations, or vortex traps found.")
        print("=" * 65)

    return 0 if not events else 1


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        prog="loopcircuit",
        description="Autonomous agent loop governor, circuit-breaker, and trace auditor."
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    # Subcommand: audit
    audit_cmd = subparsers.add_parser("audit", help="Audit an agent JSONL execution trace for loop patterns.")
    audit_cmd.add_argument("file", help="Path to agent execution trace (.jsonl).")
    audit_cmd.add_argument("--max-steps", type=int, default=30, help="Max step budget threshold.")
    audit_cmd.add_argument("--max-cost", type=float, default=5.0, help="Max financial budget threshold.")
    audit_cmd.add_argument("--repeat-limit", type=int, default=3, help="Consecutive repetition threshold.")
    audit_cmd.add_argument("--json", action="store_true", help="Output audit report as formatted JSON.")

    args = parser.parse_args(argv)

    if args.command == "audit":
        return audit_trace_file(
            file_path=args.file,
            max_steps=args.max_steps,
            max_cost=args.max_cost,
            repetition_thresh=args.repeat_limit,
            output_json=args.json,
        )

    return 0


if __name__ == "__main__":
    sys.exit(main())
