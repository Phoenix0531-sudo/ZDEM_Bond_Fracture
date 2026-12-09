"""Bundled ZDEM export from the 2.0ms biaxial P40 run."""
from pathlib import Path
from zipfile import ZipFile

TITLE = '双轴加载 · P40（2.0ms）'


def write_example(folder):
    archive = Path(__file__).with_name('assets') / 'biaxial-p40.zip'
    with ZipFile(archive) as source:
        source.extractall(folder)
