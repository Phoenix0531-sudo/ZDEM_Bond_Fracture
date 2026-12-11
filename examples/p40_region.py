"""Reproduce the published P40 region using only the bundled snapshots."""
from pathlib import Path
from tempfile import TemporaryDirectory

from core.calculator import BondIndex, bond_set, filter_particles_in_rect
from core.parser import load_directory, parse_timestep
from visualizer.example import write_example


def main():
    with TemporaryDirectory() as tmp:
        directory = Path(tmp)
        write_example(directory)
        baseline, frames = load_directory(directory, 'ALL')
        step = 18000
        frame = parse_timestep(directory / dict(frames)[step], step)
        rect = (1700, 7900, 6400, 10100)
        selected = set(frame.particle_ids[filter_particles_in_rect(frame.particle_xy, rect)].tolist())
        initial = bond_set(baseline.bond_pairs)
        missing = initial - bond_set(frame.bond_pairs)
        local_initial = BondIndex(initial).count(selected)
        local_missing = BondIndex(missing).count(selected)
        print(f'Step {step:,} | Global: {len(missing):,}/{len(initial):,} = {len(missing)/len(initial):.2%}')
        print(f'ROI: {len(selected)} particles | {local_missing:,}/{local_initial:,} = {local_missing/local_initial:.2%}')


if __name__ == '__main__':
    main()
