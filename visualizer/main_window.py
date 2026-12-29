"""Desktop workflow for opening a dataset and exploring its damage."""
from pathlib import Path
from tempfile import TemporaryDirectory

import pyqtgraph as pg
from pyqtgraph.Qt import QtCore, QtGui, QtWidgets as Qt

from core.calculator import analyze_directory, save_damage_csv
from core.parser import load_directory, reference_steps
from visualizer.example import TITLE, write_example
from visualizer.playback_view import PlaybackWindow
from visualizer.selection_view import SelectionWindow
from visualizer.theme import ACTIVE, BASE, card, style_axes


class Job(QtCore.QThread):
    done = QtCore.Signal(object, str)

    def __init__(self, work, parent):
        super().__init__(parent)
        self.work = work

    def run(self):
        try:
            self.done.emit(self.work(), '')
        except (OSError, ValueError, OverflowError) as exc:
            self.done.emit(None, str(exc))


class MainWindow(Qt.QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle('ZDEM 粘结损伤分析系统')
        self.resize(1020, 780)
        self.setMinimumSize(810, 650)
        self.results_folder = None
        self.dataset = self.job = self.demo = None
        root = Qt.QWidget(objectName='surface')
        self.setCentralWidget(root)
        layout = Qt.QVBoxLayout(root)
        layout.setContentsMargins(28, 20, 28, 18)
        title = Qt.QLabel('粘结损伤分析', objectName='title')
        layout.addWidget(title)
        self.status = Qt.QLabel()
        self.status.setWordWrap(True)
        self.status.setTextFormat(QtCore.Qt.TextFormat.PlainText)
        layout.addWidget(self.status)
        source = Qt.QHBoxLayout()
        source.addWidget(self.button('打开文件夹…', self.choose, primary=True))
        source.addWidget(self.button('打开示例', self.example))
        source.addStretch()
        self.filter_button = self.button('筛选颜色…', self.filter_group)
        self.filter_button.setEnabled(False)
        source.addWidget(self.filter_button)
        layout.addLayout(source)
        self.actions = Qt.QWidget()
        actions = Qt.QHBoxLayout(self.actions)
        actions.setContentsMargins(0, 0, 0, 0)
        actions.addWidget(self.button('导出 CSV…', self.export))
        actions.addWidget(self.button('打开结果文件夹', self.open_results))
        actions.addWidget(self.button('时间范围…', self.choose_range))
        actions.addStretch()
        self.steps = Qt.QComboBox()
        actions.addWidget(Qt.QLabel('时间步'))
        actions.addWidget(self.steps)
        actions.addWidget(self.button('区域分析', self.roi))
        actions.addWidget(self.button('回放', self.playback))
        self.actions.hide()
        layout.addWidget(self.actions)
        self.results = Qt.QWidget()
        result = Qt.QVBoxLayout(self.results)
        result.setContentsMargins(0, 0, 0, 0)
        stats = Qt.QHBoxLayout()
        self.stats = []
        for label in ('最后一步损伤率', '断裂 / 初始粘结', '时间步数'):
            panel, content = card()
            content.addWidget(Qt.QLabel(label))
            value = Qt.QLabel(objectName='stat')
            content.addWidget(value)
            self.stats.append(value)
            stats.addWidget(panel, 1)
        result.addLayout(stats)
        chart, chart_layout = card()
        self.chart_title = Qt.QLabel('损伤率曲线')
        chart_layout.addWidget(self.chart_title)
        self.plot = pg.PlotWidget(background=BASE)
        self.plot.setMinimumHeight(170)
        self.plot.setLabel('left', '损伤率')
        self.plot.setLabel('bottom', '时间步')
        style_axes(self.plot)
        axis = self.plot.getAxis('left')
        axis.setTicks([[(value, f'{value}%') for value in range(0, 101, 20)]])
        axis.setStyle(textFillLimits=[(0, 1.0)])
        self.plot.setMouseEnabled(y=False)
        self.plot.showGrid(x=False, y=True, alpha=0.18)
        chart_layout.addWidget(self.plot, 1)
        result.addWidget(chart, 2)
        detail, detail_layout = card()
        detail_layout.addWidget(Qt.QLabel('各时间步明细'))
        self.table = Qt.QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(['时间步', '存活粘结', '断裂粘结', '新增断裂', '损伤率', '增长峰值'])
        self.table.horizontalHeader().setSectionResizeMode(Qt.QHeaderView.ResizeMode.Stretch)
        self.table.setEditTriggers(Qt.QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(Qt.QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.cellClicked.connect(lambda row, _: self.steps.setCurrentIndex(row))
        self.table.setShowGrid(False)
        self.table.verticalHeader().hide()
        detail_layout.addWidget(self.table)
        result.addWidget(detail, 2)
        self.results.hide()
        layout.addWidget(self.results, 1)
        self.welcome, welcome = card()
        welcome.addStretch()
        heading = Qt.QLabel('打开文件夹或加载内置示例', objectName='title')
        heading.setAlignment(QtCore.Qt.AlignmentFlag.AlignCenter)
        welcome.addWidget(heading)
        welcome.addStretch()
        layout.addWidget(self.welcome, 1)

    def button(self, text, slot, primary=False):
        button = Qt.QPushButton(text)
        button.setMinimumHeight(34)
        if primary:
            button.setObjectName('primary')
        button.clicked.connect(slot)
        return button

    def start(self, message, work, ready):
        self.status.setText(message)
        self.centralWidget().setEnabled(False)
        job = self.job = Job(work, self)
        job.done.connect(lambda result, error: self.status.setText(error) if error else ready(result))
        job.finished.connect(self.finish)
        job.finished.connect(job.deleteLater)
        job.start()

    def finish(self):
        self.job = None
        self.centralWidget().setEnabled(True)

    def choose(self):
        folder = Qt.QFileDialog.getExistingDirectory(self, '选择存放 ZDEM 导出文件的文件夹')
        if folder:
            self.load(Path(folder))

    def example(self):
        if self.demo is None:
            self.demo = TemporaryDirectory(prefix='zdem-example-')
            write_example(Path(self.demo.name))
        self.load(Path(self.demo.name), example=True)

    def filter_group(self):
        folder, group, _, _, _, example = self.dataset
        value, ok = Qt.QInputDialog.getText(self, '按颗粒颜色筛选', '颜色编号（留空显示全部）', text='' if group == 'ALL' else group)
        if ok:
            self.load(folder, value.strip() or 'ALL', example, self.baseline_step,
                      self.dataset[3][0].timestep, self.dataset[3][-1].timestep)

    def load(self, folder, group='ALL', example=False, baseline_step=None, start=None, end=None):
        def analyze():
            baseline, frames = load_directory(folder, group, baseline_step)
            snapshots = []
            rows = analyze_directory(folder, group, baseline, frames, start, end, snapshots)
            return folder, group, baseline, snapshots, rows, example
        self.start('正在读取数据并计算损伤…', analyze, self.show_results)

    def choose_range(self):
        folder, group, baseline, frames, _, example = self.dataset
        dialog = Qt.QDialog(self)
        dialog.setWindowTitle('时间范围')
        layout = Qt.QFormLayout(dialog)
        reference = Qt.QComboBox()
        reference.addItems([str(step) for step in reference_steps(folder)])
        reference.setCurrentText(str(baseline.timestep))
        layout.addRow('基准步', reference)
        start = Qt.QLineEdit(str(frames[0].timestep))
        end = Qt.QLineEdit(str(frames[-1].timestep))
        reference.currentTextChanged.connect(start.clear)
        reference.currentTextChanged.connect(end.clear)
        layout.addRow('起始步', start)
        layout.addRow('结束步', end)
        layout.addRow(Qt.QLabel('留空使用全部后续时间步。'))
        buttons = Qt.QDialogButtonBox(Qt.QDialogButtonBox.Ok | Qt.QDialogButtonBox.Cancel)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        layout.addRow(buttons)
        if dialog.exec_():
            try:
                self.load(folder, group, example, int(reference.currentText()),
                          int(start.text()) if start.text().strip() else None,
                          int(end.text()) if end.text().strip() else None)
            except ValueError:
                self.status.setText('时间步请输入整数或留空。')

    def show_results(self, dataset):
        self.baseline_step = dataset[2].timestep
        self.dataset = dataset
        self.results_folder = None
        folder, group, _, _, rows, example = dataset
        source = TITLE if example else str(folder)
        selection = '全部颜色' if group == 'ALL' else f'颜色 {group}'
        self.summary = f'{source} · {selection}'
        self.summary += f' · 基准 {self.baseline_step} 步 · 过程 {rows[0].timestep}–{rows[-1].timestep} 步'
        self.status.setText(self.summary)
        for label, value in zip(self.stats, (f'{rows[-1].damage_rate:.1%}', f'{rows[-1].n_broken} / {rows[0].n_base}', str(len(rows)))):
            label.setText(value)
        self.welcome.hide()
        self.results.show()
        self.steps.clear()
        self.steps.addItems([str(row.timestep) for row in rows])
        self.steps.setCurrentIndex(len(rows) - 1)
        maximum = max(rows, key=lambda row: row.damage_rate)
        self.chart_title.setText(f'损伤率曲线 · 最高 {maximum.damage_rate:.2%}（第 {maximum.timestep} 步）')
        self.plot.clear()
        self.plot.enableAutoRange(x=True, y=False)
        self.plot.setYRange(0, 100, padding=0.10)
        self.plot.plot([r.timestep for r in rows], [100 * r.damage_rate for r in rows],
                       pen=pg.mkPen(ACTIVE, width=2, cosmetic=True),
                       symbol='o' if len(rows) == 1 else None, symbolSize=6,
                       symbolBrush=ACTIVE, symbolPen=None)
        for peak in (r for r in rows if r.is_peak_velocity):
            self.plot.plot([peak.timestep], [100 * peak.damage_rate], pen=None, symbol='o',
                           symbolSize=9, symbolPen=pg.mkPen(ACTIVE, width=1.5), symbolBrush=BASE)
        self.table.setRowCount(len(rows))
        for i, r in enumerate(rows):
            values = (r.timestep, r.n_alive, r.n_broken, r.newly_broken, f'{r.damage_rate:.2%}', '峰值' if r.is_peak_velocity else '')
            for j, value in enumerate(values):
                self.table.setItem(i, j, Qt.QTableWidgetItem(str(value)))
        self.actions.show()
        self.filter_button.setEnabled(True)

    def roi(self):
        directory, group, baseline, frames, _, example = self.dataset
        report_dir = directory
        if example:
            documents = QtCore.QStandardPaths.writableLocation(QtCore.QStandardPaths.DocumentsLocation)
            report_dir = Path(documents) if documents else Path.home()
        frame = frames[self.steps.currentIndex()]
        self.open_child(SelectionWindow(baseline, frame, frame.timestep, report_dir))

    def playback(self):
        _, _, baseline, frames, rows, _ = self.dataset
        for window in self.findChildren(PlaybackWindow):
            window.close()
        self.open_child(PlaybackWindow(baseline, frames, rows))

    def open_child(self, window):
        self.status.setText(self.summary)
        window.setParent(self, QtCore.Qt.WindowType.Window)
        window.setAttribute(QtCore.Qt.WidgetAttribute.WA_DeleteOnClose)
        window.show()

    def export(self):
        folder, _, _, _, rows, example = self.dataset
        default = 'damage_evolution.csv' if example else str(folder / 'results' / 'damage_evolution.csv')
        path, _ = Qt.QFileDialog.getSaveFileName(self, '保存损伤报告', default, 'CSV 文件 (*.csv)')
        if path:
            self.start('正在保存报告…', lambda: save_damage_csv(rows, path),
                       lambda _: self.exported(Path(path)))

    def exported(self, path):
        self.results_folder = path.parent
        self.status.setText(f'报告已保存到 {path}')

    def open_results(self):
        folder = self.dataset[0]
        results = folder / 'results'
        target = self.results_folder or (results if results.is_dir() else folder)
        QtGui.QDesktopServices.openUrl(QtCore.QUrl.fromLocalFile(str(target)))

    def closeEvent(self, event):
        if self.job is not None:
            event.ignore()
            return
        for child in self.findChildren(Qt.QMainWindow, options=QtCore.Qt.FindChildOption.FindDirectChildrenOnly):
            child.close()
        if self.demo:
            self.demo.cleanup()
        event.accept()
