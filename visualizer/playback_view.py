"""Replay particle positions with the same damage figures as the batch report."""
from functools import lru_cache

from pyqtgraph.Qt import QtCore, QtWidgets as Qt

from core.parser import parse_timestep
from visualizer.selection_view import dots, draw_particles, specimen_plot
from visualizer.theme import card


class PlaybackWindow(Qt.QMainWindow):
    def __init__(self, frames, directory, group, rows):
        super().__init__()
        self.setWindowTitle('颗粒运动回放')
        self.resize(680, 740)

        @lru_cache(maxsize=4)
        def load(index):
            step, name = frames[index]
            return parse_timestep(directory / name, step, group)

        self.frame = load
        self.rows = rows
        self.timer = QtCore.QTimer(self)
        self.timer.timeout.connect(self.advance)
        central, layout = card()
        self.setCentralWidget(central)
        self.status = Qt.QLabel()
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        plot = specimen_plot()
        self.particles = dots(plot, '#64748b')
        layout.addWidget(plot, 1)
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
        self.play.setChecked(len(frames) > 1)
        self.show_frame(0)
        plot.autoRange()

    def show_frame(self, index):
        try:
            frame = self.frame(index)
        except (OSError, ValueError, OverflowError):
            self.play.setChecked(False)
            self.particles.clear()
            self.status.setText(f'无法读取第 {index + 1} 帧')
            return
        row = self.rows[index]
        self.status.setText(f'时间步 {frame.timestep} · 存活粘结 {row.n_alive} 条 · 损伤率 {row.damage_rate:.2%}')
        draw_particles(self.particles, frame)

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
