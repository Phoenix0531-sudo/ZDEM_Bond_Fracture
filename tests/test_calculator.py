"""Business tests for bond endpoint mapping and line packing."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.calculator import bonds_to_line_data, build_bond_endpoint_coords  # noqa: E402
from core.parser import scan_directory  # noqa: E402


def test_build_bond_endpoint_coords_happy_path():
    xy = np.array([[0.0, 0.0], [1.0, 2.0], [3.0, 4.0]], dtype=np.float64)
    id_to_index = {10: 0, 20: 1, 30: 2}
    pairs = np.array([[10, 20], [20, 30]], dtype=np.int64)
    xy1, xy2, valid = build_bond_endpoint_coords(pairs, xy, id_to_index)
    assert valid.all()
    np.testing.assert_array_equal(xy1, [[0.0, 0.0], [1.0, 2.0]])
    np.testing.assert_array_equal(xy2, [[1.0, 2.0], [3.0, 4.0]])


def test_build_bond_endpoint_coords_missing_id():
    xy = np.array([[0.0, 0.0], [1.0, 1.0]], dtype=np.float64)
    id_to_index = {1: 0, 2: 1}
    pairs = np.array([[1, 2], [1, 99]], dtype=np.int64)
    xy1, xy2, valid = build_bond_endpoint_coords(pairs, xy, id_to_index)
    assert valid.tolist() == [True, False]
    assert len(xy1) == 1


def test_build_bond_endpoint_coords_empty():
    xy1, xy2, valid = build_bond_endpoint_coords(
        np.empty((0, 2), dtype=np.int64),
        np.empty((0, 2), dtype=np.float64),
        {},
    )
    assert len(xy1) == 0 and len(xy2) == 0 and len(valid) == 0


def test_bonds_to_line_data_pairs_layout():
    xy1 = np.array([[0.0, 0.0], [1.0, 1.0]], dtype=np.float64)
    xy2 = np.array([[2.0, 0.0], [3.0, 1.0]], dtype=np.float64)
    xs, ys = bonds_to_line_data(xy1, xy2)
    assert xs.tolist() == [0.0, 2.0, 1.0, 3.0]
    assert ys.tolist() == [0.0, 0.0, 1.0, 1.0]


def test_scan_directory_empty(tmp_path):
    base, steps = scan_directory(str(tmp_path))
    assert base == ""
    assert steps == []


def test_scan_directory_with_ini_and_steps(tmp_path):
    (tmp_path / "all_0000000000_ini.dat").write_text("x", encoding="utf-8")
    (tmp_path / "all_0000000100.dat").write_text("x", encoding="utf-8")
    (tmp_path / "all_0000000200.dat").write_text("x", encoding="utf-8")
    base, steps = scan_directory(str(tmp_path))
    assert base.endswith("_ini.dat")
    assert [s for s, _ in steps] == [100, 200]
