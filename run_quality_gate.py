"""
Single-command local Quality Gate runner for TUQS (Module 8 - Impl-2).
Executes:
  1. Ruff static lint check
  2. Pytest suite (unit, integration, OpenAPI contract, branch coverage >= 90%, same as CI)
  3. Optional Playwright E2E suite (--e2e) with forensic trace capture
"""
import argparse
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def _run(cmd: list[str], cwd: Path) -> int:
    print(f"\n>>> Running: {' '.join(cmd)} (cwd={cwd})")
    proc = subprocess.run(cmd, cwd=str(cwd))
    return proc.returncode


def main() -> int:
    parser = argparse.ArgumentParser(description="Run TUQS Impl-2 Quality Gate checks.")
    parser.add_argument(
        "--e2e",
        action="store_true",
        help="Also install Playwright deps (if needed) and run E2E browser tests with trace capture.",
    )
    args = parser.parse_args()

    rc = _run([sys.executable, "-m", "ruff", "check", "."], ROOT)
    if rc != 0:
        print("FAIL: Ruff lint check failed.")
        return rc

    rc = _run(
        [
            sys.executable,
            "-m",
            "pytest",
            "--cov=src",
            "--cov-branch",
            "--cov-report=term-missing",
            "--cov-fail-under=90",
        ],
        ROOT,
    )
    if rc != 0:
        print("FAIL: Pytest suite failed.")
        return rc

    if args.e2e:
        e2e_dir = ROOT / "tests" / "e2e"
        npm = shutil.which("npm")
        npx = shutil.which("npx")
        if not npm or not npx:
            print("FAIL: Node.js/npm/npx are required for --e2e.")
            return 1
        if not (e2e_dir / "node_modules").exists():
            rc = _run([npm, "ci"], e2e_dir)
            if rc != 0:
                return rc
        rc = _run([npx, "playwright", "test", "--trace", "on"], e2e_dir)
        if rc != 0:
            print("FAIL: Playwright E2E suite failed.")
            return rc

    print("\nQUALITY GATE RESULT: PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
