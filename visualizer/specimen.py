"""Shared, scale-preserving particle and wall view."""
import numpy as np
import pyqtgraph as pg
from pyqtgraph.Qt import QtCore, QtGui, QtWidgets as Qt

from visualizer.theme import style_axes

PARTICLE_COLORS = dict(enumerate(('#D9D9D9', '#00FF00', '#FFFF00', '#FF0000', '#F2F2F2',
                                  '#262626', '#808080', '#0000FF', '#00FFFF', '#FF00FF')))


def bounds(frame):
    if not len(frame.particle_ids):
        return None
    xy, radii = frame.particle_xy, frame.particle_radii[:, None]
    return (xy - radii).min(axis=0), (xy + radii).max(axis=0)


def fit(plot, frames):
    limits = [extent for frame in frames if (extent := bounds(frame)) is not None]
    if not limits:
        return
    low = np.min([item[0] for item in limits], axis=0)
    high = np.max([item[1] for item in limits], axis=0)
    plot.setRange(xRange=(low[0], high[0]), yRange=(low[1], high[1]), padding=0.035)
    width, height = high - low
    window = plot.window()
    if width > height:
        window.resize(1120, max(480, min(800, int(1040 * height / width) + 230)))
    else:
        window.resize(680, 760)


def specimen_plot(view_box):
    plot = pg.PlotWidget(viewBox=view_box, background='w')
    plot.setAspectLocked(True)
    style_axes(plot)
    return plot


class Particles(pg.GraphicsObject):
    def __init__(self, plot):
        super().__init__()
        self.extent = QtCore.QRectF()
        self.groups = []
        self.walls = []
        self.selected = None
        plot.addItem(self, ignoreBounds=True)

    def boundingRect(self):
        return self.extent

    def set_frame(self, frame):
        self.prepareGeometryChange()
        self.groups.clear()
        self.selected = None
        self.walls = [QtCore.QLineF(*wall) for wall in frame.walls]
        self.extent = QtCore.QRectF()
        extent = bounds(frame)
        if extent is not None:
            low, high = extent
            self.extent = QtCore.QRectF(*low, *(high - low))
            colors = np.asarray(frame.particle_colors)
            if not len(colors):
                colors = np.full(len(frame.particle_ids), '-')
            for color in np.unique(colors):
                shade = PARTICLE_COLORS.get(int(color) if color.isdecimal() else None, '#64748B')
                indices = np.flatnonzero(colors == color)
                radii = frame.particle_radii[indices]
                for radius in np.unique(radii):
                    positions = frame.particle_xy[indices[radii == radius]]
                    self.groups.append((shade, radius, self.points(positions)))
        for line in self.walls:
            self.extent = self.extent.united(QtCore.QRectF(line.p1(), line.p2()).normalized().adjusted(-1, -1, 1, 1))
        self.update()

    @staticmethod
    def points(xy):
        return pg.functions.arrayToQPolygonF(xy[:, 0], xy[:, 1])

    def highlight(self, xy):
        self.selected = self.points(xy) if len(xy) else None
        self.update()

    def paint(self, painter, option, widget=None):
        painter.setRenderHint(QtGui.QPainter.Antialiasing)
        for color, radius, points in self.groups:
            pen = pg.mkPen(color, width=2 * radius, cosmetic=False)
            pen.setCapStyle(QtCore.Qt.RoundCap)
            painter.setPen(pen)
            painter.drawPoints(points)
        if self.selected is not None:
            painter.setPen(pg.mkPen((69, 57, 221, 100), width=2, cosmetic=True))
            painter.drawPoints(self.selected)
        painter.setPen(pg.mkPen('#334155', width=1.6, cosmetic=True))
        painter.drawLines(self.walls)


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
