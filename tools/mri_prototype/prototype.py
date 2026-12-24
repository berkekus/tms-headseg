"""Isolated local MRI inspection prototype; reuses the CHARM launcher's workflow."""

from pathlib import Path
from html import escape
import sys
from tempfile import TemporaryDirectory

from localization import LanguageButton, load_language, localize, set_ui, source_text, translate

from PySide6.QtCore import QElapsedTimer, QStandardPaths, QThread, QTimer, Qt, Signal
from PySide6.QtWidgets import (
    QApplication, QDialog, QDialogButtonBox, QFileDialog, QFrame, QHBoxLayout, QLabel, QMenu,
    QMessageBox, QPlainTextEdit, QProgressBar, QPushButton, QScrollArea, QSizePolicy,
    QStackedWidget, QTabWidget, QToolButton, QVBoxLayout, QWidget,
)

# Reuse launcher behavior, including process ownership and packaged-runtime handling.
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "charm_gui"))
from app import Window as LauncherWindow

from viewer import SlicePanel, label_color, display_voxel
from volume import load_volume
from model import load_e1_model, load_model, load_predicted_regions
from mesh_viewer import MeshView, configure_surface_format
from study_inference import StudyInference, PHYSICIAN_MODELS
from inference_runner import validate_model_files, validate_output_folder
from visual_theme import DisplayControls, dismiss_button, notice_icon, style_notice_icon, set_message, ValueSlider, NumberField
from visual_theme import apply_light_theme, compact_action, refresh_style

from headmodel.build_model import build_model
from physician_workspace import PhysicianWorkspace
from bundled_e5 import standard_root, with_standard_model
from workbench_updates import INSTALLED_VERSION, UpdateButton
from workspace_store import STORE_ERRORS, WorkspaceStore


class LoadTask(QThread):
    loaded = Signal(object)
    failed = Signal(str)

    def __init__(self, function, parent):
        super().__init__(parent)
        self.function = function

    def run(self):
        try:
            self.loaded.emit(self.function())
        except Exception as error:
            self.failed.emit(str(error) or type(error).__name__)


