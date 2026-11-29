"""Tests for loopcircuit CLI auditor."""

import io
import json
import sys
import tempfile
from pathlib import Path
from loopcircuit.cli import audit_trace_file, main


def test_cli_audit_clean_trace():
    with tempfile.NamedTemporaryFile("w+", suffix=".jsonl", delete=False) as tmp:
        tmp.write(json.dumps({"tool": "tool1", "args": {"a": 1}}) + "\n")
        tmp.write(json.dumps({"tool": "tool2", "args": {"b": 2}}) + "\n")
        tmp.flush()
        tmp_path = tmp.name

    try:
        ret = audit_trace_file(tmp_path, repetition_thresh=3)
        assert ret == 0
    finally:
        Path(tmp_path).unlink(missing_ok=True)


def test_cli_audit_thrashed_trace():
    with tempfile.NamedTemporaryFile("w+", suffix=".jsonl", delete=False) as tmp:
        for _ in range(4):
            tmp.write(json.dumps({"tool": "loop_tool", "args": {"k": "same"}}) + "\n")
        tmp.flush()
        tmp_path = tmp.name

    try:
        ret = audit_trace_file(tmp_path, repetition_thresh=3)
        assert ret == 1
    finally:
        Path(tmp_path).unlink(missing_ok=True)
