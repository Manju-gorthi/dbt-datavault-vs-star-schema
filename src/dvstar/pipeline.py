"""Run the demo: generate three daily extracts, load them one after another with dbt, and run the analyses.

dbt is started as a subprocess (one process per load) so that every run behaves like a separate
scheduled job. The vault models are incremental: day 1 is a full refresh, days 2 and 3 only append.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DBT_DIR = ROOT / "dbt_project"


def run_dbt(command: str, load_day: int, raw_dir: Path, db_path: Path, full_refresh: bool = False, select: str | None = None):
    env = {**os.environ, "DBT_DUCKDB_PATH": str(db_path)}
    args = [sys.executable, "-c", "from dbt.cli.main import cli; cli()", command,
            "--project-dir", str(DBT_DIR), "--profiles-dir", str(DBT_DIR),
            "--target-path", str(db_path.parent / "dbt_target"), "--log-path", str(db_path.parent / "dbt_logs"),
            "--vars", json.dumps({"load_day": load_day, "raw_dir": str(raw_dir)})]
    if full_refresh:
        args.append("--full-refresh")
    if select:
        args += ["--select", select]
    res = subprocess.run(args, cwd=ROOT, env=env, capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"dbt {command} failed for load day {load_day}:\n{res.stdout[-3000:]}\n{res.stderr[-1500:]}")
    return res.stdout


def run_all(raw_dir: Path, db_path: Path, n_days: int = 3) -> None:
    from .generate import generate
    generate(raw_dir)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    for day in range(1, n_days + 1):
        out = run_dbt("build", day, raw_dir, db_path, full_refresh=(day == 1))
        summary = [ln for ln in out.splitlines() if "Done. PASS" in ln]
        print(f"[load day {day}] {summary[-1].split('Done.')[1].strip() if summary else 'built'}")


if __name__ == "__main__":
    run_all(ROOT / "data" / "raw", ROOT / "data" / "warehouse" / "retail.duckdb")
