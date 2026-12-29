"""Interactive particle selection and CSV export."""
from itertools import chain
from pathlib import Path

import pyqtgraph as pg
from pyqtgraph.Qt import QtCore, QtWidgets as Qt

from core.calculator import region_counts, filter_particles_in_rect, write_csv
from visualizer.specimen import Particles, SelectionBox, fit, specimen_plot
from visualizer.theme import ACTIVE, card


class SelectionWindow(Qt.QMainWindow):
    def __init__(self, baseline, current, timestep, data_dir):
        super().__init__()
        self.setWindowTitle(f'区域损伤 · 时间步 {timestep}')
        self.resize(680, 740)
        self.current, self.data_dir = current, Path(data_dir)
        self.baseline = baseline
        self.region = self.report = None
        central, layout = card()
        self.setCentralWidget(central)
        layout.addWidget(Qt.QLabel('按住鼠标左键拖出选区。滚轮缩放，锁定选区后可拖动视图。'))
        self.box = SelectionBox()
        self.box.draw.connect(self.draw)
        self.plot = specimen_plot(self.box)
        layout.addWidget(self.plot, 1)
        self.particles = Particles(self.plot)
        self.particles.set_frame(current)
        fit(self.plot, [current])
        self.status = Qt.QLabel('画出选区后，这里会显示该区域的断裂粘结数。')
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        controls = Qt.QHBoxLayout()
        self.lock = Qt.QCheckBox('锁定选区')
        self.lock.setEnabled(False)
        self.lock.toggled.connect(self.toggle_lock)
        controls.addWidget(self.lock)
        controls.addStretch()
        self.export_button = Qt.QPushButton('导出选区 CSV…')
        self.export_button.setEnabled(False)
        self.export_button.clicked.connect(self.export)
        controls.addWidget(self.export_button)
        layout.addLayout(controls)

    def draw(self, pos, size, start, finish):
        if start or self.region is None:
            if self.region is not None:
                self.plot.removeItem(self.region)
            self.region = pg.RectROI(pos, size, pen=pg.mkPen(ACTIVE, width=1.25))
            self.region.addScaleHandle((0, 0), (1, 1))
            self.region.sigRegionChanged.connect(self.update_selection)
            self.plot.addItem(self.region, ignoreBounds=True)
            self.lock.setEnabled(True)
            self.update_selection()
            return
        self.region.setPos(pos, update=False)
        self.region.setSize(size, update=False)
        self.region.stateChanged(finish=finish)

    def toggle_lock(self, locked):
        self.box.locked = locked
        self.region.translatable = self.region.resizable = not locked
        for handle in self.region.getHandles():
            handle.setVisible(not locked)

    def update_selection(self):
        x, y = self.region.pos()
        w, h = self.region.size()
        rect = x, y, x + w, y + h
        frame = self.current
        mask = filter_particles_in_rect(frame.particle_xy, rect)
        points, ids = frame.particle_xy[mask], frame.particle_ids[mask]
        self.particles.highlight(points)
        initial, broken = region_counts(self.baseline, frame, ids)
        rate = broken / initial if initial else None
        if rate is not None:
            message = f'{len(ids)} 个颗粒 · 初始粘结 {initial} 条 · 断裂 {broken} 条 · 损伤率 {rate:.2%}'
        elif len(ids):
            message = f'{len(ids)} 个颗粒 · 无初始粘结'
        else:
            message = '选区内没有颗粒，请重新拖选。'
        self.status.setText(message)
        self.export_button.setEnabled(bool(len(ids)))
        self.report = rect, ids, initial, broken, rate

    def export(self):
        default = self.data_dir / f'roi_report_step_{self.current.timestep}.csv'
        path, _ = Qt.QFileDialog.getSaveFileName(self, '保存选区报告', str(default), 'CSV 文件 (*.csv)')
        if path:
            try:
                rect, ids, initial, broken, rate = self.report
                report = [('# ZDEM ROI Analysis Result',), ('Analysis_Step', self.current.timestep), ('Area_Rect', str(rect)),
                          ('Particle_Count', len(ids)), ('Initial_Bonds', initial), ('Broken_Bonds', broken),
                          ('Damage_Rate', f'{rate:.6%}' if rate is not None else ''), ('# Captured Particle IDs',)]
                write_csv(path, chain(report, ((pid,) for pid in ids)), encoding='utf-8-sig')
                self.status.setText(f'选区报告已保存到 {path}')
            except OSError as exc:
                Qt.QMessageBox.warning(self, '保存失败', str(exc))
