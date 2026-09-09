"""End-to-end CLI test: synthetic dataset -> mode-0 batch -> damage CSV."""

from __future__ import annotations

import csv
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MAIN = ROOT / "main.py"

BALLS = [(pid, 1000.0 * pid, 5000.0, 100.0, "0") for pid in range(1, 6)]  # sample color 0
FULL_BONDS = [(1, 2), (2, 3), (3, 4), (4, 5)]


def _dat(bonds: list[tuple[int, int]]) -> str:
    lines = ["ZDEM bonded pack export", "... ball data"]
    lines += [f"{i} {pid} {x} {y} {r} {c}" for i, (pid, x, y, r, c) in enumerate(BALLS)]
    lines.append("... bond data")
    lines += [f"{a} {b}" for a, b in bonds]
    return "\n".join(lines) + "\n"


def test_mode0_batch_produces_damage_csv(tmp_path):
    (tmp_path / "all_1000_ini.dat").write_text(_dat(FULL_BONDS), encoding="utf-8")
    (tmp_path / "all_2000.dat").write_text(_dat(FULL_BONDS), encoding="utf-8")  # intact
    (tmp_path / "all_3000.dat").write_text(
        _dat([(1, 2), (2, 3), (4, 5)]), encoding="utf-8"
    )  # bond (3,4) broken

    proc = subprocess.run(
        [sys.executable, str(MAIN), "--cli", "-d", str(tmp_path), "-m", "0", "-g", "ALL"],
        cwd=str(tmp_path), capture_output=True, text=True, timeout=120,
    )
    assert proc.returncode == 0, proc.stderr or proc.stdout

    out = tmp_path / "results" / "damage_evolution.csv"
    assert out.exists(), f"CSV not produced; stdout={proc.stdout}"

    rows = list(csv.reader(out.read_text(encoding="utf-8").splitlines()))
    assert rows[0][:4] == ["timestep", "n_base", "n_alive", "n_broken"]
    by_step = {r[0]: r for r in rows[1:]}
    assert set(by_step) == {"2000", "3000"}
    # baseline topological count = 4 bonds
    assert by_step["2000"][2] == "4" and by_step["2000"][3] == "0"
    # one bond broken at step 3000
    assert by_step["3000"][2] == "3" and by_step["3000"][3] == "1"
