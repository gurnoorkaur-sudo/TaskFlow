"""Run the test suite and save the output as submission evidence.

The saved transcript is what the report quotes, so it always matches the code
in the repository at the time the evidence was generated.

Usage::

    python scripts/run_tests.py
"""

from __future__ import annotations

import subprocess
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src import config  # noqa: E402


def main() -> int:
    config.ensure_directories()
    started = datetime.now()
    completed = subprocess.run(
        [sys.executable, "-m", "pytest", "-q"],
        cwd=ROOT,
        text=True,
        capture_output=True,
        encoding="utf-8",
        errors="replace",
    )
    elapsed = (datetime.now() - started).total_seconds()
    body = (completed.stdout + completed.stderr).rstrip()
    target = config.TRACES_DIR / "08_test_run.txt"
    content = (
        "Phase 4 evidence - automated test suite\n"
        f"Captured: {started.strftime('%Y-%m-%d %H:%M:%S')}\n"
        "Command: python scripts/run_tests.py\n"
        f"Interpreter: {sys.version.split()[0]} ({sys.executable})\n"
        f"Duration: {elapsed:.2f} s\n"
        f"Exit code: {completed.returncode}\n"
        f"{'=' * 72}\n\n"
        f"{body}\n"
    )
    target.write_text(content, encoding="utf-8")
    print(body)
    print(f"\nSaved test transcript to {target.relative_to(config.BASE_DIR)}")
    return completed.returncode


if __name__ == "__main__":
    raise SystemExit(main())
