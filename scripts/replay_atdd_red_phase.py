"""
Story 8.4 (Flow A, ATDD-First) red-phase REPLAY.

The console log of the original red-phase run was not preserved. This script
reproduces the red -> green cycle on demand so the evidence can be re-generated
by any evaluator. It does not claim to be the original chronological run.

It copies the project to a temporary directory and runs
tests/integration/test_story_8_4_atomic_reservation.py three times:

  1. RED (pre-implementation): SQLQuotaRepository.reserve_tokens is the bare port
     stub raising NotImplementedError, i.e. the state before production code.
  2. RED (naive implementation): a check-then-act read-modify-write in Python,
     the overdraft bug that Invariant AD-19 forbids.
  3. GREEN: the unmodified production code (atomic conditional UPDATE).

Usage (from academic-ai-compute-tuqs/):
    python scripts/replay_atdd_red_phase.py [--output docs/evidence/atdd-red-phase-8-4-replay.txt]
"""
import argparse
import datetime as dt
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEST_FILE = "tests/integration/test_story_8_4_atomic_reservation.py"
REPO_FILE = Path("src/adapters/outbound/sql_repository.py")
COPY_ITEMS = ["src", "tests", "migrations", "alembic.ini", "pyproject.toml"]

METHOD_PATTERN = re.compile(
    r"    def reserve_tokens\(.*?(?=\n    def bulk_reset_daily_quotas)", re.DOTALL
)

STUB_IMPLEMENTATION = '''    def reserve_tokens(
        self, user_id: str, date: str, requested_tokens: int, default_limit: int
    ) -> UserQuota:
        # Red phase: port declared, production behaviour not written yet.
        raise NotImplementedError("reserve_tokens is unimplemented (ATDD red phase)")
'''

NAIVE_IMPLEMENTATION = '''    def reserve_tokens(
        self, user_id: str, date: str, requested_tokens: int, default_limit: int
    ) -> UserQuota:
        # Red phase: naive check-then-act read-modify-write (violates AD-19).
        quotas = UserQuotaDB.__table__
        insert = _dialect_insert(self.session.get_bind().dialect.name)
        self.session.execute(
            insert(quotas)
            .values(user_id=user_id, date=date, tokens_used=0, token_limit=default_limit)
            .on_conflict_do_nothing(index_elements=["user_id", "date"])
        )
        self.session.commit()
        row = self.session.execute(
            select(UserQuotaDB.tokens_used, UserQuotaDB.token_limit).where(
                UserQuotaDB.user_id == user_id, UserQuotaDB.date == date
            )
        ).one()
        used, limit = row.tokens_used, row.token_limit
        if used + requested_tokens > limit:
            raise QuotaExceededError(
                remaining_tokens=max(0, limit - used), requested_tokens=requested_tokens
            )
        new_used = used + requested_tokens
        self.session.execute(
            update(quotas)
            .where(quotas.c.user_id == user_id, quotas.c.date == date)
            .values(tokens_used=new_used)
        )
        self.session.commit()
        return UserQuota(user_id=user_id, date=date, token_limit=limit, tokens_used=new_used)
'''


def _copy_project(dest: Path) -> None:
    for item in COPY_ITEMS:
        source = ROOT / item
        if source.is_dir():
            shutil.copytree(
                source,
                dest / item,
                ignore=shutil.ignore_patterns("__pycache__", "node_modules", "test-results",
                                              "playwright-report", "*.db"),
            )
        else:
            shutil.copy2(source, dest / item)


def _mutate(dest: Path, implementation: str | None) -> None:
    if implementation is None:
        return
    target = dest / REPO_FILE
    source = target.read_text(encoding="utf-8")
    mutated, count = METHOD_PATTERN.subn(implementation.rstrip("\n"), source)
    if count != 1:
        raise RuntimeError("reserve_tokens method not found; replay cannot be applied")
    target.write_text(mutated, encoding="utf-8")


def _run_phase(label: str, implementation: str | None) -> tuple[int, str]:
    with tempfile.TemporaryDirectory(prefix="atdd-replay-") as tmp:
        work = Path(tmp)
        _copy_project(work)
        _mutate(work, implementation)
        env = dict(os.environ, PYTHONPATH=str(work), PYTHONDONTWRITEBYTECODE="1")
        proc = subprocess.run(
            [sys.executable, "-m", "pytest", TEST_FILE, "-p", "no:cacheprovider",
             "-o", "addopts=", "-q", "--tb=line", "--no-header", "-rfE",
             "--show-capture=no", "-W", "ignore::DeprecationWarning"],
            cwd=work, env=env, capture_output=True, text=True,
        )
    header = f"\n===== {label} | exit code {proc.returncode} =====\n"
    command = f"$ python -m pytest {TEST_FILE} -q --tb=line -rfE\n"
    return proc.returncode, header + command + proc.stdout + proc.stderr


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    parser.add_argument("--output", type=Path, default=None)
    args = parser.parse_args()

    phases = [
        ("PHASE 1 - RED (pre-implementation stub: NotImplementedError)", STUB_IMPLEMENTATION, False),
        ("PHASE 2 - RED (naive check-then-act read-modify-write)", NAIVE_IMPLEMENTATION, False),
        ("PHASE 3 - GREEN (production atomic conditional UPDATE)", None, True),
    ]
    report = [
        "Story 8.4 / AD-19 - ATDD red-phase REPLAY (Flow A)",
        "Generated: " + dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        f"Python {platform.python_version()} on {platform.system()} {platform.release()}",
        "NOTE: retroactive, reproducible replay. The original chronological red-phase",
        "console log was not preserved; this file does not claim to be that run.",
    ]
    ok = True
    for label, implementation, expect_pass in phases:
        code, output = _run_phase(label, implementation)
        report.append(output)
        ok = ok and ((code == 0) == expect_pass)
    report.append(f"\nREPLAY VERDICT: {'OK (red, red, green)' if ok else 'UNEXPECTED RESULT'}\n")
    text = "\n".join(report)
    print(text)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text, encoding="utf-8")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
