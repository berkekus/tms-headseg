"""VTK inside Qt. Mesh vertices and MRI planes share RAS millimeter coordinates."""

import numpy as np
from localization import combo_source, item_source, set_combo_text, set_ui, source_text, translate_region, translate_items

from PySide6.QtCore import QEvent, QTimer, QSignalBlocker, Qt, QVariantAnimation, Signal
from PySide6.QtGui import QColor, QIcon, QPixmap, QSurfaceFormat
from PySide6.QtWidgets import (
    QApplication, QMenu, QToolButton, QLineEdit, QGroupBox, QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QPushButton,
    QScrollArea, QSizePolicy, QStyle, QTabWidget, QVBoxLayout, QWidget,
)

REGION_ATLASES = (("Off", ""), ("DK40 · 34 regions per side", "DK40"), ("a2009s · 74 regions per side", "a2009s"),
                  ("HCP-MMP1 · 180 regions per side", "HCP_MMP1"))
PICK_RADIUS_MM = 5.0

from study_guide import StudyGuide, add_study_reference
from viewer import label_color
from review_geometry import atlas_metrics, model_key
from model import DEFAULT_SURFACE_STEP, DEFAULT_SURFACE_SMOOTHING
from visual_theme import ValueSlider, NumberField, Choice, RowCheckBox, compact_action, compact_choice


def configure_surface_format():
    """Choose the FBO adapter's GL format before creating the top-level window."""
    fmt = QSurfaceFormat()
    fmt.setRenderableType(QSurfaceFormat.RenderableType.OpenGL)
    fmt.setProfile(QSurfaceFormat.OpenGLContextProfile.CoreProfile)
    fmt.setVersion(3, 2)
    fmt.setSwapBehavior(QSurfaceFormat.SwapBehavior.DoubleBuffer)
    for setter in (fmt.setRedBufferSize, fmt.setGreenBufferSize, fmt.setBlueBufferSize,
                   fmt.setDepthBufferSize, fmt.setAlphaBufferSize):
        setter(8)
    fmt.setStencilBufferSize(0)
    fmt.setSamples(0)
    QSurfaceFormat.setDefaultFormat(fmt)


def plane_geometry(volume, axis, index):
    """Three corners at voxel edges, since a texture fills whole voxels; world space applied once."""
    other = [value for value in range(3) if value != axis]
    points = np.full((3, 3), -.5)
    points[:, axis] = index
    points[1, other[0]] = volume.data.shape[other[0]] - .5
    points[2, other[1]] = volume.data.shape[other[1]] - .5
    return points @ volume.image.affine[:3, :3].T + volume.image.affine[:3, 3]


def plane_actor(volume, axis, index, level, width):
    """One MRI slice as a textured quad in world coordinates."""
    from vtkmodules.util.numpy_support import numpy_to_vtk
    from vtkmodules.vtkCommonDataModel import vtkImageData
    from vtkmodules.vtkFiltersSources import vtkPlaneSource
    from vtkmodules.vtkRenderingCore import vtkActor, vtkPolyDataMapper, vtkTexture
    plane = np.take(volume.data, index, axis=axis)
    gray = (np.clip((plane - (level - width / 2)) / max(width, .001), 0, 1) * 255).astype(np.uint8)
    image = vtkImageData()
    image.SetDimensions(*gray.shape, 1)
    image.GetPointData().SetScalars(numpy_to_vtk(gray.ravel(order="F"), deep=True))
    texture = vtkTexture()
    texture.SetInputData(image)
    texture.InterpolateOn()
    corners = plane_geometry(volume, axis, index)
    source = vtkPlaneSource()
    source.SetOrigin(*corners[0])
    source.SetPoint1(*corners[1])
    source.SetPoint2(*corners[2])
    mapper = vtkPolyDataMapper()
    mapper.SetInputConnection(source.GetOutputPort())
    actor = vtkActor()
    actor.SetMapper(mapper)
    actor.SetTexture(texture)
    actor.GetProperty().LightingOff()
    return actor


def regions_module():
    """tools/brain_regions, imported on demand so the viewer starts without it."""
    import sys
    from pathlib import Path
    tools = str(Path(__file__).resolve().parents[1])
    if tools not in sys.path:
        sys.path.insert(0, tools)
    from brain_regions import regions
    return regions


def region_triangles(hemi, hidden):
    """Triangles to draw: those whose first vertex lies in a region that is not hidden."""
    hidden_labels = [label for name, label in hidden if name == hemi.name]
    return ~np.isin(hemi.labels[hemi.triangles[:, 0]], hidden_labels)


def triangle_cells(triangles):
    from vtkmodules.util.numpy_support import numpy_to_vtkIdTypeArray
    from vtkmodules.vtkCommonDataModel import vtkCellArray
    cells = vtkCellArray()
    cells.SetData(numpy_to_vtkIdTypeArray(np.arange(0, triangles.size + 1, 3, dtype=np.int64), deep=True),
                  numpy_to_vtkIdTypeArray(np.asarray(triangles, dtype=np.int64).ravel(), deep=True))
    return cells


def region_geometry(points, triangles):
    """CPU geometry only. OpenGL objects are created on the UI thread."""
    from vtkmodules.util.numpy_support import numpy_to_vtk
    from vtkmodules.vtkCommonCore import vtkPoints
    from vtkmodules.vtkCommonDataModel import vtkPolyData
    from vtkmodules.vtkFiltersCore import vtkPolyDataNormals
    vtk_points = vtkPoints()
    vtk_points.SetData(numpy_to_vtk(np.ascontiguousarray(points, float), deep=True))
    poly = vtkPolyData()
    poly.SetPoints(vtk_points)
    poly.SetPolys(triangle_cells(triangles))
    normals = vtkPolyDataNormals()
    normals.SetInputData(poly)
    normals.SplittingOff()
    normals.ConsistencyOn()
    # Keep full-surface point normals when filtering cells. No filter runs on a toggle.
    normals.ComputeCellNormalsOff()
    normals.Update()
    return normals.GetOutput()


def prepare_atlas(regions):
    """Build the spatial indexes and normals before switching the visible surface."""
    from scipy.spatial import cKDTree
    trees = {h.name: cKDTree(h.points) for h in regions.hemispheres}
    geometry = {h.name: region_geometry(h.points, h.triangles) for h in regions.hemispheres}
    return regions, trees, geometry, atlas_metrics(regions)


def colored_actor(poly, colors):
    from vtkmodules.util.numpy_support import numpy_to_vtk
    from vtkmodules.vtkRenderingCore import vtkActor, vtkPolyDataMapper
    scalars = numpy_to_vtk(np.ascontiguousarray(colors, np.uint8), deep=True)
    scalars.SetName("region_rgb")
    poly.GetPointData().SetScalars(scalars)
    mapper = vtkPolyDataMapper()
    mapper.SetInputData(poly)
    mapper.ScalarVisibilityOn()
    mapper.SetScalarModeToUsePointData()
    mapper.SetColorModeToDirectScalars()
    actor = vtkActor()
    actor.SetMapper(mapper)
    return actor


# Presentation only. Atlas keys, stored IDs and target matching keep the original names.
DK_WORDS = {
    name.replace(" ", ""): name for name in (
        "caudal anterior cingulate", "caudal middle frontal", "inferior parietal",
        "inferior temporal", "isthmus cingulate", "lateral occipital", "lateral orbitofrontal",
        "medial orbitofrontal", "middle temporal", "pars opercularis", "pars orbitalis",
        "pars triangularis", "posterior cingulate", "rostral anterior cingulate",
        "rostral middle frontal", "superior frontal", "superior parietal", "superior temporal",
        "frontal pole", "temporal pole", "transverse temporal",
    )
}
DK_WORDS["bankssts"] = "banks of superior temporal sulcus"


def region_title(regions, hemi, label):
    raw = hemi.names[label]
    if regions.atlas in ("DK40", "DKT31"):
        text = DK_WORDS.get(raw, raw)
    elif regions.atlas == "a2009s":
        text = raw.replace("G_and_S_", "Gyrus and sulcus ").replace("G_", "Gyrus ").replace("S_", "Sulcus ")
        text = {"G_front_inf-Triangul": "pars triangularis", "G_front_middle": "middle frontal gyrus"}.get(
            raw, text.replace("_", " ").replace("-", " "))
    else:
        text = raw
    name = f"{regions_module().HEMISPHERE_NAMES[hemi.name]} {text}"
    target = regions.target_of(hemi, label)
    return f"{name} · {target}" if target else name


def color_icon(rgb):
    pixmap = QPixmap(14, 14)
    pixmap.fill(QColor(*rgb))
    return QIcon(pixmap)


