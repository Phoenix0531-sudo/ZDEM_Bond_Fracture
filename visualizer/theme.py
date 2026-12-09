from pathlib import Path

import pyqtgraph as pg
from pyqtgraph.Qt import QtGui, QtWidgets as Qt

BASE, INK, ACTIVE = '#E6E9EF', '#3B4252', '#4F46E5'
ASSETS = Path(__file__).with_name('assets').as_posix()
AXIS, GUIDE = '#8793A6', '#BAC3D2'


def apply_theme(app):
    installed = set(QtGui.QFontDatabase().families())
    fonts = ['Microsoft YaHei UI', 'Noto Sans CJK SC', 'PingFang SC', 'Noto Sans CJK JP', 'Segoe UI']
    font = app.font()
    chosen = [family for family in fonts if family in installed]
    if chosen:
        font.setFamily(chosen[0])
        font.setFamilies(chosen)
    font.setPointSize(10)
    app.setFont(font)
    pg.setConfigOptions(background=BASE, foreground=INK, antialias=True)
    raised = f'border-image: url("{ASSETS}/raised.png") 36 36 36 36 stretch stretch;'
    inset = raised.replace('raised.png', 'inset.png')
    app.setStyleSheet(f'''
        QMainWindow, QDialog, QWidget#surface {{ background: {BASE}; }}
        QLabel, QPushButton, QCheckBox, QComboBox, QSpinBox, QTableWidget {{color: {INK};}}
        QLabel#title {{font-size: 29px; font-weight: 600;}}
        QLabel#stat {{font-size: 24px; font-weight: 600;}}
        QFrame#card {{border: 26px solid transparent; {raised}}}
        QPushButton {{border: 14px solid transparent; padding: 0 5px; {raised}}}
        QPushButton:pressed, QPushButton:checked {{ {inset} color: {ACTIVE}; }}
        QPushButton:focus, QPushButton:hover, QPushButton#primary:enabled {{color: {ACTIVE}; font-weight: 600;}}
        QPushButton:disabled {{color: #727B8D;}}
        QComboBox, QSpinBox, QLineEdit {{background: {BASE}; color: {INK}; border: 1px solid #A3B1C6; border-radius: 8px; padding: 5px;}}
        QSlider::groove:horizontal {{height: 6px; border-radius: 3px; background: #BCC5D2;}}
        QSlider::sub-page:horizontal {{background: {ACTIVE}; border-radius: 3px;}}
        QSlider::handle:horizontal {{background: {ACTIVE}; border: 3px solid white; width: 12px; margin: -6px 0; border-radius: 8px;}}
        QTableWidget, QHeaderView, QTableCornerButton::section {{background: {BASE}; border: none; selection-background-color: #D6D4F9; selection-color: {INK};}}
        QHeaderView::section {{background: {BASE}; color: {INK}; border: none; border-bottom: 1px solid #BCC5D2; padding: 6px;}}
    ''')


def style_axes(plot):
    for name in ('left', 'bottom'):
        axis = plot.getAxis(name)
        axis.setPen(AXIS)
        axis.setTextPen(INK)
        axis.setStyle(tickLength=-3)
        axis.enableAutoSIPrefix(False)


def card():
    frame = Qt.QFrame()
    frame.setObjectName('card')
    layout = Qt.QVBoxLayout(frame)
    layout.setContentsMargins(0, 0, 0, 0)
    return frame, layout
