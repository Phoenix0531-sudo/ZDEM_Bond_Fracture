from collections import Counter

from core.calculator import analyze_directory
from core.parser import load_directory, parse_baseline, parse_timestep
from visualizer.example import write_example


def test_bundled_biaxial_export(tmp_path):
    write_example(tmp_path)
    baseline, frames = load_directory(tmp_path, '  ')
    report = analyze_directory(tmp_path, '', baseline, frames)
    assert len(baseline.particle_ids) == 2009
    assert [row.timestep for row in report] == list(range(10800, 18001, 800))
    assert [row.n_broken for row in report] == [1, 18, 146, 502, 955, 1191, 1373, 1474, 1585, 1682]
    assert report[-1].n_base == 4461
    for step, name in frames:
        colors = Counter(parse_timestep(tmp_path / name, step, '').particle_colors)
        assert len(colors) == 7 and (colors['1'], colors['5']) == (226, 223)
    for group, count in [('1', 226), ('5', 223)]:
        filtered, _ = load_directory(tmp_path, group)
        step, name = frames[-1]
        assert filtered.particle_colors == [group] * count
        assert parse_timestep(tmp_path / name, step, group).particle_colors == [group] * count


def test_zdem_geometry_ignores_following_material_table(tmp_path):
    file = tmp_path / 'all_0_ini.dat'
    file.write_text('ball data ...\nball num : 2\nindex id x y rad color\n'
                    '0 10 40 50 1 0\n1 20 50 60 1 0\n'
                    'index id m fric damp kn\n0 10 3 0.3 0.4 0\n'
                    'bond data ...\nid1 id2 Fn\n10 20 0.0\n', encoding='utf-8')
    baseline = parse_baseline(file)
    assert baseline.particle_ids.tolist() == [10, 20]
    assert baseline.bond_pairs.tolist() == [[10, 20]]