class WorkbenchWindow(LauncherWindow):
    ui_text = staticmethod(translate)
    set_label = staticmethod(set_ui)

    def __init__(self, store=None):
        configure_surface_format()
        super().__init__()
        self.cancel_button.clicked.disconnect()
        self.cancel_button.clicked.connect(self.confirm_reconstruction_cancel)
        processing = self.takeCentralWidget()
        for button in processing.findChildren(QPushButton):
            compact_action(button)
        processing.layout().setContentsMargins(16, 12, 16, 12)
        self.start_button.setStyleSheet("")
        self.start_button.setObjectName("primary")
        self.cancel_button.setObjectName("stopAction")
        self.volume = None
        self.task = None
        self.overlay = None
        self.functional_map = None
        self.head_model = None
        self.tissues = {}
        self.export_source = None
        self.inference = None
        self.physician = None
        self.store = store
        self.setWindowTitle("MRI Workbench")
        self.resize(1440, 900)
        self.setMinimumSize(1100, 740)
        root = QWidget()
        root.setObjectName("workbenchRoot")
        layout = QVBoxLayout(root)
        layout.setContentsMargins(24, 20, 24, 20)
        header = QHBoxLayout()
        name = QLabel("MRI Workbench")
        name.setWordWrap(True)
        name.setObjectName("workbenchTitle")
        brand = QVBoxLayout()
        brand.setSpacing(2)
        brand.addWidget(name)
        subtitle = QLabel("View an MRI. Create or open a result. Review it in 3D.")
        subtitle.setWordWrap(True)
        subtitle.setObjectName("subtitle")
        brand.addWidget(subtitle)
        self.header_subtitle = subtitle
        header.addLayout(brand, 1)
        self.language_button = LanguageButton(self)
        header.addWidget(self.language_button)

        def file_menu(title):
            button = QToolButton()
            button.setObjectName("importOptions")
            set_ui(button, title)
            button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
            menu = QMenu(button)
            button.setMenu(menu)
            header.addWidget(button)
            return button, menu

        self.open_files, self.open_menu = file_menu("Open")
        self.export_files, self.export_menu = file_menu("Export")
        self.configure_imports(root)
        layout.addLayout(header)
        # Reserve one stable slot: messages must not move tabs or hide recovery controls.
        self.notifications = QStackedWidget()
        self.notifications.setFixedHeight(88)
        layout.addWidget(self.notifications)
        self.ready_banner = QWidget()
        ready_layout = QVBoxLayout(self.ready_banner)
        ready_layout.setContentsMargins(10, 8, 10, 8)
        ready_layout.setSpacing(4)
        ready_layout.setAlignment(Qt.AlignmentFlag.AlignVCenter)
        self.ready_hint = QLabel("Open an MRI or an existing result to start.")
        self.ready_hint.setWordWrap(True)
        ready_layout.addWidget(self.ready_hint)
        self.notifications.addWidget(self.ready_banner)
        self.error_banner = QWidget()
        self.error_banner.setObjectName("errorBanner")
        error_layout = QHBoxLayout(self.error_banner)
        error_layout.setContentsMargins(12, 5, 12, 5)
        error_layout.setSpacing(12)
        error_copy = QVBoxLayout()
        error_copy.setSpacing(1)
        error_copy.addStretch()
        self.error_title = QLabel()
        self.error_title.setObjectName("errorTitle")
        self.error_title.setTextFormat(Qt.TextFormat.PlainText)
        self.error_title.setWordWrap(True)
        error_copy.addWidget(self.error_title)
        self.error_detail = ""
        self.error_details_button = QPushButton("Details…")
        self.error_details_button.clicked.connect(self.show_error_details)
        self.error_details_button.hide()
        self.dismiss_error_button = dismiss_button()
        self.dismiss_error_button.clicked.connect(self.clear_task_error)
        self.error_message = QLabel()
        self.error_message.setTextFormat(Qt.TextFormat.PlainText)
        self.error_message.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.error_message.setWordWrap(True)
        self.error_message.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.error_recovery = QLabel()
        self.error_recovery.setTextFormat(Qt.TextFormat.PlainText)
        self.error_recovery.setWordWrap(True)
        error_copy.addWidget(self.error_message)
        error_copy.addWidget(self.error_recovery)
        error_copy.addStretch()
        error_layout.addWidget(notice_icon("error"))
        error_layout.addLayout(error_copy, 1)
        error_layout.addWidget(self.error_details_button)
        error_layout.addWidget(self.dismiss_error_button)
        self.notifications.addWidget(self.error_banner)
        self.activity_banner = QWidget()
        self.activity_banner.setObjectName("activityBanner")
        activity_layout = QHBoxLayout(self.activity_banner)
        self.activity_label = QLabel()
        self.activity_label.setTextFormat(Qt.TextFormat.PlainText)
        self.activity_label.setWordWrap(True)
        activity_layout.addWidget(self.activity_label, 1)
        self.activity_progress = QProgressBar()
        self.activity_progress.setRange(0, 0)
        self.activity_progress.setTextVisible(False)
        self.activity_progress.setFixedWidth(120)
        self.activity_progress.setAccessibleName("Background operation in progress; completion percentage unknown")
        activity_layout.addWidget(self.activity_progress)
        self.notifications.addWidget(self.activity_banner)
        self.result_banner = QWidget()
        self.result_banner.setObjectName("resultBanner")
        result_layout = QHBoxLayout(self.result_banner)
        result_layout.setContentsMargins(12, 5, 12, 5)
        result_layout.setSpacing(12)
        self.result_title = QLabel()
        self.result_title.setObjectName("cardTitle")
        self.result_title.setTextFormat(Qt.TextFormat.PlainText)
        self.result_icon = notice_icon("success")
        result_layout.addWidget(self.result_icon)
        result_copy = QVBoxLayout()
        result_copy.setSpacing(1)
        result_copy.addStretch()
        result_copy.addWidget(self.result_title)
        result_layout.addLayout(result_copy, 1)
        self.dismiss_result_button = dismiss_button()
        self.dismiss_result_button.clicked.connect(lambda: self.notifications.setCurrentWidget(self.ready_banner))
        self.result_message = QLabel()
        self.result_message.setWordWrap(True)
        self.result_message.setTextFormat(Qt.TextFormat.PlainText)
        self.result_message.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        result_copy.addWidget(self.result_message)
        result_copy.addStretch()
        result_layout.addWidget(self.dismiss_result_button)
        self.notifications.addWidget(self.result_banner)
        self.notifications.setCurrentWidget(self.ready_banner)
        self.activity_clock = QElapsedTimer()
        self.activity_timer = QTimer(self)
        self.activity_timer.setInterval(1000)
        self.activity_timer.timeout.connect(self.refresh_activity)
        self.tabs = QTabWidget()
        layout.addWidget(self.tabs)
        self.setCentralWidget(root)

        inspection = QWidget()
        row = QHBoxLayout(inspection)
        row.setContentsMargins(0, 16, 0, 0)
        sidebar = QWidget()
        sidebar.setFixedWidth(265)
        controls = QVBoxLayout(sidebar)
        controls.setContentsMargins(0, 0, 18, 0)
        sidebar_column = QWidget()
        self.sidebar_column = sidebar_column
        sidebar_column.setFixedWidth(285)
        sidebar_layout = QVBoxLayout(sidebar_column)
        sidebar_layout.setContentsMargins(0, 0, 0, 0)
        self.export_button = self.export_menu.addAction("Head model...", self.choose_export)
        self.source = QLabel("Open a 3D NIfTI scan to inspect its anatomy before processing.")
        self.source.setWordWrap(True)
        self.source.setTextFormat(Qt.TextFormat.PlainText)
        self.source.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        controls.addWidget(self.source)
        self.metadata = QLabel("")
        self.metadata.setWordWrap(True)
        controls.addWidget(self.metadata)
        self.add_map_controls(controls)
        controls.addSpacing(14)
        self.level = NumberField()
        self.level.setRange(-1e12, 1e12)
        self.width = NumberField()
        self.width.setRange(.001, 1e12)
        self.width.setDecimals(3)
        controls.addWidget(QLabel("Brightness"))
        controls.addWidget(self.level)
        self.level.setAccessibleName("Window level")
        self.level.setToolTip("MRI window level: changes display brightness without changing the file.")
        controls.addWidget(QLabel("Contrast range"))
        controls.addWidget(self.width)
        self.width.setAccessibleName("Window width")
        self.width.setToolTip("MRI window width: a narrower range increases display contrast. The file stays unchanged.")
        self.auto_button = QPushButton("Auto contrast")
        self.auto_button.clicked.connect(self.auto_contrast)
        controls.addWidget(self.auto_button)
        controls.addSpacing(14)
        self.add_label_controls(controls)
        self.overlay_title = QLabel("Overlay opacity")
        self.overlay_title.setObjectName("subtitle")
        self.overlay_title.setWordWrap(True)
        controls.addWidget(self.overlay_title)
        self.opacity = ValueSlider(Qt.Orientation.Horizontal)
        self.opacity.setRange(0, 100)
        self.opacity.setValue(40)
        self.opacity.setAccessibleName("Tissue overlay opacity")
        controls.addWidget(self.opacity)
        self.legend = QLabel("No tissue overlay loaded.")
        self.legend.setWordWrap(True)
        legend_scroll = QScrollArea()
        legend_scroll.setWidgetResizable(True)
        legend_scroll.setWidget(self.legend)
        legend_scroll.setMinimumHeight(75)
        controls.addWidget(legend_scroll, 1)
        self.inspection_sidebar = QScrollArea()
        self.inspection_sidebar.setWidgetResizable(True)
        self.inspection_sidebar.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.inspection_sidebar.setFixedWidth(285)
        self.inspection_sidebar.setWidget(sidebar)
        sidebar_layout.addWidget(self.inspection_sidebar, 1)
        row.addWidget(sidebar_column)
        self.preview_stack = QStackedWidget()
        self.add_home()
        self.slice_container = QWidget()
        views = QHBoxLayout(self.slice_container)
        views.setContentsMargins(0, 0, 0, 0)
        views.setSpacing(10)
        self.panels = [SlicePanel("Axial", 2, ("L", "R", "A", "P")),
                       SlicePanel("Coronal", 1, ("L", "R", "S", "I")),
                       SlicePanel("Sagittal", 0, ("P", "A", "S", "I"))]
        for panel in self.panels:
            views.addWidget(panel, 1)
        self.preview_stack.addWidget(self.slice_container)
        row.addWidget(self.preview_stack, 1)
        inspection_scroll = QScrollArea()
        inspection_scroll.setWidgetResizable(True)
        inspection_scroll.setWidget(inspection)
        self.tabs.addTab(inspection_scroll, "MRI images")
        self.add_processing(processing)
        self.mesh_view = MeshView()
        self.demo_export = self.export_menu.addAction("Anatomy review (JSON)...", self.export_demo)
        self.demo_pdf = self.export_menu.addAction("Anatomy report (PDF)...", lambda: self.export_demo(pdf=True))
        self.mesh_view.demo_changed.connect(self.update_demo_export)
        self.mesh_view.open_review.connect(self.import_review)
        self.mesh_view.save_point_requested.connect(self.save_point)
        self.mesh_view.locate_requested.connect(self.locate_review)
        self.mesh_view.mri_button.clicked.connect(self.show_review_slices)
        self.mesh_view.detail_requested.connect(self.change_surface_detail)
        self.mesh_view.regions_requested.connect(self.change_regions)
        self.tabs.addTab(self.mesh_view, "3D view")
        self.add_inference()
        self.tabs.tabBar().setDrawBase(False)
        self.inference.busy_changed.connect(self.update_controls)
        self.inference.notice.connect(self.show_notice)
        self.inference.completed.connect(self.inference_completed)
        self.tabs.currentChanged.connect(self.tab_changed)
        set_ui(self.model_button, "Open 3D mesh in Gmsh")
        self.feedback = QLabel()
        self.feedback.setObjectName("footerMessage")
        self.feedback.setFixedHeight(20)
        policy = QSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        policy.setRetainSizeWhenHidden(True)
        self.feedback.setSizePolicy(policy)
        self.notifications.currentChanged.connect(self.update_feedback_visibility)
        self.feedback.setToolTip("Additional workflow details; select Details in the notification for the full error.")
        self.feedback.setTextFormat(Qt.TextFormat.PlainText)
        layout.addWidget(self.feedback)
        for control in (self.level, self.width):
            control.valueChanged.connect(self.refresh_slices)
        self.opacity.valueChanged.connect(self.refresh_slices)
        for panel in self.panels:
            panel.slider.valueChanged.connect(lambda index, axis=panel.axis: self.mesh_view.move_plane(axis, index))
        self.update_controls()
        self.display = DisplayControls(self, header)
        if store is not None:
            self.configure_workspace(header, layout)
        self.source.setProperty("literalText", True)
        localize(self)

    def configure_imports(self, root):
        pass

    def add_map_controls(self, controls):
        pass

    def add_label_controls(self, controls):
        pass

    def add_home(self):
        pass

    def add_processing(self, processing):
        # Keep the single-study CHARM controls alive for reconstruction.
        processing.setParent(self)
        processing.hide()

    def set_map_display(self, panel):
        pass

    def settings_menu(self, header):
        settings_button = QToolButton()
        set_ui(settings_button, "Settings")
        settings_button.setObjectName("importOptions")
        settings_button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        menu = QMenu(settings_button)
        menu.setObjectName("settingsMenu")
        menu.setFont(settings_button.font())
        settings_button.setMenu(menu)
        header.addWidget(settings_button)
        return menu

    def validate_physician_setup(self, setup):
        experiment = setup.get("experiment")
        if experiment in ("E3", "E4"):
            raise ValueError(f"{experiment} is Technical Team only. Keep E1, E2 or E5 for Physician workspace.")
        models = setup.get("models")
        if experiment not in PHYSICIAN_MODELS or not isinstance(models, dict):
            raise ValueError("Choose a segmentation model version.")
        runtime, weights = setup.get("python"), models.get(experiment)
        if not isinstance(runtime, str) or not runtime.strip() or not isinstance(weights, str) or not weights.strip():
            raise ValueError("Choose Inference Python and a Trained model folder in Model setup.")
        model = Path(weights).expanduser()
        validate_model_files(Path(runtime).expanduser(), model, experiment)
        output = Path(setup["output"]).expanduser() if setup.get("output") else self.store.directory
        validate_output_folder(output, model)

    def show_fitted(self):
        """Use Qt's logical desktop bounds, including display scaling and taskbars."""
        screen = self.screen() or QApplication.primaryScreen()
        if screen is not None:
            available = screen.availableGeometry()
            self.setMinimumSize(min(900, available.width()), min(560, available.height()))
            self.resize(min(1440, available.width()), min(900, available.height()))
        self.showMaximized()

    @property
    def busy(self):
        return (self.task is not None or self.timer.isActive()
                or (self.inference is not None and self.inference.busy))

    @property
    def processing_blocked(self):
        return False

    def update_controls(self):
        busy = self.busy
        set_ui(self.ready_hint, "Open an MRI or an existing result to start." if self.volume is None else
                                "Check the model against the MRI slices." if self.head_model is not None else
                                "Review the slices before building a 3D view.")
        self.sidebar_column.setVisible(self.volume is not None)
        self.mesh_view.set_detail_available(not busy and not self.processing_blocked)
        self.start_button.setEnabled(not busy and not self.processing_blocked)
        for control in (self.level, self.width, self.auto_button):
            control.setEnabled(self.volume is not None)
        self.opacity.setEnabled(self.overlay is not None)
        set_ui(self.overlay_title, "Overlay opacity" if self.overlay is not None else "Opacity · open a tissue overlay first")
        self.export_button.setEnabled(self.export_source is not None and not busy)
        self.open_files.setEnabled(not busy)
        self.update_demo_export()
        if self.inference is not None:
            self.inference.set_available(self.task is None and not self.timer.isActive()
                                         and not self.processing_blocked)
        if self.physician is not None:
            self.physician.refresh()
        if self.closing and not busy:
            QTimer.singleShot(0, self.close)

    def change_surface_detail(self, step, smoothing=None):
        if self.busy or self.head_model is None or self.head_model.kind != "e1":
            return
        current = self.head_model
        if smoothing is None:
            smoothing = current.surface_smoothing
        if step == current.surface_step and smoothing == current.surface_smoothing:
            return
        set_ui(self.feedback, "Rebuilding display surfaces from the saved segmentation…")
        with_regions = self.mesh_view.regions is not None and current.regions_source is not None

        def rebuild():
            model = load_e1_model(current.volume.path, current.labels[0], assume_mm=current.units_assumed,
                                  surface_step=step, surface_smoothing=smoothing)
            return model, load_predicted_regions(model) if with_regions else None

        def loaded(data):
            model, regions = data
            previous = self.mesh_view.view_state() if regions is not None else None
            self.head_model = model
            self.mesh_view.replace_model(model)
            if previous is not None:
                self.mesh_view.restore_view(previous, regions)
            detail = "Auto" if step is None else f"{step} voxel" + ("s" if step != 1 else "")
            set_ui(self.feedback, f"Preview updated · {detail} · smoothing {smoothing:.2f}. Saved labels unchanged.")
        self.run_task(rebuild, loaded,
                      error_title="Surface detail could not be updated",
                      recovery="The previous preview is still open. Try a coarser voxel step or less smoothing, then apply again.",
                      activity="Updating 3D surface detail and smoothing")

    def change_regions(self, atlas):
        """Color charm's cortex with an atlas, or an E4/E5 result's predicted regions, computed in the background;
        an empty atlas removes it."""
        model = self.head_model
        view = self.mesh_view
        if self.busy:
            view.sync_atlas()
            return
        if not atlas or model is None:
            view.switch_regions(None)
            set_ui(self.feedback, "Atlas off. Use Tissues to change the visible layers.")
            self.notifications.setCurrentWidget(self.ready_banner)
            return
        predicted = model.kind == "e1" and model.regions_source is not None and atlas == view.predicted_atlas
        if not predicted and model.kind != "simnibs":
            view.sync_atlas()
            return

        def load():
            from mesh_viewer import prepare_atlas, regions_module
            regions = (load_predicted_regions(model) if predicted else
                       regions_module().subject_regions(model.directory, atlas))
            return prepare_atlas(regions)

        def loaded(prepared):
            view.switch_regions(*prepared)
            view.guide.atlas_loaded()
            source = f"{atlas} prediction" if predicted else atlas
            set_ui(self.feedback, f"{source} · {len(view.region_items)} regions. Select a name or click the brain.")

        def failed(_):
            view.guide.loading = False
            view.sync_atlas()
            set_ui(view.region_hint, "Could not load this atlas. Choose another or try again.")

        set_ui(view.region_hint, f"Loading {atlas}...")
        self.run_task(load, loaded, on_error=failed, inline=True, error_title="Could not show brain regions",
                      recovery=("Check the predicted region files and retry." if predicted else
                                "Check the model’s cortical surfaces and atlas files."),
                      activity="Loading brain regions")

    def clear_model(self):
        self.head_model = None
        self.tissues = {}
        self.mesh_view.clear()
        self.update_controls()

    def load_head_model(self, directory):
        if self.busy:
            return
        self.clear_model()
        self.volume = None
        self.clear_overlay()
        for panel in self.panels:
            panel.set_volume(None)
        self.metadata.clear()
        self.source.setText(Path(directory).name)
        set_ui(self.feedback, "Opening model MRI, tissue labels and mesh surfaces…")
        self.tabs.setCurrentIndex(0)
        self.run_task(lambda: load_model(directory), self.model_loaded, activity="Opening head model")

    def model_loaded(self, model):
        self.head_model = model
        self.tissues = model.tissues
        self.t1.setText(str(model.volume.path))
        self.t2.clear()
        self.mri_loaded(model.volume)
        self.labels_loaded(model.labels)
        self.mesh_view.set_model(model)
        self.export_source = model.export_source
        if model.kind == "e1":
            if model.units_assumed:
                set_ui(self.metadata, source_text(self.metadata) + "\nMRI/prediction units assumed mm · physical scale unverified")
            export = "" if model.export_source else "Export needs MRI and prediction units stated in their headers. "
            set_ui(self.feedback, "Segmentation ready. Check the result against the MRI. " + export + ("Scale unverified · assumed mm." if model.units_assumed else ""))
        else:
            set_ui(self.feedback, " ".join(("Model ready. Check that the surfaces match the MRI.", *model.notes)))

    def locate_review(self, position):
        voxel = display_voxel(self.volume, position)
        button = self.mesh_view.mri_button
        button.setEnabled(voxel is not None)
        set_ui(button, "Show MRI" if voxel is not None else "Outside MRI")
        for panel in self.panels:
            panel.locate(voxel)

    def show_review_slices(self):
        self.locate_review(self.mesh_view.active_position)
        if self.mesh_view.mri_button.isEnabled():
            self.tabs.setCurrentIndex(0)

    def import_review(self):
        from review_geometry import read_entries
        if self.busy or self.mesh_view.regions is None:
            return
        path, _ = QFileDialog.getOpenFileName(self, translate("Open anatomy review"), "", translate("JSON (*.json)"))
        if not path:
            return
        try:
            entries = read_entries(path, self.mesh_view)
        except (OSError, ValueError, RecursionError) as error:
            self.show_notice("error", "Review could not be opened", str(error))
            return
        self.mesh_view.import_entries(entries)
        self.show_notice("success", "Review opened", f"{len(entries)} entries. Review tools > Undo restores your previous entries.")

    def update_demo_export(self):
        self.demo_export.setEnabled(self.mesh_view.demo_selection is not None and not self.busy)
        self.demo_pdf.setEnabled(self.demo_export.isEnabled())
        self.export_files.setEnabled(not self.busy and (self.demo_export.isEnabled() or self.export_source is not None))
        set_ui(self.export_files, "Export a head model or confirmed demo selection." if self.export_files.isEnabled()
                                     else "Build an exportable model or add an anatomy review entry first.", "toolTip")

    def save_point(self):
        view = self.mesh_view
        if self.busy or view.demo_selection is None:
            return
        if self.physician is not None:
            saved = self.physician.save_view()
        else:
            saved = self.export_demo(single=True)
        if saved:
            view.end_note_edit()
            set_ui(view.save_point_button, "Point saved")

    def export_demo(self, pdf=False, *, single=False):
        from region_review import write_review
        if self.busy or not self.mesh_view.demo_entries:
            return
        suffix = "pdf" if pdf else "json"
        title, filename = ("Save point", "anatomy-point") if single else ("Save anatomy review", "anatomy-review")
        path, _ = QFileDialog.getSaveFileName(self, translate(title), f"{filename}.{suffix}",
                                               translate(f"{suffix.upper()} (*.{suffix})"))
        if not path:
            return
        try:
            canvas = self.mesh_view.canvas
            snapshot = (canvas.grabFramebuffer() if pdf and canvas is not None and canvas.isVisible()
                        and self.mesh_view.demo_toggle.isChecked() else None)
            entries = [self.mesh_view.demo_selection] if single else self.mesh_view.demo_entries
            write_review(path, entries, pdf, snapshot)
        except (OSError, ValueError) as error:
            self.show_notice("error", "Review could not be saved", str(error))
        else:
            self.show_notice("success", "Point saved" if single else "Review saved", Path(path).name)
            return True

    def choose_export(self):
        path, _ = QFileDialog.getSaveFileName(self, translate("Name a new folder for the exported model"), str(Path.home() / "head_model"))
        if path:
            self.export_model(path)

    def export_model(self, out, *, callback=None):
        if self.busy or self.export_source is None:
            return
        t1, labels, scheme = self.export_source
        set_ui(self.feedback, "Cleaning labels, building head and brain surfaces, and verifying the export…")

        def build():
            build_model(t1, labels, out, label_scheme=scheme)
            return load_model(out)

        self.run_task(build, callback or self.export_finished, "Could not export: ",
                      error_title="Model could not be exported",
                      recovery="Check the error details and choose a new output folder outside Git before retrying.",
                      activity="Exporting and verifying head model")

    def export_finished(self, model):
        self.clear_model()
        self.clear_overlay()
        self.model_loaded(model)

    def tab_changed(self, index):
        if self.tabs.widget(index) is self.mesh_view:
            self.mesh_view.ensure_renderer()
        if self.physician is not None:
            self.physician.refresh()

    def clear_task_error(self):
        self.notifications.setCurrentWidget(self.ready_banner)
        self.error_title.clear()
        self.error_message.clear()
        self.error_recovery.clear()
        self.error_detail = ""
        self.error_details_button.hide()
        if self.volume is None:
            for panel in self.panels:
                panel.canvas.set_empty_message("Open a T1 MRI to inspect slices")

    def show_error_details(self):
        if not self.error_detail:
            return
        dialog = QDialog(self)
        dialog.setObjectName("workspaceDialog")
        dialog.setWindowTitle(self.error_title.text())
        dialog.resize(640, 330)
        layout = QVBoxLayout(dialog)
        details = QPlainTextEdit(translate(self.error_detail))
        details.setReadOnly(True)
        layout.addWidget(details, 1)
        controls = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        controls.rejected.connect(dialog.reject)
        layout.addWidget(controls)
        localize(dialog)
        dialog.exec()
        dialog.deleteLater()

    def update_feedback_visibility(self):
        # Avoid repeating the same message in the banner and footer.
        self.feedback.setVisible(self.notifications.currentWidget() is self.ready_banner
                                 and (self.physician is None or self.volume is not None))

    def show_notice(self, level, title, message, *, recovery=""):
        if level == "error":
            first_line = message.strip().partition("\n")[0].strip()
            summary = first_line
            if first_line.startswith("Cannot read NIfTI volume:"):
                if "empty" in first_line.lower():
                    summary = "This file is empty."
                elif "no such file" in first_line.lower() or "file not found" in first_line.lower():
                    summary = "The file may have moved or cannot be accessed."
                else:
                    summary = "The file could not be read as a 3D MRI."
            elif first_line.startswith("Model folder needs"):
                summary = "Select the whole head model folder with its MRI and tissue labels."
            elif first_line.startswith("Image needs a coded"):
                summary = "The image header does not specify its orientation."
            elif len(first_line) > 128:
                summary = first_line[:125].rsplit(" ", 1)[0] + "…"
            set_ui(self.error_title, title)
            set_ui(self.error_message, summary)
            if summary == recovery:
                recovery = ""
            set_ui(self.error_recovery, recovery)
            self.error_recovery.setVisible(bool(recovery))
            self.error_detail = message if summary != message.strip() else ""
            self.error_details_button.setVisible(bool(self.error_detail))
            self.notifications.setCurrentWidget(self.error_banner)
            message = summary
        else:
            style_notice_icon(self.result_icon, level)
            self.result_banner.setProperty("level", level)
            self.result_banner.style().unpolish(self.result_banner)
            self.result_banner.style().polish(self.result_banner)
            for label in (self.result_title, self.result_message):
                refresh_style(label)
            set_ui(self.result_title, title)
            self.result_title.setVisible(True)
            set_ui(self.result_message, message if len(message) <= 160 else message[:157].rsplit(" ", 1)[0] + "…")
            set_ui(self.result_message, message, "toolTip")
            self.notifications.setCurrentWidget(self.result_banner)
        self.notifications.show()
        if hasattr(self, "feedback") and self.task is None:
            set_ui(self.feedback, message if title == "Ready" else title + " · " + message)

    def refresh_activity(self):
        seconds = self.activity_clock.elapsed() // 1000
        set_ui(self.activity_label, f"{self.activity_name} · {seconds // 60:02d}:{seconds % 60:02d} elapsed")

    def run_task(self, function, callback, failure="Could not load: ", on_error=None,
                 error_title="Unable to open the selected input",
                 recovery="Check the selected file or folder, then try again.",
                 activity="Preparing preview", inline=False):
        if self.busy:
            return
        self.feedback.setProperty("notice", None)
        refresh_style(self.feedback)
        self.clear_task_error()
        self.activity_name = activity
        self.activity_clock.start()
        self.refresh_activity()
        # The atlas panel has its own progress text. Keep the GL viewport at a
        # constant size instead of inserting and removing the activity banner.
        if not inline:
            self.notifications.setCurrentWidget(self.activity_banner)
            self.activity_timer.start()
        if self.volume is None:
            for panel in self.panels:
                panel.canvas.set_empty_message("Preparing preview…\nSlices appear when loading completes.")
        self.task = LoadTask(function, self)
        def loaded(value):
            try:
                callback(value)
            except Exception as error:
                failed("Preview could not be displayed: " + (str(error) or type(error).__name__))
                return
            if inline or (self.physician is not None and self.tabs.currentWidget() is self.mesh_view):
                set_message(self.feedback, "success", self.feedback.text())
                self.notifications.setCurrentWidget(self.ready_banner)
            else:
                self.show_notice("success", "Ready", self.feedback.text())
        self.task.loaded.connect(loaded)
        def failed(error):
            set_ui(self.feedback, failure + error)
            self.show_notice("error", error_title, error, recovery=recovery)
            if self.volume is None:
                for panel in self.panels:
                    panel.canvas.set_empty_message("No MRI preview\nCheck the error above, then choose a valid T1 MRI.")
            if on_error is not None:
                on_error(error)
        self.task.failed.connect(failed)
        self.task.finished.connect(self.task_finished)
        self.update_controls()
        self.task.start()

    def task_finished(self):
        task, self.task = self.task, None
        self.activity_timer.stop()
        if self.notifications.currentWidget() is self.activity_banner:
            self.notifications.setCurrentWidget(self.ready_banner)
        self.activity_label.clear()
        task.deleteLater()
        self.update_controls()

    def load_mri(self, path):
        if not path or self.busy:
            return
        self.t1.setText(str(Path(path).expanduser().resolve()))
        self.clear_model()
        self.volume = None
        self.clear_overlay()
        for panel in self.panels:
            panel.set_volume(None)
        self.metadata.clear()
        self.source.setText(Path(path).name)
        set_ui(self.feedback, "Loading MRI and preparing world-aligned slices…")
        self.tabs.setCurrentIndex(0)
        self.run_task(lambda: load_volume(path), self.mri_loaded,
                      error_title="MRI could not be opened",
                      recovery="Use Open MRI to choose a 3D .nii or .nii.gz file.",
                      activity="Opening T1 MRI and preparing slices")

    def mri_loaded(self, volume):
        self.functional_map = None
        self.volume = volume
        self.source.setText(volume.path.name)
        self.source.setToolTip(str(volume.path))
        spacing = " × ".join(f"{value:.2f}" for value in volume.source_spacing)
        set_ui(self.metadata, f"Source: {' × '.join(map(str, volume.source_shape))} voxels\n"
                              f"Spacing: {spacing} mm\nSource axes: {volume.source_orientation}\nDisplay: RAS, world-aligned")
        if volume.units_assumed:
            set_ui(self.metadata, source_text(self.metadata) + "\nMRI units assumed mm")
        for panel in self.panels:
            panel.set_volume(volume)
        self.auto_contrast()
        set_ui(self.feedback, "MRI loaded. Drag the sliders to review the slices.")

    def auto_contrast(self):
        if self.volume is not None:
            self.level.setValue(self.volume.window[0])
            self.width.setValue(self.volume.window[1])
            self.refresh_slices()

    def refresh_slices(self):
        for panel in self.panels:
            panel.level, panel.width = self.level.value(), self.width.value()
            panel.opacity = self.opacity.value() / 100
            self.set_map_display(panel)
            panel.refresh()
        self.mesh_view.indices = [next(panel.slider.value() for panel in self.panels if panel.axis == axis) for axis in range(3)]
        self.mesh_view.level, self.mesh_view.width = self.level.value(), self.width.value()
        self.mesh_view.update_planes()

    def labels_loaded(self, result):
        path, self.overlay, ids = result
        self.export_source = (self.volume.path, path, "project")
        entries = []
        for label in ids:
            name, color = self.tissues.get(int(label), (f"Label {label}", label_color(label)))
            entries.append(f'<span style="color:rgb{color}">■</span> {escape(name)} ({label})')
        set_ui(self.legend, "<b>Tissues</b><br>" + "<br>".join(entries))
        for panel in self.panels:
            panel.labels = self.overlay
            panel.colors = {label: tissue[1] for label, tissue in self.tissues.items()}
        self.refresh_slices()
        self.tabs.setCurrentIndex(0)
        set_ui(self.feedback, f"{path.name} · header-aligned overlay. Confirm same subject and inspect anatomy; this is not automatic QC.")

    def clear_overlay(self):
        self.overlay = None
        self.export_source = None
        set_ui(self.legend, "No tissue overlay loaded.")
        for panel in self.panels:
            panel.labels = None
            panel.refresh()
        self.update_controls()

    def start_job(self):
        if self.busy or self.processing_blocked:
            return
        selected = Path(self.t1.text()).expanduser().resolve()
        source = self.volume.path if self.volume is not None else None
        if self.physician is not None:
            source = self.physician.source_path
        if source != selected:
            set_ui(self.feedback, "Load and inspect the selected T1 MRI before starting CHARM.")
            self.show_notice("error", "MRI inspection required", self.feedback.text())
            self.tabs.setCurrentIndex(0)
            return
        super().start_job()
        if self.timer.isActive() and self.physician is None:
            self.show_notice("info", "CHARM reconstruction started", "Follow live output in Reference tools. Review the result before use.")
        self.update_controls()

    def tick(self):
        was_running = self.timer.isActive()
        super().tick()
        if was_running and not self.timer.isActive():
            self.update_controls()
            if self.runner.cancelled:
                self.show_notice("warning", "Reconstruction cancelled", source_text(self.status))
            elif not self.runner.complete or self.run_error:
                self.show_notice("error", "Reconstruction did not complete", source_text(self.status))
            if self.runner.complete and not self.run_error and not self.closing:
                if self.physician is not None:
                    self.physician.reconstruction_completed(self.runner.job.model_dir)
                else:
                    self.load_head_model(self.runner.job.model_dir)

    def confirm_reconstruction_cancel(self):
        if not self.timer.isActive():
            return
        answer = QMessageBox.question(self, translate("Stop active reconstruction?"),
            translate("Stop CHARM and its child processes? Partial output and logs will remain."),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No)
        if answer == QMessageBox.StandardButton.Yes and self.timer.isActive():
            self.cancel_job()

    def closeEvent(self, event):
        if self.task is not None:
            set_ui(self.feedback, "Image loading is finishing. Close again once it completes.")
            event.ignore()
            return
        if self.inference.busy:
            answer = QMessageBox.question(self, translate("Stop segmentation inference?"),
                translate("Closing will stop inference and its child workers. Partial files and logs will remain."),
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No)
            if answer == QMessageBox.StandardButton.Yes:
                self.closing = True
                if self.inference.busy:
                    self.inference.cancel()
                elif not self.busy:
                    QTimer.singleShot(0, self.close)
            event.ignore()
            return
        if not self.busy and self.physician is not None and not self.physician.confirm_leave():
            self.closing = False
            event.ignore()
            return
        super().closeEvent(event)
        if event.isAccepted() and hasattr(self, "updates") and not self.updates.before_close():
            event.ignore()
            return
        if event.isAccepted():
            if self.inference.runner is not None:
                self.inference.runner.close()
            self.mesh_view.shutdown()
            if self.physician is not None:
                self.physician.progress_timer.stop()


