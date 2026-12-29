"""Replay the analyzed snapshots with a material or spatial selection."""
import numpy as np
import pyqtgraph as pg
from pyqtgraph.Qt import QtCore, QtWidgets as Qt

from core.calculator import filter_particles_in_rect, region_counts
from visualizer.specimen import Particles, SelectionBox, fit, specimen_plot
from visualizer.theme import ACTIVE, card


class PlaybackWindow(Qt.QMainWindow):
    def __init__(self, baseline, frames, rows):
        super().__init__()
        self.setWindowTitle('颗粒运动回放')
        self.baseline, self.frames, self.rows = baseline, frames, rows
        self.region = self.ids = self.rect = None
        self.timer = QtCore.QTimer(self)
        self.timer.timeout.connect(self.advance)
        central, layout = card()
        self.setCentralWidget(central)
        self.status = Qt.QLabel()
        layout.addWidget(self.status)
        self.box = SelectionBox()
        self.box.draw.connect(self.draw)
        self.plot = specimen_plot(self.box)
        self.particles = Particles(self.plot)
        layout.addWidget(self.plot, 1)
        self.local = Qt.QLabel('拖动鼠标框选区域，播放时可跟踪颗粒或固定空间。')
        layout.addWidget(self.local)
        selection = Qt.QHBoxLayout()
        self.mode = Qt.QComboBox()
        self.mode.addItems(['跟踪颗粒', '固定空间'])
        self.mode.setToolTip('跟踪颗粒保留框选时的颗粒编号；固定空间每帧重新选择框内颗粒。')
        self.mode.currentIndexChanged.connect(self.update_region)
        selection.addWidget(self.mode)
        clear = Qt.QPushButton('清除选区')
        clear.clicked.connect(self.clear_region)
        selection.addWidget(clear)
        selection.addStretch()
        layout.addLayout(selection)
        self.slider = Qt.QSlider(QtCore.Qt.Orientation.Horizontal)
        self.slider.setRange(0, len(frames) - 1)
        self.slider.valueChanged.connect(self.show_frame)
        layout.addWidget(self.slider)
        controls = Qt.QHBoxLayout()
        previous = Qt.QPushButton('上一帧')
        self.play = Qt.QPushButton('播放')
        self.play.setCheckable(True)
        following = Qt.QPushButton('下一帧')
        previous.clicked.connect(lambda: self.step(-1))
        following.clicked.connect(lambda: self.step(1))
        self.play.toggled.connect(self.set_playing)
        self.slider.sliderPressed.connect(lambda: self.play.setChecked(False))
        for button in (previous, self.play, following):
            button.setEnabled(len(frames) > 1)
            controls.addWidget(button)
        controls.addStretch()
        speed = Qt.QSpinBox()
        speed.setRange(50, 2000)
        speed.setSingleStep(50)
        speed.setValue(250)
        speed.setSuffix(' ms')
        speed.valueChanged.connect(self.timer.setInterval)
        self.timer.setInterval(speed.value())
        controls.addWidget(Qt.QLabel('每帧间隔'))
        controls.addWidget(speed)
        layout.addLayout(controls)
        self.resize(1080, 650)
        fit(self.plot, frames)
        self.show_frame(0)
        self.play.setChecked(len(frames) > 1)

    def show_frame(self, index):
        self.current = self.frames[index]
        row = self.rows[index]
        self.status.setText(f'时间步 {row.timestep} · 存活粘结 {row.n_alive} 条 · 全局损伤率 {row.damage_rate:.2%}')
        self.particles.set_frame(self.current)
        self.update_region()

    def draw(self, pos, size, start, finish):
        self.play.setChecked(False)
        if start or self.region is None:
            self.clear_region()
            self.region = pg.RectROI(pos, size, pen=pg.mkPen(ACTIVE, width=2), movable=False, resizable=False)
            self.plot.addItem(self.region, ignoreBounds=True)
        self.region.setPos(pos, update=False)
        self.region.setSize(size, update=False)
        self.region.stateChanged(finish=finish)
        self.rect = (*pos, pos[0] + size[0], pos[1] + size[1])
        mask = filter_particles_in_rect(self.current.particle_xy, self.rect)
        self.anchor = self.current
        self.ids = self.current.particle_ids[mask]
        self.update_region()

    def update_region(self):
        if self.region is None:
            return
        frame = self.current
        if self.mode.currentIndex() == 0:
            ids = self.ids
            mask = np.isin(frame.particle_ids, ids)
            self.region.setVisible(frame is self.anchor)
            label = f'跟踪 {len(ids)} 个颗粒'
            if mask.sum() != len(ids):
                label += f'（本帧可见 {mask.sum()} 个）'
        else:
            mask = filter_particles_in_rect(frame.particle_xy, self.rect)
            ids = frame.particle_ids[mask]
            self.region.setVisible(True)
            label = f'框内 {len(ids)} 个颗粒'
        self.particles.highlight(frame.particle_xy[mask])
        initial, broken = region_counts(self.baseline, frame, ids)
        result = f'断裂 {broken} / {initial} 条 · 局部损伤率 {broken / initial:.2%}' if initial else '无初始粘结'
        self.local.setText(f'{label} · {result}')

    def clear_region(self):
        if self.region is not None:
            self.plot.removeItem(self.region)
        self.region = self.ids = self.rect = None
        self.particles.highlight(np.empty((0, 2)))
        self.local.setText('拖动鼠标框选区域，播放时可跟踪颗粒或固定空间。')

    def set_playing(self, playing):
        if playing:
            self.timer.start()
        else:
            self.timer.stop()
        self.play.setText('暂停' if playing else '播放')

    def step(self, delta):
        self.play.setChecked(False)
        self.slider.setValue(self.slider.value() + delta)

    def advance(self):
        self.slider.setValue((self.slider.value() + 1) % (self.slider.maximum() + 1))

    def closeEvent(self, event):
        self.timer.stop()
        super().closeEvent(event)
