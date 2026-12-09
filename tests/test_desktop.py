import csv
from pathlib import Path

from pyqtgraph.Qt import QtCore, QtWidgets

from visualizer.main_window import MainWindow
from visualizer.playback_view import PlaybackWindow
from visualizer.selection_view import SelectionWindow


def test_example_replay_and_report_survive_shutdown(tmp_path, monkeypatch):
    monkeypatch.setenv('QT_QPA_PLATFORM', 'offscreen')
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    window = MainWindow()

    def finish_job():
        loop = QtCore.QEventLoop()
        window.job.finished.connect(loop.quit)
        QtCore.QTimer.singleShot(5000, loop.quit)
        loop.exec_()
        assert window.job is None

    window.example()
    finish_job()
    assert window.table.rowCount() == 10
    assert '37.70%' in window.chart_title.text()
    window.playback()
    window.playback()
    app.sendPostedEvents(None, QtCore.QEvent.DeferredDelete)
    player, = window.findChildren(PlaybackWindow)
    assert player.timer.isActive()
    player.step(1)
    assert player.slider.value() == 1 and not player.timer.isActive()

    monkeypatch.setattr(QtCore.QStandardPaths, 'writableLocation', lambda _: str(tmp_path))
    window.roi()
    finish_job()
    roi = window.findChild(SelectionWindow)
    x, y = roi.current.particle_xy[0]
    roi.draw((x - 0.01, y - 0.01), (0.02, 0.02), True, True)
    assert '无初始粘结' in roi.status.text()
    monkeypatch.setattr(QtWidgets.QFileDialog, 'getSaveFileName', lambda _, title, path, kind: (path, kind))
    roi.export()
    example = Path(window.demo.name)
    window.close()
    assert not example.exists()
    with (tmp_path / 'roi_report_step_18000.csv').open(encoding='utf-8-sig', newline='') as file:
        assert ['Damage_Rate', ''] in list(csv.reader(file))