class Window(WorkbenchWindow):
    """Study viewer used by both the source launcher and installers."""

    def __init__(self, store):
        super().__init__(store)

    def add_inference(self):
        root = standard_root()
        if root:
            self.setup = with_standard_model(None, root)
        else:
            self.setup = self.store.setup() or self.local_physician_setup()
        self.inference = StudyInference(self, self.setup or {})

    def configure_workspace(self, header, layout):
        if self.setup:
            for key, field in (("charm", self.charm), ("charm_output", self.output)):
                if key in self.setup:
                    field.setText(self.setup[key])
        self.notifications.setFixedHeight(80)
        self.physician = PhysicianWorkspace(self, self.store, self.setup, header, layout)
        if INSTALLED_VERSION and "--smoke-test" not in sys.argv:
            menu = self.settings_menu(header)
            self.updates = UpdateButton(self, menu, INSTALLED_VERSION)
            header.insertWidget(header.count() - 1, self.updates)

    def inference_completed(self, job):
        if not self.closing:
            self.physician.inference_completed(job)

    def local_physician_setup(self):
        local = StudyInference.read_local_defaults() or {}
        keys = ("experiment", "models", "python", "output", "device", "tta")
        setup = {key: local[key] for key in keys if key in local}
        try:
            self.validate_physician_setup(setup)
        except (OSError, TypeError, ValueError):
            return None
        return setup


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("MRI Workbench")
    app.setOrganizationName("TMS HeadSeg")
    if INSTALLED_VERSION:
        app.setApplicationVersion(INSTALLED_VERSION)
    load_language()
    apply_light_theme(app)
    if "--smoke-test" in sys.argv:
        with TemporaryDirectory(prefix="workbench-smoke-") as directory:
            window = Window(WorkspaceStore(directory))
            window.show_fitted()
            QTimer.singleShot(2600, window.close)
            code = app.exec()
        sys.exit(code)
    try:
        store = WorkspaceStore(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppLocalDataLocation))
        window = Window(store)
    except STORE_ERRORS as error:
        QMessageBox.critical(None, translate("Workspace unavailable"), translate(str(error)))
        sys.exit(1)
    window.show_fitted()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
