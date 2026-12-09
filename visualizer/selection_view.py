"""Interactive particle selection and CSV export."""
from itertools import chain
from pathlib import Path

import pyqtgraph as pg
from pyqtgraph.Qt import QtCore, QtWidgets as Qt

from core.calculator import BondIndex, bond_set, filter_particles_in_rect, write_csv
from visualizer.theme import ACTIVE, card, style_axes

# ZDEM 2.3 PostScript sphere fills, circle0 through circle9.
PARTICLE_COLORS = dict(enumerate(('#D9D9D9', '#00FF00', '#FFFF00', '#FF0000', '#F2F2F2',
                                  '#262626', '#808080', '#0000FF', '#00FFFF', '#FF00FF')))


def specimen_plot(view_box=None):
    plot = pg.PlotWidget(viewBox=view_box, background='w')
    plot.setAspectLocked(True)
    style_axes(plot)
    return plot


def dots(plot, color):
    item = pg.ScatterPlotItem(pxMode=False, brush=pg.mkBrush(color), pen=None, antialias=True)
    plot.addItem(item)
    return item


def draw_particles(item, frame):
    brushes = {}
    for color in set(frame.particle_colors):
        index = int(color) if color.isdecimal() else None
        brushes[color] = pg.mkBrush(PARTICLE_COLORS.get(index, '#64748B'))
    options = {'brush': [brushes[color] for color in frame.particle_colors]} if brushes else {}
    item.setData(x=frame.particle_xy[:, 0], y=frame.particle_xy[:, 1], size=frame.particle_radii * 2, **options)


class SelectionBox(pg.ViewBox):
    draw = QtCore.Signal(object, object, bool, bool)
    locked = False

    def mouseDragEvent(self, event, axis=None):
        if axis is not None or self.locked or event.button() != QtCore.Qt.MouseButton.LeftButton:
            return super().mouseDragEvent(event, axis)
        event.accept()
        a, b = map(self.mapToView, (event.buttonDownPos(), event.pos()))
        pos = min(a.x(), b.x()), min(a.y(), b.y())
        size = abs(a.x() - b.x()), abs(a.y() - b.y())
        self.draw.emit(pos, size, event.isStart(), event.isFinish())


class SelectionWindow(Qt.QMainWindow):
    def __init__(self, baseline, current, timestep, data_dir):
        super().__init__()
        self.setWindowTitle(f'区域损伤 · 时间步 {timestep}')
        self.resize(680, 740)
        self.current, self.data_dir = current, Path(data_dir)
        initial = bond_set(baseline.bond_pairs)
        self.initial = BondIndex(initial)
        self.broken = BondIndex(initial - bond_set(current.bond_pairs))
        self.region = self.report = None
        central, layout = card()
        self.setCentralWidget(central)
        layout.addWidget(Qt.QLabel('按住鼠标左键拖出选区。滚轮缩放，锁定选区后可拖动视图。'))
        self.box = SelectionBox()
        self.box.draw.connect(self.draw)
        self.plot = specimen_plot(self.box)
        layout.addWidget(self.plot, 1)
        draw_particles(dots(self.plot, '#64748B'), current)
        self.selected = dots(self.plot, (0, 0, 0, 0))
        self.selected.setPen(pg.mkPen(ACTIVE, width=0.8, cosmetic=True))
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
        self.selected.setData(x=points[:, 0], y=points[:, 1], size=frame.particle_radii[mask] * 2)
        chosen = set(ids.tolist())
        initial, broken = self.initial.count(chosen), self.broken.count(chosen)
        rate = broken / initial if initial else None
        if rate is not None:
            message = f'{len(ids)} 个颗粒 · 初始粘结 {initial} 条 · 断裂 {broken} 条 · 损伤率 {rate:.2%}'
        elif chosen:
            message = f'{len(ids)} 个颗粒 · 无初始粘结'
        else:
            message = '选区内没有颗粒，请重新拖选。'
        self.status.setText(message)
        self.export_button.setEnabled(bool(chosen))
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
