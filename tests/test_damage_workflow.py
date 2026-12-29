from pathlib import Path

import pytest

from core.calculator import BondIndex, analyze_directory, bond_set, export_series
from core.parser import load_directory, parse_timestep, scan_directory, time_slice


BALLS = '... wall data\n3 40 70 80 1 5\n... ball data\n0 10 40 50 1 0\n1 20 50 60 1 0\n2 30 60 70 1 6\n... bond data\n'


def write_frames(folder, *frames):
    for name, bonds in zip(('all_0_ini.dat', 'all_10.dat', 'all_20.dat', 'all_30.dat'), frames):
        (Path(folder) / name).write_text(BALLS + bonds, encoding='utf-8')


def test_all_bonds_break_and_reappear(tmp_path):
    write_frames(tmp_path, '10 20\n20 10\n20 30\n30 40\n', '20 10\n20 30\n', '10 30\n', '20 10\n')
    baseline, frames = load_directory(tmp_path, 'ALL')
    rows, csv_path = export_series(tmp_path, 'ALL', baseline, frames)
    assert csv_path.is_file()
    assert [row.n_base for row in rows] == [2, 2, 2]
    assert [row.n_alive for row in rows] == [2, 0, 1]
    assert [row.newly_broken for row in rows] == [0, 2, 0]
    assert [row.damage_rate for row in rows] == [0, 1, 0.5]
    assert [row.is_peak_velocity for row in rows] == [False, True, False]
    filtered, frames = load_directory(tmp_path, '0')
    empty = parse_timestep(tmp_path / frames[1][1], 20, '0')
    assert empty.bond_pairs.shape == (0, 2)
    assert analyze_directory(tmp_path, '0', filtered, frames)[1].damage_rate == 1
    assert BondIndex(bond_set(baseline.bond_pairs) - bond_set(empty.bond_pairs)).count({10, 20}) == 1


@pytest.mark.parametrize('x,y', [(25001, 0), (0, -25001)])
def test_displacement_preserves_existing_bond(tmp_path, x, y):
    source = '... ball data\n0 1 {x} {y} 1 0\n1 2 24999 0 1 0\n... bond data\n1 2\n'
    (tmp_path / 'all_0_ini.dat').write_text(source.format(x=25000, y=0))
    (tmp_path / 'all_1.dat').write_text(source.format(x=x, y=y))
    baseline, frames = load_directory(tmp_path, 'ALL')
    row, = analyze_directory(tmp_path, 'ALL', baseline, frames)
    assert (row.n_alive, row.n_broken, row.damage_rate) == (1, 0, 0)
    frame = parse_timestep(tmp_path / frames[0][1], 1)
    assert frame.particle_xy[0].tolist() == [x, y]


def test_multistage_export_uses_explicit_reference(tmp_path):
    write_frames(tmp_path, '10 20\n', '10 20\n', '', '')
    (tmp_path / 'all_20_ini.dat').write_text(BALLS + '10 20\n')
    base, frames = load_directory(tmp_path, 'ALL')
    assert base.timestep == 0
    assert [row.n_broken for row in analyze_directory(tmp_path, 'ALL', base, frames)] == [0, 1, 1]
    selected = analyze_directory(tmp_path, 'ALL', base, frames, 20, 20)
    assert len(selected) == 1 and selected[0].newly_broken == 1 and selected[0].is_peak_velocity
    assert time_slice(frames, 11, 29) == slice(1, 2)
    with pytest.raises(ValueError, match='起始步'):
        time_slice(frames, 30, 10)
    with pytest.raises(ValueError, match='没有过程帧'):
        time_slice(frames, 31, 40)
    assert scan_directory(tmp_path, 20)[1] == [(30, 'all_30.dat')]
    with pytest.raises(ValueError, match='找不到'):
        scan_directory(tmp_path, 10)


def test_preparation_and_later_checkpoints(tmp_path):
    write_frames(tmp_path, '', '10 20\n', '10 20\n', '')
    for step in (10, 30):
        (tmp_path / f'all_{step}_ini.dat').write_text(BALLS + '10 20\n')
    (tmp_path / 'all_40.dat').write_text(BALLS)
    base, frames = load_directory(tmp_path, 'ALL')
    assert base.timestep == 10
    assert [s for s, _ in frames] == [20, 30, 40]
    assert scan_directory(tmp_path, 30)[1] == [(40, 'all_40.dat')]


def test_missing_or_ambiguous_frames_fail_before_export(tmp_path):
    write_frames(tmp_path, '10 20\n', '')
    baseline, frames = load_directory(tmp_path, 'ALL')
    (tmp_path / 'all_10.dat').unlink()
    with pytest.raises(FileNotFoundError):
        export_series(tmp_path, 'ALL', baseline, frames)
    assert not (tmp_path / 'results').exists()
    for name in ('all_10.dat', 'all_010.dat'):
        (tmp_path / name).write_text('', encoding='utf-8')
    with pytest.raises(ValueError, match='同一时间步'):
        scan_directory(tmp_path)
    (tmp_path / 'all_010.dat').unlink()
    with pytest.raises(ValueError, match='缺少'):
        export_series(tmp_path, 'ALL', baseline, frames)
