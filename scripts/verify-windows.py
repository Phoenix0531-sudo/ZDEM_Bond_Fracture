"""Exercise the actual Windows distributions using the checked-in example."""
import csv
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / 'dist'
PACKAGE = 'ZDEM-Bond-Fracture-Windows-x64'
EXPECTED_BROKEN = [1, 18, 146, 502, 955, 1191, 1373, 1474, 1585, 1682]


def verify(exe, data, cwd):
    output = data / 'results/damage_evolution.csv'
    output.unlink(missing_ok=True)
    subprocess.run([str(exe), '--cli', '-d', str(data), '-m', '0'], cwd=cwd, check=True, timeout=60)
    with output.open(encoding='utf-8-sig', newline='') as file:
        rows = list(csv.DictReader(file))
    if ([int(row['timestep']) for row in rows] != list(range(10800, 18001, 800))
            or [int(row['n_broken']) for row in rows] != EXPECTED_BROKEN
            or any(int(row['n_base']) != 4461 for row in rows)
            or rows[-1]['damage_rate'] != '0.37704551'):
        raise RuntimeError(f'Unexpected P40 damage report from {exe.name}')
    print(f'{exe.name}: verified {len(rows)} timesteps and final damage {float(rows[-1]["damage_rate"]):.2%}')


def main():
    with TemporaryDirectory(prefix='zdem-dist-') as tmp:
        root = Path(tmp)
        data = root / '\u53cc\u8f74 \u7b97\u4f8b'
        with ZipFile(ROOT / 'visualizer/assets/biaxial-p40.zip') as example:
            example.extractall(data)
        standalone = root / 'Standalone application.exe'
        shutil.copy2(DIST / f'{PACKAGE}.exe', standalone)
        verify(standalone, data, root)
        with ZipFile(DIST / f'{PACKAGE}.zip') as archive:
            archive.extractall(root / 'Unpacked application')
        verify(root / 'Unpacked application/ZDEM-Bond-Fracture/ZDEM-Bond-Fracture.exe', data, root)


if __name__ == '__main__':
    main()