class MeshView(QWidget):
    detail_requested = Signal(object, float)
    regions_requested = Signal(str)
    region_picked = Signal(str)
    demo_changed = Signal()
    locate_requested = Signal(object)
    open_review = Signal()
    save_point_requested = Signal()

    def __init__(self, *, show_model_names=True):
        super().__init__()
        self.show_model_names = show_model_names
        self.demo_entries = []
        self.other_reviews = {}
        self.undo_stack, self.redo_stack = [], []
        self.last_location = None
        self.active_position = None
        self.demo_markers = []
        self.pick_point = None
        self.demo_selection = None
        self.confirmed_preview = None
        self.model = None
        self.canvas = None
        self.renderer = None
        self.actors = {}
        self.planes = []
        self.indices = [0, 0, 0]
        self.level, self.width = 0., 1.
        self.detail_available = True
        self.regions = None
        self.region_actors = []
        self.surface_cache = {}
        self.visibility_timer = QTimer(self)
        self.visibility_timer.setSingleShot(True)
        self.visibility_timer.setInterval(16)
        self.visibility_timer.timeout.connect(self.apply_visibility)
        self.region_trees = {}
        self.hidden_regions = set()
        self.regions_supported = False
        self.restore_brain = None
        self.press_position = None
        self.drag_position = None
        self.flight = QVariantAnimation(self)
        self.flight.setDuration(300)
        self.flight.setStartValue(0.0)
        self.flight.setEndValue(1.0)
        self.flight.valueChanged.connect(self.fly_frame)
        self.picker = None
        self.selected_key = None
        self.focus_colors = None
        self.region_colors = {}
        self.pulse = QVariantAnimation(self)
        self.pulse.setDuration(360)
        self.pulse.setStartValue(0.18)
        self.pulse.setKeyValueAt(0.35, 0.86)
        self.pulse.setEndValue(0.42)
        self.pulse.valueChanged.connect(self.animate_focus)
        self.pick_props = []
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 16, 0, 0)
        self.inspector = QTabWidget()
        self.inspector.setFixedWidth(344)
        self.inspector.tabBar().setObjectName("inspectorTabs")

        def page(title):
            content = QWidget()
            column = QVBoxLayout(content)
            column.setContentsMargins(6, 4, 12, 6)
            column.setSpacing(8)
            scroll = QScrollArea()
            scroll.setWidgetResizable(True)
            scroll.setWidget(content)
            self.inspector.addTab(scroll, title)
            return column

        tissues = page("Tissues")
        surface = page("Surface")
        regions = page("Brain regions")
        self.tissue_label = QLabel("Check a tissue to adjust its opacity.")
        self.tissue_label.setObjectName("subtitle")
        tissues.addWidget(self.tissue_label)
        self.summary = QLabel("No result is open. Open a saved result or create a segmentation, then return to 3D view.")
        self.summary.setTextFormat(Qt.TextFormat.PlainText)
        self.summary.setWordWrap(True)
        self.summary.setObjectName("subtitle")
        presets = QHBoxLayout()
        self.preset_buttons = {}
        for text, brain in (("Brain", True), ("Head (skin)", False)):
            button = QPushButton(text)
            button.clicked.connect(lambda checked=False, brain=brain: self.preset(brain))
            presets.addWidget(button)
            button.setEnabled(False)
            self.preset_buttons[brain] = button
        tissues.addLayout(presets)
        self.layer_hint = QLabel()
        self.layer_hint.setObjectName("subtitle")
        self.layer_hint.setWordWrap(True)
        tissues.addWidget(self.layer_hint)
        self.reset_button = QPushButton("Reset camera")
        compact_action(self.reset_button)
        self.reset_button.setEnabled(False)
        self.reset_button.clicked.connect(self.reset_camera)
        self.reset_button.setToolTip("Restore the viewing angle and zoom. Visible tissues stay the same.")
        appearance = QGroupBox("Surface appearance")
        self.appearance = appearance
        appearance_layout = QVBoxLayout(appearance)
        appearance_layout.setContentsMargins(12, 16, 12, 12)
        appearance_layout.setSpacing(9)
        appearance_layout.addWidget(QLabel("Surface detail · voxel step"))
        self.detail = Choice()
        self.detail.setAccessibleName("Surface voxel step")
        for title, value in (("Auto · fast preview", None), ("4 voxels · coarse", 4),
                             ("2 voxels · medium", 2), ("1 voxel · full detail", 1)):
            self.detail.addItem(title, value)
        self.detail.setCurrentIndex(self.detail.findData(DEFAULT_SURFACE_STEP))
        compact_choice(self.detail)
        self.detail.setToolTip("Step in source voxels, not millimetres. Smaller steps retain more detail and require more memory. Applies to segmentation display surfaces; default is 1 voxel.")
        appearance_layout.addWidget(self.detail)
        appearance_layout.addWidget(QLabel("Surface smoothing"))
        self.smoothing = NumberField()
        self.smoothing.setRange(0.0, 1.0)
        self.smoothing.setSingleStep(0.1)
        self.smoothing.setDecimals(2)
        self.smoothing.setValue(DEFAULT_SURFACE_SMOOTHING)
        self.smoothing.setAccessibleName("Surface smoothing factor")
        self.smoothing.setSpecialValueText("0 · raw surface")
        self.smoothing.setToolTip("0 keeps the raw surface; 0.50 matches Slicer's default smoothing strength. Stronger smoothing can remove small features. Display only.")
        appearance_layout.addWidget(self.smoothing)
        self.surface_hint = QLabel()
        self.surface_hint.setObjectName("subtitle")
        self.surface_hint.setWordWrap(True)
        appearance_layout.addWidget(self.surface_hint)
        self.detail_button = QPushButton("Apply surface settings")
        self.detail_button.setObjectName("primary")
        compact_action(self.detail_button)
        self.detail_button.clicked.connect(lambda: self.detail_requested.emit(self.detail.currentData(), self.smoothing.value()))
        appearance_layout.addWidget(self.detail_button)
        surface.addWidget(appearance)
        surface.addWidget(self.summary)
        surface.addStretch()
        self.build_region_controls(regions)
        self.guide = StudyGuide(self, page("Study guide"))
        self.set_detail_available(True)
        self.show_planes = RowCheckBox("Show MRI slice planes")
        self.show_planes.setToolTip("Planes follow the slice positions in MRI images.")
        self.show_planes.setEnabled(False)
        self.show_planes.toggled.connect(self.update_planes)
        self.tissue_controls = QWidget()
        self.tissue_layout = QVBoxLayout(self.tissue_controls)
        self.tissue_layout.setContentsMargins(0, 0, 4, 0)
        self.tissue_layout.setSpacing(10)
        tissues.addWidget(self.tissue_controls)
        tissues.addStretch()
        layout.addWidget(self.inspector)
        self.viewport = QVBoxLayout()
        toolbar = QHBoxLayout()
        self.panel_button = QPushButton("Hide panel")
        compact_action(self.panel_button)
        self.panel_button.clicked.connect(lambda: self.set_panel(self.inspector.isHidden()))
        toolbar.addWidget(self.panel_button)
        set_ui(self.show_planes, "MRI planes")
        toolbar.addWidget(self.show_planes)
        self.picked_name = QLabel()
        self.picked_name.setTextFormat(Qt.TextFormat.PlainText)
        self.picked_name.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.picked_name.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.picked_name.setObjectName("cardTitle")
        toolbar.addWidget(self.picked_name, 1)
        toolbar.addWidget(self.reset_button)
        self.demo_toggle = QPushButton("Anatomy review")
        self.demo_toggle.setCheckable(True)
        self.demo_toggle.toggled.connect(self.toggle_demo)
        toolbar.addWidget(self.demo_toggle)
        self.demo_toggle.setToolTip("Record surface points and regions, measure distances and export notes.")
        self.demo_card = QWidget()
        self.demo_card.setObjectName("reviewCard")
        self.demo_card.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        card = QVBoxLayout(self.demo_card)
        card.setContentsMargins(12, 8, 12, 8)
        card.setSpacing(4)
        row = QHBoxLayout()
        card.addLayout(row)
        guide = QVBoxLayout()
        guide.setSpacing(2)
        self.review_step = QLabel()
        self.review_step.setObjectName("reviewStep")
        guide.addWidget(self.review_step)
        self.demo_status = QLabel()
        self.demo_status.setObjectName("demoStatus")
        self.demo_status.setTextFormat(Qt.TextFormat.PlainText)
        self.demo_status.setWordWrap(True)
        self.demo_status.setMinimumHeight(self.demo_status.fontMetrics().lineSpacing() * 2)
        guide.addWidget(self.demo_status)
        row.addLayout(guide, 1)
        self.confirm_demo = QPushButton("Use region")
        self.confirm_demo.setObjectName("primary")
        self.confirm_demo.clicked.connect(self.confirm_region)
        self.mri_button = QPushButton("Show MRI")
        self.mri_button.setToolTip("Open the axial, coronal and sagittal slices at this position.")
        self.review_tools = QToolButton()
        set_ui(self.review_tools, "Review tools")
        self.review_tools.setObjectName("importOptions")
        self.review_tools.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        menu = QMenu(self.review_tools)
        self.review_tools.setMenu(menu)
        self.load_action = menu.addAction("Open saved review (JSON)...", self.open_review.emit)
        self.undo_action = menu.addAction("Undo", lambda: self.restore_entries(self.undo_stack, self.redo_stack))
        self.redo_action = menu.addAction("Redo", lambda: self.restore_entries(self.redo_stack, self.undo_stack))
        self.lines_action = menu.addAction("Project distance lines over surface")
        self.lines_action.setCheckable(True)
        self.lines_action.setChecked(True)
        self.lines_action.toggled.connect(self.draw_entries)
        self.lines_action.toggled.connect(self.update_demo)
        self.clear_action = menu.addAction("Clear all entries", self.clear_selection)
        row.addWidget(self.confirm_demo)
        row.addWidget(self.mri_button)
        row.addWidget(self.review_tools)
        saved = QHBoxLayout()
        self.saved_points = Choice()
        self.saved_points.setAccessibleName("Added regions and points")
        self.saved_points.setMinimumContentsLength(10)
        self.saved_points.setSizeAdjustPolicy(Choice.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.saved_points.currentIndexChanged.connect(self.review_entry)
        self.demo_note = QLineEdit()
        self.demo_note.setPlaceholderText("Note for selected entry")
        self.demo_note.setAccessibleName("Note for selected entry")
        self.demo_note.setMaxLength(500)
        self.demo_note.textEdited.connect(self.edit_note)
        self.demo_note.editingFinished.connect(self.end_note_edit)
        self.editing_note = False
        self.save_point_button = QPushButton("Save point")
        self.save_point_button.setToolTip("Save the selected entry and note as a review JSON file.")
        self.save_point_button.clicked.connect(self.save_point_requested.emit)
        self.remove_demo = QPushButton("Remove")
        self.remove_demo.clicked.connect(self.remove_entry)
        saved.addWidget(self.saved_points, 2)
        saved.addWidget(self.demo_note, 2)
        saved.addWidget(self.save_point_button)
        saved.addWidget(self.remove_demo)
        card.addLayout(saved)
        self.measurement = QLabel()
        self.measurement.setObjectName("reviewMeasure")
        self.measurement.setTextFormat(Qt.TextFormat.PlainText)
        self.measurement.setWordWrap(True)
        card.addWidget(self.measurement)
        self.demo_card.hide()
        tools = QVBoxLayout()
        tools.addLayout(toolbar)
        tools.addWidget(self.demo_card)
        self.viewport.addLayout(tools)
        self.coordinate_note = QLabel()
        self.coordinate_note.setObjectName("subtitle")
        self.coordinate_note.setWordWrap(True)
        self.empty = QLabel("Your 3D preview will appear here.\nOpen a saved result, or create one in AI segmentation.")
        self.empty.setWordWrap(True)
        self.empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.empty.setStyleSheet("background: #101c21; color: #c6d9d8; border-radius: 5px;")
        self.viewport.addWidget(self.empty, 1)
        self.viewport.addWidget(self.coordinate_note)
        layout.addLayout(self.viewport, 1)
        self.checks = {}
        self.sliders = {}
        self.presets = {}
        self.update_layer_hint()
        self.inspector.currentChanged.connect(self.update_pick_caption)
        self.inspector.currentChanged.connect(self.study_tab_changed)

    def study_tab_changed(self, index):
        self.demo_toggle.setVisible(index != 3 or bool(self.demo_entries))
        if index == 3:
            self.demo_toggle.setChecked(False)
            self.guide.refresh()
        else:
            self.guide.loading = False
            self.guide.reset()

    def toggle_demo(self, active):
        self.demo_card.setVisible(active)
        if not active:
            self.send_position(None)
        self.draw_entries()
        if active:
            self.set_panel(True)
            self.inspector.setCurrentIndex(2)
            self.update_demo()

    def region_mean(self, key):
        side, label = key
        hemi = next(h for h in self.regions.hemispheres if h.name == side)
        return hemi.points[hemi.labels == label].mean(axis=0, dtype=float)

    def make_entry(self, key, method, position, note=""):
        side, label = key
        return {
            "atlas": self.regions.atlas, "hemisphere": side, "label_index": int(label),
            "name": item_source(self.region_items[key]), "source": self.review_source,
            "model_key": self.review_key, "area_mm2": self.areas[key],
            "opposite_mm2": self.opposite_areas.get(key),
            "method": method, "ras_mm": list(map(float, position)), "note": note,
            "units_assumed": bool(getattr(self.model, "units_assumed", False)),
            "fmri_used": False, "clinical_use": False,
        }

    def snapshot(self):
        return [entry.copy() for entry in self.demo_entries], self.saved_points.currentIndex()

    def remember(self):
        self.undo_stack.append(self.snapshot())
        del self.undo_stack[:-30]
        self.redo_stack.clear()

    def restore_entries(self, source, destination):
        if source:
            destination.append(self.snapshot())
            self.clear_pick()
            self.demo_entries, index = source.pop()
            self.sync_entries(index)

    def import_entries(self, entries):
        self.remember()
        self.clear_pick()
        self.demo_entries = entries
        self.demo_toggle.setChecked(True)
        self.sync_entries(len(entries) - 1)

    def confirm_region(self, *, study_example=None):
        if self.selected_key not in self.region_items or self.selected_key in self.hidden_regions:
            return
        self.remember()
        method = "surface_click" if self.pick_point is not None else "vertex_mean"
        entry = self.make_entry(self.selected_key, method, self.preview_position)
        if study_example:
            add_study_reference(entry, self, study_example)
        self.confirmed_preview = entry
        self.demo_entries.append(entry)
        self.sync_entries(len(self.demo_entries) - 1)

    def clear_selection(self):
        self.remember()
        self.confirmed_preview = None
        self.demo_entries.clear()
        self.sync_entries(-1)

    def remove_entry(self):
        index = self.saved_points.currentIndex()
        if index >= 0:
            self.remember()
            if self.demo_entries.pop(index) is self.confirmed_preview:
                self.confirmed_preview = None
            self.sync_entries(min(index, len(self.demo_entries) - 1))

    def sync_entries(self, index):
        set_ui(self.demo_toggle, f"Anatomy review ({len(self.demo_entries)})" if self.demo_entries else "Anatomy review")
        self.demo_toggle.setVisible(self.inspector.currentIndex() != 3 or bool(self.demo_entries))
        with QSignalBlocker(self.saved_points):
            self.saved_points.clear()
            for i, entry in enumerate(self.demo_entries, 1):
                prefix = entry.get("study_example", "")
                self.saved_points.addItem(f"#{i} {prefix}  {entry['name']}")
            translate_items(self.saved_points)
            self.saved_points.setCurrentIndex(index)
        self.review_entry(index)
        self.demo_changed.emit()

    def end_note_edit(self):
        self.editing_note = False

    def edit_note(self, text):
        if self.demo_selection:
            if not self.editing_note:
                self.remember()
                self.editing_note = True
                self.undo_action.setEnabled(True)
                self.redo_action.setEnabled(False)
            self.demo_selection["note"] = text
            set_ui(self.save_point_button, "Save point")
            self.demo_changed.emit()

    def review_entry(self, index):
        self.end_note_edit()
        if self.sender() is self.saved_points:
            self.clear_pick()
        self.demo_selection = self.demo_entries[index] if index >= 0 else None
        set_ui(self.save_point_button, "Save point")
        self.demo_note.setText(self.demo_selection["note"] if self.demo_selection else "")
        self.update_demo()
        self.draw_entries()

    def draw_entries(self):
        if self.renderer is None:
            return
        for marker in self.demo_markers:
            self.renderer.RemoveViewProp(marker)
        self.demo_markers.clear()
        if self.demo_toggle.isChecked():
            previous = None
            for entry in self.demo_entries:
                if (entry["hemisphere"], entry["label_index"]) in self.hidden_regions:
                    previous = None
                    continue
                if self.lines_action.isChecked() and previous is not None:
                    from vtkmodules.vtkFiltersSources import vtkLineSource
                    from vtkmodules.vtkRenderingCore import vtkActor2D, vtkCoordinate, vtkPolyDataMapper2D
                    line = vtkLineSource()
                    line.SetPoint1(*previous)
                    line.SetPoint2(*entry["ras_mm"])
                    coords = vtkCoordinate()
                    coords.SetCoordinateSystemToWorld()
                    mapper = vtkPolyDataMapper2D()
                    mapper.SetTransformCoordinate(coords)
                    mapper.SetInputConnection(line.GetOutputPort())
                    actor = vtkActor2D()
                    actor.SetMapper(mapper)
                    actor.GetProperty().SetColor(1, .78, .12)
                    actor.GetProperty().SetLineWidth(3)
                    actor.PickableOff()
                    actor.UseBoundsOff()
                    self.renderer.AddViewProp(actor)
                    self.demo_markers.append(actor)
                previous = entry["ras_mm"]
                if entry["method"] != "surface_click":
                    continue
                marker = self.point_marker(entry["ras_mm"], 3.1)
                marker.GetProperty().SetColor(*((1, .74, .06) if entry is self.demo_selection else (.1, .9, 1)))
                self.demo_markers.append(marker)
        self.render()

    @staticmethod
    def xyz(point):
        return ", ".join(f"{v:.1f}" for v in point)

    def send_position(self, position):
        self.active_position = None if position is None else tuple(position)
        if self.active_position != self.last_location:
            self.last_location = self.active_position
            self.locate_requested.emit(self.active_position)

    def update_demo(self):
        selected = self.selected_key in self.region_items and self.selected_key not in self.hidden_regions
        complete = self.confirmed_preview is not None or (self.demo_entries and not selected)
        self.confirm_demo.setVisible(bool(selected and not complete))
        self.undo_action.setEnabled(bool(self.undo_stack))
        self.redo_action.setEnabled(bool(self.redo_stack))
        self.clear_action.setEnabled(bool(self.demo_entries))
        self.load_action.setEnabled(self.regions is not None and self.detail_available)
        self.review_tools.setEnabled(self.detail_available)
        self.confirm_demo.setDisabled(not selected or bool(complete) or not self.detail_available or len(self.demo_entries) >= 1000)
        for widget in (self.remove_demo, self.saved_points, self.demo_note, self.save_point_button):
            widget.setVisible(bool(complete and self.demo_selection))
        self.save_point_button.setEnabled(self.detail_available and bool(complete))
        set_ui(self.confirm_demo, "Add point" if self.pick_point is not None else "Add region")
        step = "1 / 3    Choose a point or region"
        if not self.regions_supported:
            message = "Open a head model with cortical regions to start."
        elif self.regions is None:
            message = "Choose a map under Cortical atlas. Select an available atlas to show regions."
        elif complete:
            step = f"3 / 3    Review and export   |   {len(self.demo_entries)} added"
            message = "Add a note and choose Save point. Export creates a report for the current atlas."
        elif not selected:
            message = "Click the brain to mark a surface point, or select a name to record the region\u2019s mean position."
        else:
            side, label = self.selected_key
            if self.pick_point is None:
                self.preview_position = self.region_mean(self.selected_key)
                step = "2 / 3    Check the region mean"
            else:
                self.preview_position = self.pick_point
                step = "2 / 3    Check the surface point"
            message = f"{item_source(self.region_items[self.selected_key])}\nModel RAS ({self.xyz(self.preview_position)}) mm"
        if complete and self.demo_selection and self.demo_selection.get("study_example"):
            step = f"{self.demo_selection['study_example']}   /   Your point in Anatomy review"
            message = ("Show MRI checks the point in three slices. "
                       "Add a note and choose Save point. Export includes the reference distance.")
        set_ui(self.review_step, step)
        set_ui(self.demo_status, message)
        info = "Anatomical demo only. No fMRI or clinical targeting."
        if self.demo_selection:
            i = self.saved_points.currentIndex()
            item = self.demo_selection
            kind = "Point" if item["method"] == "surface_click" else "Mean"
            info = f"#{i+1} {kind} RAS ({self.xyz(item['ras_mm'])}) mm"
            if "reference_distance_mm" in item:
                info += f"   |   Geometric reference {item['reference_distance_mm']:.2f} mm"
            if i > 0:
                from math import dist
                distance = dist(item["ras_mm"], self.demo_entries[i - 1]["ras_mm"])
                info += f"   |   #{i} to #{i+1} straight line {distance:.2f} mm"
            if (item["hemisphere"], item["label_index"]) in self.hidden_regions:
                info += " (hidden)"
        position = None
        key = None
        if selected and not complete:
            key, position = self.selected_key, self.preview_position
        elif self.demo_selection:
            key = (item["hemisphere"], item["label_index"])
            position = item["ras_mm"]
        if key is not None:
            side = "Left" if key[0] == "lh" else "Right"
            opposite = "Right" if key[0] == "lh" else "Left"
            area = f"{side} surface {self.areas[key]:,.1f} mm\u00b2"
            if key in self.opposite_areas:
                area += f"   |   {opposite} counterpart {self.opposite_areas[key]:,.1f} mm\u00b2"
            info = area if not complete else info + "\n" + area
        if getattr(self.model, "units_assumed", False):
            info += "   |   Assumed mm, scale unverified"
        self.mri_button.setVisible(position is not None)
        if self.demo_toggle.isChecked():
            self.send_position(position)
        if self.lines_action.isChecked() and len(self.demo_entries) > 1:
            info += "   |   Projected lines"
        set_ui(self.measurement, info)
        self.measurement.setToolTip("Anatomical demo only. Straight-line distances. The study reference is a geometric example only.")

    def set_panel(self, visible):
        self.inspector.setVisible(visible)
        set_ui(self.panel_button, "Hide panel" if visible else "Show panel")

    def update_pick_caption(self):
        show = self.inspector.currentIndex() < 2 and self.selected_key is not None
        text = source_text(self.region_picked_label) if show else ""
        set_ui(self.picked_name, text, "toolTip")
        set_ui(self.picked_name, self.picked_name.fontMetrics().elidedText(
            text, Qt.TextElideMode.ElideRight, max(0, self.picked_name.width())))

    def update_layer_hint(self):
        if self.model is None:
            text = "Open a 3D result to see its tissues."
        elif self.regions is not None:
            text = "The atlas replaces the brain layer. Choose Off in Brain regions to restore it."
        else:
            missing = [name for key, name in (("brain", "brain"), ("head", "skin")) if key not in self.presets]
            text = f"This result has no {' or '.join(missing)} layer." if missing else ""
        set_ui(self.layer_hint, text)
        self.layer_hint.setVisible(bool(text))

    def view_state(self):
        camera = self.renderer.GetActiveCamera() if self.renderer is not None else None
        return {
            "camera": None if camera is None else {
                "position": list(camera.GetPosition()), "focal": list(camera.GetFocalPoint()),
                "up": list(camera.GetViewUp()), "parallel": bool(camera.GetParallelProjection()),
                "scale": camera.GetParallelScale(), "angle": camera.GetViewAngle(),
            },
            "tissues": {str(tag): [check.isChecked(), self.sliders[tag].value()]
                        for tag, check in self.checks.items()},
            "planes": self.show_planes.isChecked(),
            "surface_step": self.model.surface_step,
            "surface_smoothing": self.model.surface_smoothing,
            "atlas": self.regions.atlas if self.regions is not None else "",
            "hidden_regions": [list(key) for key in sorted(self.hidden_regions)],
            "highlight": self.region_targets.isChecked(),
            "restore_brain": self.restore_brain,
        }

    def restore_view(self, state, regions):
        if self.regions is not regions:
            self.set_regions(regions)
        self.region_targets.blockSignals(True)
        self.region_targets.setChecked(state["highlight"])
        self.region_targets.blockSignals(False)
        self.hidden_regions = {tuple(key) for key in state["hidden_regions"]}
        self.restore_brain = state["restore_brain"]
        self.region_list.blockSignals(True)
        for row in range(self.region_list.count()):
            item = self.region_list.item(row)
            key = tuple(item.data(Qt.ItemDataRole.UserRole))
            item.setCheckState(Qt.CheckState.Unchecked if key in self.hidden_regions else Qt.CheckState.Checked)
        self.region_list.blockSignals(False)
        for tag, (visible, opacity) in state["tissues"].items():
            tag = int(tag)
            if tag in self.checks:
                self.checks[tag].setChecked(visible)
                self.sliders[tag].setValue(opacity)
        self.show_planes.setChecked(state["planes"])
        if state["camera"] is not None and self.renderer is not None:
            view = state["camera"]
            camera = self.renderer.GetActiveCamera()
            camera.SetPosition(*view["position"])
            camera.SetFocalPoint(*view["focal"])
            camera.SetViewUp(*view["up"])
            camera.SetParallelProjection(view["parallel"])
            camera.SetParallelScale(view["scale"])
            camera.SetViewAngle(view["angle"])
            self.renderer.ResetCameraClippingRange()
        self.refresh_regions()

    def clear(self):
        self.reset_regions()
        self.model = None
        self.show_planes.setEnabled(False)
        self.coordinate_note.clear()
        self.update_layer_hint()
        self.set_region_controls(False, "Open a head model to see available atlases.")
        self.reset_button.setEnabled(False)
        self.actors.clear()
        self.planes.clear()
        if hasattr(self, "marker"):
            self.marker.SetEnabled(False)
        if self.renderer is not None:
            self.renderer.RemoveAllViewProps()
            self.render()
        while self.tissue_layout.count():
            item = self.tissue_layout.takeAt(0)
            item.widget().hide()
            item.widget().deleteLater()
        self.checks.clear()
        self.sliders.clear()
        self.presets.clear()
        for button in self.preset_buttons.values():
            button.setEnabled(False)
        set_ui(self.summary, "No result is open. Open a saved result or create a segmentation, then return to 3D view.")
        self.set_detail_available(self.detail_available)

    def set_detail_available(self, available):
        self.detail_available = available
        self.guide.refresh()
        if hasattr(self, "demo_card"):
            self.update_demo()
        self.region_atlas.setEnabled(available and self.regions_supported)
        self.sync_choices()
        enabled = available and self.model is not None and self.model.kind == "e1"
        self.detail.setEnabled(enabled)
        self.smoothing.setEnabled(enabled)
        self.detail_button.setEnabled(enabled)
        if self.model is None:
            hint = "Open or create an AI segmentation to adjust its surfaces."
        elif self.model.kind != "e1":
            hint = "This model has a fixed mesh. Open an AI result to change surface detail."
        elif not available:
            hint = "Wait for the current task to finish."
        else:
            hint = "Smaller steps show more detail. Set smoothing to 0 for the raw surface. Only the preview changes."
        set_ui(self.surface_hint, hint)

    def set_model(self, model):
        self.clear()
        self.model = model
        self.show_planes.setEnabled(True)
        self.detail.setCurrentIndex(self.detail.findData(model.surface_step))
        self.smoothing.setValue(model.surface_smoothing)
        self.set_detail_available(self.detail_available)
        self.update_region_support(model)
        count = sum(len(surface.triangles) for surface in model.surfaces)
        title = model.labels[0].name if model.kind == "e1" else model.directory.name
        set_ui(self.summary, "\n".join((title, f"{len(model.surfaces)} surfaces · {count:,} triangles",
                                         model.geometry_note, *model.notes)))
        set_ui(self.summary, str(model.mesh_path or model.labels[0]), "toolTip")
        units = "assumed mm · physical scale unverified" if model.units_assumed else "mm"
        set_ui(self.coordinate_note, f"Drag to rotate   ·   Shift + drag to pan   ·   Scroll to zoom   |   RAS · {units}")
        self.presets = {surface.role: surface.tag for surface in model.surfaces if surface.role}
        for surface in model.surfaces:
            name = surface.name or f"Surface {surface.tag}"
            name = name.replace("_", " ").replace("-", " ")
            row = QWidget()
            column = QVBoxLayout(row)
            column.setContentsMargins(0, 0, 0, 0)
            column.setSpacing(2)
            header = QHBoxLayout()
            check = RowCheckBox(name)
            set_ui(check, name)
            set_ui(check, f"Surface {surface.tag} · {len(surface.triangles):,} triangles", "toolTip")
            check.setChecked(surface.role is not None)
            check.toggled.connect(lambda checked, tag=surface.tag: self.set_visibility(tag, checked))
            slider = ValueSlider(Qt.Orientation.Horizontal)
            slider.sliderPressed.connect(lambda: self.preview_mode(True))
            slider.sliderReleased.connect(lambda: self.preview_mode(False))
            slider.setRange(0, 100)
            slider.setValue(20 if surface.role == "head" else 100)
            set_ui(slider, f"{name} opacity", "accessibleName")
            slider.valueChanged.connect(lambda value, tag=surface.tag: self.set_opacity(tag, value))
            self.checks[surface.tag], self.sliders[surface.tag] = check, slider
            value_label = QLabel(f"{slider.value()}%")
            value_label.setObjectName("opacityValue")
            value_label.setEnabled(check.isChecked())
            check.toggled.connect(value_label.setEnabled)
            slider.setEnabled(check.isChecked())
            check.toggled.connect(slider.setEnabled)
            slider.valueChanged.connect(lambda value, label=value_label: label.setText(f"{value}%"))
            header.addWidget(check, 1)
            header.addWidget(value_label)
            column.addLayout(header)
            column.addWidget(slider)
            self.tissue_layout.addWidget(row)
        if not any(check.isChecked() for check in self.checks.values()):
            next(iter(self.checks.values())).setChecked(True)
        self.update_layer_hint()
        self.preset_buttons[True].setEnabled("brain" in self.presets)
        self.preset_buttons[False].setEnabled("head" in self.presets)
        if self.renderer is not None:
            self.build_scene()

    def replace_model(self, model):
        """Keep the user's tissue controls and camera when changing surface detail."""
        states = {tag: (check.isChecked(), self.sliders[tag].value()) for tag, check in self.checks.items()}
        camera = None
        if self.renderer is not None:
            current = self.renderer.GetActiveCamera()
            camera = current.NewInstance()
            camera.DeepCopy(current)
        self.set_model(model)
        for tag, (visible, opacity) in states.items():
            if tag in self.checks:
                self.checks[tag].setChecked(visible)
                self.sliders[tag].setValue(opacity)
        if camera is not None:
            self.renderer.GetActiveCamera().DeepCopy(camera)
            self.renderer.ResetCameraClippingRange()
            self.render()

    def ensure_renderer(self):
        if self.model is None:
            return
        if self.canvas is None:
            # The FBO adapter avoids Qt 6.10+ native-window repaint loops on macOS.
            from pyvistaqt.rwi import QVTKRenderWindowInteractor
            from vtkmodules.vtkRenderingCore import vtkRenderer
            import vtkmodules.vtkRenderingOpenGL2  # register OpenGL renderer
            self.canvas = QVTKRenderWindowInteractor(self)
            # Preserve the previous framebuffer between Qt compositions, especially
            # while the top-level window switches into and out of full screen.
            self.canvas.setUpdateBehavior(self.canvas.UpdateBehavior.PartialUpdate)
            self.canvas.setAccessibleName("Interactive 3D head model")
            self.viewport.removeWidget(self.empty)
            self.empty.hide()
            self.viewport.insertWidget(1, self.canvas, 1)
            window = self.canvas.GetRenderWindow()
            window.SetAlphaBitPlanes(1)
            window.SetMultiSamples(0)
            self.renderer = vtkRenderer()
            self.renderer.SetBackground(.063, .110, .129)
            self.renderer.SetUseDepthPeeling(True)
            self.renderer.SetMaximumNumberOfPeels(8)
            self.renderer.SetOcclusionRatio(.1)
            window.AddRenderer(self.renderer)
            from vtkmodules.vtkInteractionStyle import vtkInteractorStyleTrackballCamera
            self.canvas.SetInteractorStyle(vtkInteractorStyleTrackballCamera())
            self.canvas.Initialize()
            self.install_picker()
            self.build_scene()

    def build_scene(self):
        from vtkmodules.util.numpy_support import numpy_to_vtk, numpy_to_vtkIdTypeArray
        from vtkmodules.vtkCommonCore import vtkPoints
        from vtkmodules.vtkCommonDataModel import vtkCellArray, vtkPolyData
        from vtkmodules.vtkFiltersCore import vtkPolyDataNormals
        from vtkmodules.vtkRenderingCore import vtkActor, vtkPolyDataMapper
        self.renderer.RemoveAllViewProps()
        self.actors.clear()
        self.planes.clear()
        for surface in self.model.surfaces:
            points = vtkPoints()
            points.SetData(numpy_to_vtk(surface.points, deep=True))
            cells = vtkCellArray()
            offsets = np.arange(0, surface.triangles.size + 1, 3, dtype=np.int64)
            cells.SetData(numpy_to_vtkIdTypeArray(offsets, deep=True),
                          numpy_to_vtkIdTypeArray(surface.triangles.astype(np.int64).ravel(), deep=True))
            poly = vtkPolyData()
            poly.SetPoints(points)
            poly.SetPolys(cells)
            normals = vtkPolyDataNormals()
            normals.SetInputData(poly)
            normals.SplittingOff()
            normals.ConsistencyOn()
            mapper = vtkPolyDataMapper()
            mapper.SetInputConnection(normals.GetOutputPort())
            mapper.ScalarVisibilityOff()
            actor = vtkActor()
            actor.SetMapper(mapper)
            color = surface.color or label_color(surface.tag)
            actor.GetProperty().SetColor(*(channel / 255 for channel in color))
            actor.GetProperty().SetOpacity(self.sliders[surface.tag].value() / 100)
            actor.SetVisibility(self.checks[surface.tag].isChecked())
            self.renderer.AddActor(actor)
            self.actors[surface.tag] = actor
        self.region_actors = []  # RemoveAllViewProps dropped them; draw them again
        self.pick_props = []
        self.build_region_actors()
        self.draw_entries()
        self.add_orientation_marker()
        self.update_planes()
        self.reset_button.setEnabled(True)
        self.reset_camera()

    def add_orientation_marker(self):
        from vtkmodules.vtkRenderingAnnotation import vtkAnnotatedCubeActor
        from vtkmodules.vtkInteractionWidgets import vtkOrientationMarkerWidget
        if hasattr(self, "marker"):
            self.marker.SetEnabled(False)
        cube = vtkAnnotatedCubeActor()
        for axis, positive, negative in (("X", "R", "L"), ("Y", "A", "P"), ("Z", "S", "I")):
            getattr(cube, f"Set{axis}PlusFaceText")(positive)
            getattr(cube, f"Set{axis}MinusFaceText")(negative)
        cube.GetCubeProperty().SetColor(.65, .79, .74)
        self.marker = vtkOrientationMarkerWidget()
        self.marker.SetOrientationMarker(cube)
        self.marker.SetInteractor(self.canvas.GetRenderWindow().GetInteractor())
        self.marker.SetViewport(0, 0, .16, .16)
        self.marker.SetEnabled(True)
        self.marker.InteractiveOff()

    def set_visibility(self, tag, checked):
        if tag in self.actors:
            self.actors[tag].SetVisibility(checked)
            self.render()

    def set_opacity(self, tag, value):
        if tag in self.actors:
            self.actors[tag].GetProperty().SetOpacity(value / 100)
            self.render()

    def preset(self, brain):
        selected = self.presets.get("brain" if brain else "head")
        if selected is None:
            return
        for tag, check in self.checks.items():
            check.setChecked(tag == selected and not (brain and self.regions is not None))
        if selected in self.sliders and (not brain or self.sliders[selected].value() == 0):
            self.sliders[selected].setValue(100)
        if brain and self.regions is not None:
            # The colored pial layer replaces the gray matter surface it would otherwise overlap.
            self.restore_brain = selected
        elif not brain:
            self.restore_brain = None
        self.reset_camera()

    def preview_mode(self, active):
        if self.renderer is not None:
            self.renderer.SetUseDepthPeeling(not active)
            if not active:
                self.render()

    def focus_region(self):
        if self.selected_key is None or self.renderer is None:
            return
        self.flight.stop()
        side, label = self.selected_key
        hemi = next(h for h in self.regions.hemispheres if h.name == side)
        target = hemi.points[hemi.labels == label].mean(axis=0)
        camera = self.renderer.GetActiveCamera()
        start = np.array(camera.GetFocalPoint())
        distance = camera.GetDistance()
        # Keep the viewing direction and avoid zooming further on repeated clicks.
        end_distance = min(distance, 95 / np.tan(np.deg2rad(camera.GetViewAngle() / 2)))
        position = np.array(camera.GetPosition())
        end = target + (position - start) * end_distance / distance
        self.flight_path = start, target - start, position, end - position
        if not self.window().isFullScreen() and self.style().styleHint(QStyle.StyleHint.SH_Widget_Animate):
            self.flight.start()
        else:
            self.fly_frame(1.0)

    def fly_frame(self, amount):
        start, shift, position, move = self.flight_path
        t = amount * amount * (3 - 2 * amount)
        camera = self.renderer.GetActiveCamera()
        camera.SetFocalPoint(*(start + t * shift))
        camera.SetPosition(*(position + t * move))
        self.renderer.ResetCameraClippingRange()
        self.render()

    def reset_camera(self):
        self.flight.stop()
        if self.renderer is None or not self.actors:
            return
        from vtkmodules.vtkCommonDataModel import vtkBoundingBox
        box = vtkBoundingBox()
        box.SetBounds(self.renderer.ComputeVisiblePropBounds())
        if not box.IsValid():
            for actor in self.actors.values():
                box.AddBounds(actor.GetBounds())
        bounds = [0.0] * 6
        box.GetBounds(bounds)
        center = np.asarray(bounds).reshape(3, 2).mean(axis=1)
        camera = self.renderer.GetActiveCamera()
        camera.SetFocalPoint(*center)
        camera.SetPosition(*(center + [250, 400, 120]))
        camera.SetViewUp(0, 0, 1)
        camera.SetParallelProjection(False)
        camera.SetViewAngle(30.0)
        camera.SetWindowCenter(0.0, 0.0)
        self.renderer.ResetCamera(bounds)
        camera.OrthogonalizeViewUp()
        camera.Zoom(1.16)
        self.renderer.ResetCameraClippingRange(bounds)
        self.render()

    def move_plane(self, axis, index):
        self.indices[axis] = index
        if self.renderer is not None and self.model is not None and len(self.planes) == 3:
            actor = plane_actor(self.model.volume, axis, index, self.level, self.width)
            self.renderer.RemoveActor(self.planes[axis])
            self.planes[axis] = actor
            self.renderer.AddActor(actor)
            self.render()

    def update_planes(self, *args):
        if self.renderer is None or self.model is None:
            return
        for actor in self.planes:
            self.renderer.RemoveActor(actor)
        self.planes.clear()
        if self.show_planes.isChecked():
            for axis, index in enumerate(self.indices):
                actor = plane_actor(self.model.volume, axis, index, self.level, self.width)
                self.renderer.AddActor(actor)
                self.planes.append(actor)
        self.render()

    def render(self):
        if self.canvas is not None:
            self.canvas.Render()

    # Brain regions: an atlas mapped onto charm's pial surface, drawn as a separate colored layer.

    def build_region_controls(self, controls):
        box = QWidget()
        self.regions_box = box
        layout = QVBoxLayout(box)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        self.region_atlas = Choice()
        self.region_atlas.setAccessibleName("Brain region atlas")
        for title, value in REGION_ATLASES:
            self.region_atlas.addItem(title, value)

        self.region_atlas.currentIndexChanged.connect(
            lambda *_: self.regions_requested.emit(self.region_atlas.currentData() or ""))
        # Inline choices keep native popup windows off the full-screen GL surface.
        self.region_atlas.setParent(box)
        self.region_atlas.hide()
        self.atlas_title = QLabel("Cortical atlas")
        self.atlas_title.setObjectName("cardTitle")
        layout.addWidget(self.atlas_title)
        choices = QHBoxLayout()
        choices.setSpacing(4)
        self.atlas_buttons = []
        for index, (title, value) in enumerate(REGION_ATLASES):
            button = QPushButton(("Off", "DK40", "a2009s", "HCP")[index])
            button.setObjectName("atlasChoice")
            button.setCheckable(True)
            button.clicked.connect(lambda _, i=index: self.select_atlas(i))
            self.atlas_buttons.append(button)
            choices.addWidget(button)
        layout.addLayout(choices)
        self.region_targets = RowCheckBox("Highlight M1 and approximate DLPFC")
        self.region_targets.setToolTip("Motor cortex in red; middle frontal regions around DLPFC in orange. "
                                       "The DLPFC mark is an atlas approximation, not a treatment target.")
        self.region_targets.toggled.connect(lambda *_: self.refresh_regions())

        self.region_hint = QLabel()
        self.region_hint.setObjectName("subtitle")
        self.region_hint.setWordWrap(True)
        layout.addWidget(self.region_hint)
        layout.addWidget(self.region_targets)
        self.color_legend = QLabel()
        self.color_legend.setObjectName("subtitle")
        self.color_legend.setWordWrap(True)
        layout.addWidget(self.color_legend)
        self.region_picked_label = QLabel("Click the cortex to name a region.")
        self.region_picked_label.setTextFormat(Qt.TextFormat.PlainText)
        self.region_picked_label.setWordWrap(True)
        self.region_picked_label.setObjectName("pickedRegion")
        self.region_search = QLineEdit()
        self.region_search.setPlaceholderText("Search by name, side or M1…")
        self.region_search.setAccessibleName("Filter regions by name, side or group")
        self.region_search.setClearButtonEnabled(True)
        self.region_search.textChanged.connect(self.filter_regions)
        filters = QHBoxLayout()
        filters.addWidget(self.region_search, 1)
        self.side = Choice()
        self.side.setAccessibleName("Hemisphere")
        for title, side in (("Both", ""), ("Left", "lh"), ("Right", "rh")):
            self.side.addItem(title, side)
        self.side.currentIndexChanged.connect(self.filter_regions)
        filters.addWidget(self.side)
        layout.addLayout(filters)
        layout.addWidget(self.region_picked_label)
        self.region_list = QListWidget()
        self.region_list.setAccessibleName("Brain regions shown in 3D")
        self.region_list.setObjectName("regionList")
        self.region_list.setMinimumHeight(112)
        self.region_list.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Ignored)
        self.region_list.setWordWrap(True)
        self.region_list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.region_list.setVerticalScrollMode(QListWidget.ScrollMode.ScrollPerPixel)
        self.region_list.currentItemChanged.connect(self.focus_item)
        self.region_list.itemChanged.connect(self.region_item_changed)
        layout.addWidget(self.region_list, 1)
        actions = QHBoxLayout()
        self.focus_button = QPushButton("Center region")
        self.focus_button.setToolTip("Move the camera closer to the selected region. Visible layers stay the same.")
        self.focus_button.clicked.connect(self.focus_region)
        self.isolate_button = QPushButton("Show only this")
        self.isolate_button.clicked.connect(self.isolate_region)
        self.isolate_button.setToolTip("Hide the other regions on both sides. Show all regions restores them.")
        for button in (self.focus_button, self.isolate_button):
            compact_action(button)
            actions.addWidget(button)
        layout.addLayout(actions)
        self.dim = RowCheckBox("Dim other regions")
        self.dim.toggled.connect(self.update_dimming)
        self.dimmed = []
        layout.addWidget(self.dim)
        buttons = QHBoxLayout()
        self.region_buttons = []
        for text, visible in (("Show all regions", True), ("Hide all regions", False)):
            button = QPushButton(text)
            compact_action(button)
            set_ui(button, ("Show" if visible else "Hide") + " every atlas region on both sides, including filtered rows.", "toolTip")
            button.clicked.connect(lambda checked=False, visible=visible: self.set_all_regions(visible))
            buttons.addWidget(button)
            self.region_buttons.append(button)
        layout.addLayout(buttons)
        controls.addWidget(box, 1)
        self.region_items = {}
        self.set_region_controls(False, "Open a head model to see available atlases.")

    def set_region_controls(self, supported, hint=None):
        self.regions_supported = supported
        shown = supported and self.regions is not None
        self.region_atlas.setEnabled(supported and self.detail_available)
        self.sync_choices()
        for widget in (self.region_targets, self.color_legend, self.region_search, self.region_picked_label,
                       self.side, self.dim, self.focus_button, self.isolate_button,
                       self.region_list, *self.region_buttons):
            widget.setVisible(shown)
            widget.setEnabled(shown)
        self.update_selection_actions()
        if hint is not None:
            set_ui(self.region_hint, hint)
            self.available_hint = hint
        elif not shown:
            set_ui(self.region_hint, self.available_hint)

    def filter_regions(self):
        terms = self.region_search.text().casefold().split()
        side = self.side.currentData()
        matches = 0
        with QSignalBlocker(self.region_list):
            for key, item in self.region_items.items():
                words = (item_source(item) + " " + translate_region(item_source(item)) + " " + item.toolTip()).casefold()
                match = (not side or side == key[0]) and all(term in words for term in terms)
                item.setHidden(not match)
                matches += int(match)
        if self.selected_key in self.region_items and self.region_items[self.selected_key].isHidden():
            self.clear_pick()
        if self.regions is not None:
            set_ui(self.region_hint, self.atlas_hint if not terms and not side else
                                     (f"{matches} matches · Visibility buttons affect both sides."
                                      if matches else "No matches. Try a shorter name or clear the search."))

    def update_region_support(self, model):
        try:
            regions = regions_module()
        except ImportError:
            self.set_region_controls(False, "Brain regions are unavailable: tools/brain_regions is missing.")
            return
        predicted = model.kind == "e1" and getattr(model, "regions_source", None) is not None
        self.predicted_atlas = None
        if predicted:
            from brain_regions import volume_regions
            try:
                self.predicted_atlas = volume_regions.predicted_atlas(
                    volume_regions.read_label_names(model.regions_source[1]))
            except (OSError, KeyError, ValueError, TypeError, AttributeError):
                self.set_region_controls(False, "Could not read predicted region names.")
                return
        with QSignalBlocker(self.region_atlas):
            title, value = REGION_ATLASES[1]
            if self.predicted_atlas == "DKT31":
                title, value = "DKT31 · 31 regions per side", "DKT31"
            set_combo_text(self.region_atlas, 1, title)
            self.region_atlas.setItemData(1, value)
            set_ui(self.atlas_buttons[1], value)
        if predicted:
            version = "E5" if self.predicted_atlas == "DKT31" else "E4"
            version = version if self.show_model_names else "This model"
            hint = f"{version} supports {self.predicted_atlas} only. Predictions are unvalidated."
            for index in range(self.region_atlas.count()):
                value = self.region_atlas.itemData(index)
                if value:
                    item = self.region_atlas.model().item(index)
                    item.setEnabled(value == self.predicted_atlas)
                    item.setToolTip("" if value == self.predicted_atlas else hint)
            self.set_region_controls(True, hint)
        elif model.kind != "simnibs":
            self.set_region_controls(False, "This model has no brain regions. Open a model with an atlas.")
        elif not regions.has_cortex(model.directory):
            self.set_region_controls(False, "This model has no cortical surfaces. Open a model with pial and registered sphere files.")
        else:
            available = regions.available_atlases()
            for index in range(self.region_atlas.count()):
                value = self.region_atlas.itemData(index)
                if value:
                    item = self.region_atlas.model().item(index)
                    item.setEnabled(value in available)
                    item.setToolTip("" if value in available else
                                    "Needs a SimNIBS 4 install; its data use terms keep it out of this repository.")
            missing = "" if "HCP_MMP1" in available else " HCP-MMP1 needs SimNIBS 4 installed."
            self.set_region_controls(bool(available), "Off shows tissues. DK40 maps 34 regions per side, a2009s maps 74." + missing if available
                                     else "Atlas files missing. Restore the bundled atlas or install SimNIBS 4.")

    def select_atlas(self, index):
        self.region_atlas.setCurrentIndex(index)
        self.sync_choices()

    def sync_choices(self):
        titles = ("Cortical atlas", self.region_atlas.itemData(1), "a2009s", "HCP-MMP1")
        hints = ("Remove the region colours and return to the tissue view.",
                 "31 regions per hemisphere." if titles[1] == "DKT31" else "Broader map. 34 regions per hemisphere.",
                 "Detailed map. 74 regions per hemisphere.",
                 "Fine map. 180 regions per hemisphere.")
        index = self.region_atlas.currentIndex()
        set_ui(self.atlas_title, "Cortical atlas" if index == 0 else f"Cortical atlas  /  {titles[index]}")
        for i, button in enumerate(self.atlas_buttons):
            item = self.region_atlas.model().item(i)
            button.setEnabled(self.region_atlas.isEnabled() and item.isEnabled())
            button.setChecked(self.region_atlas.currentIndex() == i)
            set_ui(button, combo_source(self.region_atlas, i) + ". " + hints[i], "accessibleName")
            set_ui(button, hints[i] if item.isEnabled() else item.toolTip(), "toolTip")

    def sync_atlas(self):
        with QSignalBlocker(self.region_atlas):
            atlas = self.regions.atlas if self.regions else ""
            self.region_atlas.setCurrentIndex(max(0, self.region_atlas.findData(atlas)))
        self.sync_choices()

    def review_states(self):
        """Keep confirmed entries separate for each atlas of the current model."""
        from region_review import review_record
        states = self.other_reviews.copy()
        if self.demo_entries:
            entries, index = self.snapshot()
            states[self.regions.atlas] = {"record": review_record(entries), "selected": index}
        return states

    def restore_reviews(self, states):
        from review_geometry import validated_entries
        self.other_reviews = states.copy()
        if self.regions is None or self.regions.atlas not in states:
            return
        saved = states[self.regions.atlas]
        entries = validated_entries(saved["record"], self)
        self.other_reviews.pop(self.regions.atlas)
        self.demo_entries = entries
        self.sync_entries(max(0, min(saved["selected"], len(entries) - 1)))

    def switch_regions(self, regions, *prepared):
        states = self.review_states()
        self.set_regions(regions, *prepared)
        self.restore_reviews(states)

    def reset_regions(self):
        self.other_reviews.clear()
        self.demo_toggle.setChecked(False)
        self.lines_action.setChecked(True)
        self.dim.setChecked(False)
        self.set_regions(None)
        with QSignalBlocker(self.region_targets):
            self.region_targets.setChecked(False)

    def set_regions(self, regions, trees=None, geometry=None, metrics=None):
        """Show an atlas (CortexRegions) on the cortex, or remove it with None."""
        self.guide.reset()
        self.clear_pick()
        self.demo_entries.clear()
        self.undo_stack.clear()
        self.redo_stack.clear()
        self.sync_entries(-1)
        self.regions = regions
        if regions is not None:
            metrics = metrics or atlas_metrics(regions)
            self.review_key = model_key(metrics, self.model)
            self.review_source = "surface_atlas" if regions.surface == "pial" else (
                "E5_prediction" if regions.atlas == "DKT31" else "E4_prediction")
            self.areas, self.opposite_areas = metrics[1:]
        self.hidden_regions.clear()
        self.region_trees = {}
        self.region_list.blockSignals(True)
        self.clear_pick()
        self.region_items.clear()
        self.region_list.clear()
        self.region_list.verticalScrollBar().setValue(0)
        with QSignalBlocker(self.side):
            self.side.setCurrentIndex(0)
        with QSignalBlocker(self.region_search):
            self.region_search.clear()
        brain = self.presets.get("brain")
        if brain in self.checks:
            self.checks[brain].setEnabled(regions is None)
            if brain in self.sliders:
                self.sliders[brain].setEnabled(regions is None and self.checks[brain].isChecked())
        if regions is None:
            if self.restore_brain is not None:
                tag = self.restore_brain
                self.restore_brain = None
                if tag in self.checks:
                    self.checks[tag].setChecked(True)
        else:
            from scipy.spatial import cKDTree
            by_name = {hemi.name: hemi for hemi in regions.hemispheres}
            for hemi_name, label, name, _ in regions.regions():
                title = region_title(regions, by_name[hemi_name], label)
                item = QListWidgetItem(title)
                item.setToolTip(name)
                self.region_items[hemi_name, label] = item
                item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
                item.setCheckState(Qt.CheckState.Checked)
                item.setData(Qt.ItemDataRole.UserRole, (hemi_name, label))
                self.region_list.addItem(item)
            translate_items(self.region_list)
            self.region_trees = trees or {hemi.name: cKDTree(hemi.points) for hemi in regions.hemispheres}
            brain = self.presets.get("brain")
            if brain in self.checks and self.checks[brain].isChecked() and self.restore_brain is None:
                self.restore_brain = brain  # the pial layer sits on the gray matter surface; avoid overlap
                self.checks[brain].setChecked(False)
            count = len(self.region_items)
            if regions.surface == "pial":
                self.atlas_hint = f"{count} regions across both sides. Tick to show, click a name to select."
            elif not self.show_model_names:
                self.atlas_hint = f"{count} predicted regions · estimated sides, unvalidated."
            else:
                self.atlas_hint = f"{count} regions predicted by {'E5' if regions.atlas == 'DKT31' else 'E4'} · estimated sides, unvalidated."
            set_ui(self.region_hint, self.atlas_hint)
        self.region_list.blockSignals(False)
        self.region_list.scrollToTop()
        self.sync_atlas()
        self.set_region_controls(self.regions_supported)
        self.update_layer_hint()
        self.refresh_regions(geometry)
        self.guide.refresh()

    def refresh_regions(self, geometry=None):
        self.update_demo()
        if self.regions is not None:
            highlighted = self.region_targets.isChecked()
            set_ui(self.color_legend,
                   "Red: M1 · Orange: approximate DLPFC. Gray includes other regions and unlabeled areas."
                   if highlighted else "Gray indicates surface areas without a cortical region label.")
            palettes = {h.name: self.regions.palette(h, highlighted) for h in self.regions.hemispheres}
            with QSignalBlocker(self.region_list):
                for (side, label), item in self.region_items.items():
                    item.setIcon(color_icon(palettes[side][label]))
        if self.renderer is not None:
            self.build_region_actors(geometry)
            self.render()

    def build_region_actors(self, geometry=None):
        if self.renderer is None:
            return
        # Keep the old actors live until both replacements are ready.
        replacements = []
        if self.regions is not None:
            for hemi in self.regions.hemispheres:
                colors = self.regions.vertex_colors(hemi, self.region_targets.isChecked())
                poly = geometry[hemi.name] if geometry else region_geometry(hemi.points, hemi.triangles)
                replacements.append((hemi, colored_actor(poly, colors)))
        for actor in self.region_actors:
            self.renderer.RemoveActor(actor)
        self.region_actors = []
        self.visibility_timer.stop()
        self.surface_cache.clear()
        self.dimmed.clear()
        self.region_colors.clear()
        self.focus_colors = None
        if self.regions is None:
            return
        for hemi, actor in replacements:
            self.renderer.AddActor(actor)
            self.region_actors.append(actor)
            poly = actor.GetMapper().GetInput()
            self.region_colors[hemi.name] = poly.GetPointData().GetScalars()
            self.surface_cache[hemi.name] = (poly, poly.GetPolys(), frozenset())
        self.apply_visibility()
        if self.selected_key is not None:
            self.highlight_selection()

    def apply_visibility(self):
        self.visibility_timer.stop()
        if not self.surface_cache:
            return
        for hemi in self.regions.hemispheres:
            poly, all_cells, previous = self.surface_cache[hemi.name]
            hidden = frozenset(label for side, label in self.hidden_regions if side == hemi.name)
            if hidden == previous:
                continue
            if hidden:
                keep = region_triangles(hemi, self.hidden_regions)
                poly.SetPolys(triangle_cells(hemi.triangles[keep]))
            else:
                poly.SetPolys(all_cells)
            self.surface_cache[hemi.name] = (poly, all_cells, hidden)
        self.render()

    def queue_visibility(self):
        self.update_demo()
        if self.demo_entries:
            self.draw_entries()
        if self.surface_cache and not self.visibility_timer.isActive():
            self.visibility_timer.start()

    def region_item_changed(self, item):
        key = tuple(item.data(Qt.ItemDataRole.UserRole))
        if item.checkState() == Qt.CheckState.Checked:
            self.hidden_regions.discard(key)
        else:
            self.hidden_regions.add(key)
            if key == self.selected_key:
                self.clear_pick()
        self.queue_visibility()

    def update_selection_actions(self):
        if hasattr(self, "demo_card"):
            self.update_demo()
        for button in (self.focus_button, self.isolate_button):
            button.setEnabled(self.selected_key is not None)

    def isolate_region(self):
        if self.selected_key is not None:
            self.set_hidden(set(self.region_items) - {self.selected_key})

    def set_all_regions(self, visible):
        self.set_hidden(set() if visible else set(self.region_items))

    def set_hidden(self, hidden):
        if self.selected_key in hidden:
            self.clear_pick()
        self.hidden_regions = hidden
        with QSignalBlocker(self.region_list):
            for key, item in self.region_items.items():
                item.setCheckState(Qt.CheckState.Unchecked if key in hidden else Qt.CheckState.Checked)
        self.queue_visibility()

    def nearest_region(self, point, *, include_hidden=False):
        """Return the visible label and its name within PICK_RADIUS_MM of a world point."""
        if self.regions is None:
            return None
        module = regions_module()
        best = None
        for hemi in self.regions.hemispheres:
            distance, index = self.region_trees[hemi.name].query(point)
            if distance <= PICK_RADIUS_MM and (best is None or distance < best[0]):
                best = (distance, hemi, int(index))
        if best is None:
            return None
        _, hemi, index = best
        label = int(hemi.labels[index])
        if label == module.UNKNOWN:
            if self.regions.surface != "pial":
                return None, f"{module.HEMISPHERE_NAMES[hemi.name]} · No cortical region label"
            return None, f"{module.HEMISPHERE_NAMES[hemi.name]} medial wall · not cortex"
        if not include_hidden and (hemi.name, label) in self.hidden_regions:
            return None
        return (hemi.name, label), region_title(self.regions, hemi, label)

    def region_at(self, point):
        result = self.nearest_region(point)
        return result[1] if result else None

    def install_picker(self):
        # VTK's trackball style can consume release events. Observe Qt before VTK
        # and use Qt's logical drag distance for both click and tap-to-click.
        from vtkmodules.vtkRenderingCore import vtkCellPicker
        self.picker = vtkCellPicker()
        self.picker.SetTolerance(0.0005)
        self.canvas.installEventFilter(self)

    def orbit(self, delta):
        if self.renderer is None:
            return
        dx, dy = delta.x(), delta.y()
        if abs(dx) > 2 * abs(dy):
            dy = 0
        elif abs(dy) > 2 * abs(dx):
            dx = 0
        camera = self.renderer.GetActiveCamera()
        camera.OrthogonalizeViewUp()
        camera.Azimuth(-dx * 0.32)
        camera.Elevation(dy * 0.32)
        camera.OrthogonalizeViewUp()
        self.renderer.ResetCameraClippingRange()
        self.renderer.UpdateLightsGeometryToFollowCamera()
        self.render()

    def end_drag(self):
        self.press_position = None
        if self.drag_position is not None:
            self.drag_position = None
            self.preview_mode(False)

    def eventFilter(self, watched, event):
        if watched is self.canvas:
            kind = event.type()
            if kind in (QEvent.Type.MouseButtonPress, QEvent.Type.MouseButtonDblClick, QEvent.Type.Wheel):
                self.flight.stop()
                if kind != QEvent.Type.Wheel and event.button() == Qt.MouseButton.LeftButton and not event.modifiers():
                    self.press_position = event.position()
                    return True
            elif kind in (QEvent.Type.UngrabMouse, QEvent.Type.Hide, QEvent.Type.FocusOut):
                self.end_drag()
            elif self.press_position is not None and kind in (QEvent.Type.MouseMove, QEvent.Type.MouseButtonRelease):
                pos = event.position()
                if kind == QEvent.Type.MouseButtonRelease:
                    tap = self.drag_position is None and (pos - self.press_position).manhattanLength() < QApplication.startDragDistance()
                    self.end_drag()
                    if tap and self.region_actors and event.button() == Qt.MouseButton.LeftButton:
                        scale = watched.devicePixelRatioF()
                        self.pick_at(round(pos.x() * scale), round((watched.height() - pos.y() - 1) * scale))
                else:
                    if self.drag_position is None:
                        if (pos - self.press_position).manhattanLength() < QApplication.startDragDistance():
                            return True
                        self.drag_position = self.press_position
                        self.preview_mode(True)
                    self.orbit(pos - self.drag_position)
                    self.drag_position = pos
                return True
        return super().eventFilter(watched, event)

    def pick_at(self, x, y):
        if self.visibility_timer.isActive():
            self.apply_visibility()
        self.picker.InitializePickList()
        for actor in self.region_actors:
            self.picker.AddPickList(actor)
        self.picker.PickFromListOn()
        if self.picker.Pick(x, y, 0, self.renderer):
            point = np.array(self.picker.GetPickPosition())
            name = self.region_at(point)
            if name:
                self.show_pick(point, name)
                self.guide.compare(point, name)
                return
        if self.guide.key is not None:
            self.guide.manual = None
            key = self.guide.key
            self.show_pick(None, item_source(self.region_items[key]), key)
            self.guide.refresh()
        else:
            self.clear_pick()

    def focus_item(self, item, previous):
        if item is None or item.isHidden():
            return
        key = tuple(item.data(Qt.ItemDataRole.UserRole))
        if key in self.hidden_regions:
            self.clear_pick()
            return
        self.show_pick(None, item_source(item), key)

    def highlight_selection(self):
        """Tint only the display copy of the selected vertices, without changing the atlas."""
        from vtkmodules.util.numpy_support import vtk_to_numpy
        side, label = self.selected_key
        scalars = self.region_colors.get(side)
        if scalars is None:
            return
        hemi = next(h for h in self.regions.hemispheres if h.name == side)
        indices = np.flatnonzero(hemi.labels == label)
        rgb = vtk_to_numpy(scalars)
        self.focus_colors = scalars, rgb, indices, rgb[indices].copy()
        self.animate_focus(0.42)
        self.update_dimming()

    def update_dimming(self):
        from vtkmodules.util.numpy_support import vtk_to_numpy
        for scalars, rgb, mask, original in self.dimmed:
            rgb[mask] = original
            scalars.Modified()
        self.dimmed.clear()
        guide_key = self.guide.key if self.selected_key is not None else None
        if guide_key is not None or (self.dim.isChecked() and self.selected_key is not None):
            side, label = guide_key or self.selected_key
            for hemi in self.regions.hemispheres:
                scalars = self.region_colors.get(hemi.name)
                if scalars is None:
                    continue
                rgb = vtk_to_numpy(scalars)
                mask = hemi.labels != label if hemi.name == side else slice(None)
                original = rgb[mask].copy()
                self.dimmed.append((scalars, rgb, mask, original))
                rgb[mask] = original * 0.38
                scalars.Modified()
        self.render()

    def animate_focus(self, amount):
        if self.focus_colors is not None:
            scalars, rgb, indices, original = self.focus_colors
            rgb[indices] = original * (1.0 - amount) + 255 * amount
            scalars.Modified()
            self.render()

    def show_pick(self, point, name, key=None):
        """Synchronize the list and a transient highlight without changing saved state."""
        if key is None and point is not None:
            result = self.nearest_region(point)
            key = result[0] if result else None
        self.clear_pick()
        if key in self.region_items:
            item = self.region_items[key]
            if item.isHidden():
                self.side.setCurrentIndex(0)
                self.region_search.clear()
            with QSignalBlocker(self.region_list):
                self.region_list.setCurrentItem(item)
                self.region_list.scrollToItem(item)
        self.selected_key = key
        self.pick_point = None if point is None else np.asarray(point, dtype=float)
        self.update_selection_actions()
        set_ui(self.region_picked_label, name)
        self.update_pick_caption()
        self.region_picked.emit(name)
        if self.renderer is None:
            return
        if key is not None:
            self.highlight_selection()
            if not self.window().isFullScreen() and self.style().styleHint(QStyle.StyleHint.SH_Widget_Animate):
                self.pulse.start()
        if point is not None:
            self.pick_props.append(self.point_marker(point, 2.5))
        self.render()

    def point_marker(self, point, radius):
        from vtkmodules.vtkFiltersSources import vtkSphereSource
        from vtkmodules.vtkRenderingCore import vtkActor, vtkPolyDataMapper
        sphere = vtkSphereSource()
        sphere.SetCenter(*point)
        sphere.SetRadius(radius)
        mapper = vtkPolyDataMapper()
        mapper.SetInputConnection(sphere.GetOutputPort())
        marker = vtkActor()
        marker.SetMapper(mapper)
        marker.PickableOff()
        marker.UseBoundsOff()
        self.renderer.AddActor(marker)
        return marker

    def clear_pick(self):
        self.pulse.stop()
        if self.focus_colors is not None:
            self.animate_focus(0.0)
            self.focus_colors = None
        self.selected_key = None
        self.confirmed_preview = None
        self.pick_point = None
        self.update_selection_actions()
        if self.dimmed:
            self.update_dimming()
        self.flight.stop()
        self.end_drag()
        if self.renderer is not None:
            for prop in self.pick_props:
                self.renderer.RemoveActor(prop)
            if self.pick_props:
                self.render()
        with QSignalBlocker(self.region_list):
            self.region_list.setCurrentItem(None)
        self.pick_props = []
        self.picked_name.clear()
        set_ui(self.region_picked_label, "Click the cortex to name a region.")

    def shutdown(self):
        self.visibility_timer.stop()
        self.flight.stop()
        self.pulse.stop()
        if self.canvas is not None:
            if hasattr(self, "marker"):
                self.marker.SetEnabled(False)
            self.canvas.Finalize()
