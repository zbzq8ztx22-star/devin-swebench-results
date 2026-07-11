"""Tests for scripts/verify_harness.py"""

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "verify_harness.py"


def run_verify(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )


def test_mock_passes_all_gates():
    result = run_verify("--mock", "--json")
    assert result.returncode == 0
    payload = json.loads(result.stdout)
    assert payload["passed"] is True
    assert len(payload["gates"]) >= 6
    assert all(g["passed"] for g in payload["gates"])


def test_fail_demo_gate1():
    result = run_verify("--fail-demo", "--json")
    assert result.returncode == 1
    payload = json.loads(result.stdout)
    assert payload["passed"] is False
    reset_gate = next(g for g in payload["gates"] if g["name"] == "test_file_reset")
    assert reset_gate["passed"] is False


def test_git_remote_gate():
    result = run_verify("--mock", "--json")
    payload = json.loads(result.stdout)
    remote_gate = next(g for g in payload["gates"] if g["name"] == "git_remote_removed")
    assert remote_gate["passed"] is True


def test_patch_ordering_gate():
    result = run_verify("--mock", "--json")
    payload = json.loads(result.stdout)
    ordering = next(g for g in payload["gates"] if g["name"] == "patch_ordering")
    assert ordering["passed"] is True


def test_timeout_policy_gate():
    result = run_verify("--mock", "--json")
    payload = json.loads(result.stdout)
    timeout = next(g for g in payload["gates"] if g["name"] == "timeout_policy")
    assert timeout["passed"] is True


def test_test_patch_apply_gate():
    result = run_verify("--mock", "--json")
    payload = json.loads(result.stdout)
    apply_gate = next(g for g in payload["gates"] if g["name"] == "test_patch_apply")
    assert apply_gate["passed"] is True


def test_fail_to_pass_manifest_gate():
    result = run_verify("--mock", "--json")
    payload = json.loads(result.stdout)
    manifest = next(g for g in payload["gates"] if g["name"] == "fail_to_pass_manifest")
    assert manifest["passed"] is True
