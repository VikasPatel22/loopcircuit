"""Tests for @governed decorator across sync and async workflows."""

import asyncio
from loopcircuit.exceptions import ThrashDetectedError
from loopcircuit.governor import governed


def test_sync_governed_decorator():
    @governed(repetition_threshold=3, on_trip="raise")
    def agent_runner(breaker=None):
        for _ in range(3):
            breaker.record("fetch_data", {"id": 123})
        return "completed"

    try:
        agent_runner()
        assert False, "Should have raised ThrashDetectedError"
    except ThrashDetectedError:
        pass


def test_async_governed_decorator():
    @governed(repetition_threshold=3, on_trip="raise")
    async def async_agent_runner(breaker=None):
        for _ in range(3):
            breaker.record("ping_host", {"ip": "1.1.1.1"})
        return "done"

    try:
        asyncio.run(async_agent_runner())
        assert False, "Should have raised ThrashDetectedError"
    except ThrashDetectedError:
        pass
