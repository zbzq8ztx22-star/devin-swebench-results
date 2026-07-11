#!/usr/bin/env python3
"""Validate SWE-bench agent harness invariants on mock or real eval receipts."""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

DIFF_MODIFIED_FILE_REGEX = re.compile(r"--- a/(.*)")


@dataclass
class GateResult:
    name: str
    passed: bool
    detail: str


@dataclass
class HarnessReport:
    profile: str
    gates: list[GateResult]

    @property
    def passed(self) -> bool:
        return all(g.passed for g in self.gates)


def parse_test_files(test_patch: str) -> list[str]:
    return DIFF_MODIFIED_FILE_REGEX.findall(test_patch)


def check_git_remote_removed(setup_script: str) -> GateResult:
    ok = "git remote remove origin" in setup_script
    return GateResult(
        "git_remote_removed",
        ok,
        "setup_script strips origin remote" if ok else "missing `git remote remove origin`",
    )


def check_test_files_reset(eval_script: str, test_files: list[str]) -> GateResult:
    if not test_files:
        return GateResult("test_file_reset", False, "no test files parsed from test_patch")
    missing = [f for f in test_files if f not in eval_script]
    ok = not missing and "git checkout" in eval_script
    detail = "eval_script resets test files before grading" if ok else f"missing reset for: {missing}"
    return GateResult("test_file_reset", ok, detail)


def check_test_patch_applied(eval_script: str) -> GateResult:
    ok = "git apply" in eval_script and "test_patch" not in eval_script.lower()
    # harness embeds patch via heredoc in apply command
    ok = ok or ("git apply -v -" in eval_script)
    return GateResult(
        "test_patch_apply",
        ok,
        "eval_script applies test_patch via git apply" if ok else "missing git apply for test_patch",
    )


def check_fail_to_pass_manifest(test_files: list[str], eval_script: str) -> GateResult:
    ok = bool(test_files) and any(tf.split("/")[-1] in eval_script for tf in test_files)
    return GateResult(
        "fail_to_pass_manifest",
        ok,
        f"{len(test_files)} test file(s) referenced" if ok else "empty or unreferenced test manifest",
    )


def check_patch_ordering_note(eval_script: str) -> GateResult:
    """Agent patch must persist through test reset; eval applies test_patch then runs tests."""
    reset_idx = eval_script.find("git checkout")
    apply_idx = eval_script.find("git apply")
    ok = reset_idx != -1 and apply_idx != -1 and reset_idx < apply_idx
    return GateResult(
        "patch_ordering",
        ok,
        "test reset precedes test_patch apply (agent patch assumed in tree)" if ok else "unexpected script ordering",
    )


def check_timeout_documented(profile: str) -> GateResult:
    ceilings = {"swebench-lite": 45 * 60, "swebench-devin": 45 * 60, "terminal-bench": 4 * 60 * 60}
    ok = profile in ceilings
    return GateResult(
        "timeout_policy",
        ok,
        f"profile `{profile}` ceiling documented" if ok else f"unknown profile `{profile}`",
    )


def verify_from_scripts(setup_script: str, eval_script: str, test_patch: str, profile: str) -> HarnessReport:
    test_files = parse_test_files(test_patch)
    gates = [
        check_git_remote_removed(setup_script),
        check_test_files_reset(eval_script, test_files),
        check_test_patch_applied(eval_script),
        check_fail_to_pass_manifest(test_files, eval_script),
        check_patch_ordering_note(eval_script),
        check_timeout_documented(profile),
    ]
    return HarnessReport(profile=profile, gates=gates)


def mock_instance() -> dict[str, Any]:
    test_patch = """diff --git a/tests/test_example.py b/tests/test_example.py
--- a/tests/test_example.py
+++ b/tests/test_example.py
@@ -1 +1,2 @@
+# fail-to-pass test
"""
    setup_script = "\n".join(
        [
            "set -euxo pipefail",
            "git clone -o origin --no-tags https://github.com/example/demo demo",
            "cd demo",
            "git reset --hard abc123",
            "git remote remove origin",
            "conda create -n demo python=3.11 -y",
        ]
    )
    eval_script = "\n".join(
        [
            "set -euxo pipefail",
            "cd demo",
            "git checkout abc123 tests/test_example.py",
            "git apply -v - <<'EOF'",
            test_patch,
            "EOF",
            "pytest tests/test_example.py",
        ]
    )
    return {
        "setup_script": setup_script,
        "eval_script": eval_script,
        "test_patch": test_patch,
        "profile": "swebench-devin",
    }


def verify_mock_fail_gate1() -> HarnessReport:
    """Demo receipt that fails test_file_reset (agent left test file dirty)."""
    data = mock_instance()
    # Omit git checkout reset — simulates bad harness
    bad_eval = data["eval_script"].replace("git checkout abc123 tests/test_example.py\n", "")
    report = verify_from_scripts(data["setup_script"], bad_eval, data["test_patch"], data["profile"])
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify SWE-bench harness invariants")
    parser.add_argument("--mock", action="store_true", help="Run bundled mock validation")
    parser.add_argument("--fail-demo", action="store_true", help="Run mock that fails gate 1")
    parser.add_argument("--json", action="store_true", help="Emit JSON report")
    parser.add_argument("--profile", default="swebench-devin", help="Harness profile name")
    args = parser.parse_args()

    if args.fail_demo:
        report = verify_mock_fail_gate1()
    elif args.mock:
        data = mock_instance()
        report = verify_from_scripts(
            data["setup_script"], data["eval_script"], data["test_patch"], data["profile"]
        )
    else:
        parser.error("Specify --mock or --fail-demo (live instance verification coming soon)")

    payload = {
        "profile": report.profile,
        "passed": report.passed,
        "gates": [asdict(g) for g in report.gates],
    }

    if args.json:
        print(json.dumps(payload, indent=2))
    else:
        for gate in report.gates:
            status = "PASS" if gate.passed else "FAIL"
            print(f"[{status}] {gate.name}: {gate.detail}")
        print(f"\nOverall: {'PASS' if report.passed else 'FAIL'}")

    return 0 if report.passed else 1


if __name__ == "__main__":
    sys.exit(main())
