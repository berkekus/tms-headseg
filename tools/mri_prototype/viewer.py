"""Three world-aligned slice views with tissue and functional overlays."""

import colorsys

import numpy as np
from localization import set_ui, translate
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPen
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QVBoxLayout, QWidget

from visual_theme import ValueSlider
from volume import slice_data


def label_color(label):
    rgb = colorsys.hsv_to_rgb((int(label) * .61803398875) % 1, .65, .95)
    return tuple(round(channel * 255) for channel in rgb)


def render_slice(volume, labels, axis, index, level, width, opacity, colors=None, *,
                 functional_map=None, functional_threshold=0., functional_opacity=.6):
    plane = slice_data(volume.data, axis, index)
    gray = np.clip((plane - (level - width / 2)) / max(width, .001), 0, 1)
    rgb = np.repeat((gray * 255).astype(np.uint8)[..., None], 3, axis=2)
    if labels is not None and opacity > 0:
        ids = slice_data(labels, axis, index)
        for label in np.unique(ids[ids > 0]):
            mask = ids == label
            color = (colors or {}).get(int(label), label_color(label))
            rgb[mask] = rgb[mask] * (1 - opacity) + np.array(color) * opacity
    if functional_map is not None and functional_map.peak > 0 and functional_opacity > 0:
        values = slice_data(functional_map.values, axis, index)
        magnitude = np.abs(values)
        visible = (magnitude > 0) & (magnitude >= functional_threshold)
        for mask, color in ((visible & (values > 0), (255, 135, 42)),
                            (visible & (values < 0), (66, 165, 245))):
            alpha = (functional_opacity * (magnitude[mask] / functional_map.peak))[:, None]
            rgb[mask] = np.rint(rgb[mask] * (1 - alpha) + np.array(color) * alpha)
    rgb = np.ascontiguousarray(rgb)
    return QImage(rgb.data, rgb.shape[1], rgb.shape[0], rgb.strides[0],
                  QImage.Format.Format_RGB888).copy()


def display_voxel(volume, ras):
    if volume is None or ras is None:
        return None
    xyz = np.linalg.solve(volume.image.affine, [*ras, 1.0])[:3]
    shape = np.asarray(volume.data.shape)
    if not np.all(np.isfinite(xyz) & (xyz >= -.5) & (xyz < shape - .5)):
        return None
    return np.floor(xyz + .5).astype(int)


def slice_marker(shape, voxel, axis):
    u, v = [i for i in range(3) if i != axis]
    return (voxel[u] + .5) / shape[u], 1 - (voxel[v] + .5) / shape[v]


class Canvas(QWidget):
    def __init__(self, directions):
        super().__init__()
        self.marker = None
        self.image = None
        self.aspect = 1.
        self.directions = directions
        self.empty_message = "Open a T1 MRI to inspect slices"
        self.setMinimumSize(180, 220)
        self.setAccessibleName("MRI slice; orientation markers at image edges")

    def set_empty_message(self, message):
        self.empty_message = message
        set_ui(self, message, "accessibleDescription")
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor("#101c21"))
        painter.setPen(QColor("#98aeb7"))
        if self.image is None:
            painter.drawText(self.rect().adjusted(18, 18, -18, -18),
                             Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap, translate(self.empty_message))
            return
        area = self.rect().adjusted(26, 26, -26, -26)
        width = min(area.width(), area.height() * self.aspect)
        height = width / self.aspect
        target = QRectF(area.center().x() - width / 2, area.center().y() - height / 2, width, height)
        painter.drawImage(target, self.image)
        if self.marker is not None:
            x, y = self.marker
            center = QPointF(target.left() + width*x, target.top() + height*y)
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            for color, pen_width in (("#101c21", 4), ("#ffc642", 2)):
                painter.setPen(QPen(QColor(color), pen_width))
                painter.drawEllipse(center, 5, 5)
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    painter.drawLine(center + QPointF(7*dx, 7*dy), center + QPointF(16*dx, 16*dy))
        left, right, top, bottom = self.directions
        painter.setPen(QColor("#d9e8e9"))
        painter.drawText(7, self.height() // 2, left)
        painter.drawText(self.width() - 18, self.height() // 2, right)
        painter.drawText(self.width() // 2, 19, top)
        painter.drawText(self.width() // 2, self.height() - 9, bottom)


class SlicePanel(QFrame):
    def __init__(self, title, axis, directions):
        super().__init__()
        self.axis = axis
        self.review_voxel = None
        self.volume = None
        self.labels = None
        self.colors = {}
        self.functional_map = None
        self.functional_threshold = 0.
        self.functional_opacity = .6
        self.level, self.width, self.opacity = 0., 1., .4
        self.setObjectName("slicePanel")
        layout = QVBoxLayout(self)
        heading = QHBoxLayout()
        label = QLabel(title)
        label.setObjectName("planeTitle")
        heading.addWidget(label)
        self.position = QLabel("—")
        self.position.setAlignment(Qt.AlignmentFlag.AlignRight)
        heading.addWidget(self.position)
        layout.addLayout(heading)
        self.canvas = Canvas(directions)
        layout.addWidget(self.canvas, 1)
        self.slider = ValueSlider(Qt.Orientation.Horizontal)
        self.slider.setAccessibleName(f"{title} slice")
        self.slider.setEnabled(False)
        self.slider.valueChanged.connect(self.refresh)
        layout.addWidget(self.slider)

    def set_volume(self, volume):
        self.review_voxel = None
        self.canvas.marker = None
        self.volume = volume
        self.labels = None
        self.colors = {}
        self.functional_map = None
        self.slider.setEnabled(volume is not None)
        if volume is not None:
            self.level, self.width = volume.window
            self.slider.setRange(0, volume.data.shape[self.axis] - 1)
            self.slider.setValue(volume.data.shape[self.axis] // 2)
        self.refresh()

    def locate(self, voxel):
        self.review_voxel = voxel
        if voxel is not None:
            self.slider.setValue(int(voxel[self.axis]))
        self.update_marker()
        self.canvas.update()

    def update_marker(self):
        voxel = self.review_voxel
        self.canvas.marker = (slice_marker(self.volume.data.shape, voxel, self.axis)
                              if voxel is not None and self.slider.value() == voxel[self.axis] else None)

    def refresh(self):
        self.update_marker()
        if self.volume is None:
            self.canvas.image = None
            self.position.setText("—")
        else:
            index = self.slider.value()
            self.canvas.image = render_slice(self.volume, self.labels, self.axis, index,
                                             self.level, self.width, self.opacity, self.colors,
                                             functional_map=self.functional_map,
                                             functional_threshold=self.functional_threshold,
                                             functional_opacity=self.functional_opacity)
            axes = [axis for axis in range(3) if axis != self.axis]
            spacing = np.diag(self.volume.image.affine)[:3]
            shape = self.volume.data.shape
            self.canvas.aspect = shape[axes[0]] * spacing[axes[0]] / (shape[axes[1]] * spacing[axes[1]])
            coordinate = self.volume.image.affine[self.axis, self.axis] * index + self.volume.image.affine[self.axis, 3]
            self.position.setText(f"{index + 1}/{shape[self.axis]} · {coordinate:.1f} mm")
            self.canvas.setAccessibleDescription(self.position.text())
        self.canvas.update()
