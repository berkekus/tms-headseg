"""Isolated local MRI inspection prototype; reuses the CHARM launcher's workflow."""

from pathlib import Path
from html import escape
import sys
from tempfile import TemporaryDirectory

from PySide6.QtCore import QElapsedTimer, QObject, QStandardPaths, QThread, QTimer, Qt, Signal
from PySide6.QtGui import QAction, QActionGroup
from PySide6.QtWidgets import (
    QApplication, QDialog, QDialogButtonBox, QFileDialog, QFrame, QHBoxLayout, QLabel, QMenu,
    QMessageBox, QPlainTextEdit, QProgressBar, QPushButton, QScrollArea, QSizePolicy,
    QStackedWidget, QTabWidget, QToolButton, QVBoxLayout, QWidget,
)

# Reuse launcher behavior, including process ownership and packaged-runtime handling.
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "charm_gui"))
from app import Window as LauncherWindow

from viewer import SlicePanel, label_color, display_voxel
from volume import load_functional_map, load_labels, load_volume
from model import load_e1_model, load_model, load_predicted_regions
from mesh_viewer import MeshView, configure_surface_format
from inference_panel import InferencePanel, PHYSICIAN_MODELS
from inference_runner import validate_model_files, validate_output_folder
from batch_panel import BatchPanel
from visual_theme import DisplayControls, dismiss_button, notice_icon, style_notice_icon, set_message, ValueSlider, NumberField, RowCheckBox
from visual_theme import apply_light_theme, center_page_content, centered_page, compact_action, refresh_style

from headmodel.build_model import build_model
from physician_workspace import PhysicianWorkspace
from workspace_login import SignIn, show_account_form, STORE_ERRORS
from bundled_e5 import standard_root, with_standard_model
from workbench_updates import INSTALLED_VERSION, UpdateButton
from workspace_store import ROLES, WorkspaceStore
import remembered_session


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


class Window(LauncherWindow):
    session_closed = Signal(bool)

    def __init__(self, store=None, account=None):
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
        self.batch = None
        self.physician = None
        self.store, self.account = store, account
        self.switching_account = False
        self.next_workspace = "choose"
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
        def file_menu(title):
            button = QToolButton()
            button.setObjectName("importOptions")
            button.setText(title)
            button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
            menu = QMenu(button)
            button.setMenu(menu)
            header.addWidget(button)
            return button, menu

        self.open_files, self.open_menu = file_menu("Open")
        self.export_files, self.export_menu = file_menu("Export")
        self.open_button = self.open_menu.addAction("MRI...", self.choose_mri)
        self.open_model_button = self.open_menu.addAction("Head model folder...", self.choose_model)
        self.open_e1_button = self.open_menu.addAction("Saved segmentation...", self.choose_e1_prediction)
        self.open_e1_button.setToolTip("Choose an MRI and its saved segmentation.")
        self.e1_assume_mm = RowCheckBox("E1: assume mm")
        self.e1_assume_mm.setToolTip("Explicitly treat unknown MRI/prediction units as millimetres for this E1 display only. Original files stay unchanged; physical scale remains unverified.")
        self.e1_assume_mm.setParent(root)
        self.e1_assume_mm.hide()
        self.import_options_button = self.open_files
        menu = self.import_menu = self.open_menu.addMenu("Segmentation units")
        menu.setToolTipsVisible(True)
        choices = QActionGroup(menu)
        choices.setExclusive(True)
        self.standard_import_action = QAction("Standard — use MRI file units", choices)
        self.assume_import_action = QAction("Assume mm — older E1 files (scale unverified)", choices)
        for action in (self.standard_import_action, self.assume_import_action):
            action.setCheckable(True)
            menu.addAction(action)
        self.standard_import_action.triggered.connect(lambda: self.e1_assume_mm.setChecked(False))
        self.assume_import_action.triggered.connect(lambda: self.e1_assume_mm.setChecked(True))
        self.assume_import_action.setToolTip(self.e1_assume_mm.toolTip())
        self.e1_assume_mm.toggled.connect(self.refresh_import_options)
        menu.aboutToShow.connect(lambda: self.import_menu_state(True))
        menu.aboutToHide.connect(lambda: self.import_menu_state(False))
        self.refresh_import_options()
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
        if account is not None and account.role == "technical":
            self.workspace_pages = QStackedWidget()
            self.workspace_pages.addWidget(root)
            self.setCentralWidget(self.workspace_pages)
        else:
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
        self.open_menu.addSeparator()
        self.existing_report_button = self.open_menu.addAction("Model report", self.open_head_report)
        self.example_button = self.open_menu.addAction("Ernie example", self.load_ernie)
        self.selected_button = self.open_menu.addAction("T1 selected in CHARM", lambda: self.load_mri(self.t1.text()))
        self.export_button = self.export_menu.addAction("Head model...", self.choose_export)
        self.source = QLabel("Open a 3D NIfTI scan to inspect its anatomy before processing.")
        self.source.setWordWrap(True)
        self.source.setTextFormat(Qt.TextFormat.PlainText)
        self.source.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        controls.addWidget(self.source)
        self.metadata = QLabel("")
        self.metadata.setWordWrap(True)
        controls.addWidget(self.metadata)
        self.functional_panel = QWidget()
        functional_layout = QVBoxLayout(self.functional_panel)
        functional_layout.setContentsMargins(0, 6, 0, 6)
        self.functional_button = QPushButton("Add functional map…")
        self.functional_button.setToolTip("Open a 3D map already aligned and exported on this exact T1 grid.")
        self.functional_button.clicked.connect(self.choose_functional_map)
        functional_layout.addWidget(self.functional_button)
        self.functional_controls = QWidget()
        display = QVBoxLayout(self.functional_controls)
        display.setContentsMargins(0, 0, 0, 0)
        self.functional_name = QLabel()
        self.functional_name.setWordWrap(True)
        self.functional_name.setTextFormat(Qt.TextFormat.PlainText)
        display.addWidget(self.functional_name)
        display.addWidget(QLabel("Orange: positive · Blue: negative"))
        self.functional_threshold_label = QLabel()
        display.addWidget(self.functional_threshold_label)
        self.functional_threshold = ValueSlider(Qt.Orientation.Horizontal)
        self.functional_threshold.setRange(0, 100)
        self.functional_threshold.setAccessibleName("Functional map minimum absolute value, percent of peak")
        display.addWidget(self.functional_threshold)
        display.addWidget(QLabel("Functional map opacity"))
        self.functional_opacity = ValueSlider(Qt.Orientation.Horizontal)
        self.functional_opacity.setRange(0, 100)
        self.functional_opacity.setValue(60)
        self.functional_opacity.setAccessibleName("Functional map opacity")
        display.addWidget(self.functional_opacity)
        remove_functional = QPushButton("Remove functional map")
        remove_functional.clicked.connect(self.clear_functional_map)
        display.addWidget(remove_functional)
        functional_layout.addWidget(self.functional_controls)
        controls.addWidget(self.functional_panel)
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
        self.labels_button = QPushButton("Add tissue overlay…")
        self.labels_button.setToolTip("Choose a segmentation of the same MRI to color its tissues.")
        self.labels_button.clicked.connect(self.choose_labels)
        controls.addWidget(self.labels_button)
        self.clear_button = QPushButton("Remove overlay")
        self.clear_button.clicked.connect(self.clear_overlay)
        controls.addWidget(self.clear_button)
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
        self.welcome = QWidget()
        welcome_layout = QVBoxLayout(self.welcome)
        welcome_layout.setContentsMargins(18, 18, 18, 18)
        welcome_title = QLabel("Start here")
        welcome_title.setObjectName("welcomeTitle")
        welcome_layout.addWidget(welcome_title)
        welcome_hint = QLabel("Choose a task below. Nothing runs until you choose your files and start it.")
        welcome_hint.setWordWrap(True)
        welcome_layout.addWidget(welcome_hint)
        cards = QHBoxLayout()
        self.welcome_open_button = QPushButton("Open an MRI…")
        self.welcome_open_button.setObjectName("primary")
        self.welcome_saved_button = QPushButton("Open a saved result…")
        self.welcome_generate_button = QPushButton("Create a segmentation")
        for title, description, button, action in (
            ("1  View MRI images", "Open a T1 MRI (.nii or .nii.gz). Move through three slice views and adjust the contrast.", self.welcome_open_button, self.choose_mri),
            ("2  Review a saved result", "Choose the matching MRI and segmentation files. View tissue overlays and a 3D preview.", self.welcome_saved_button, self.choose_e1_prediction),
            ("3  Create a new result", "Use a trained model to segment an MRI. Review the result when it is ready.", self.welcome_generate_button, lambda: self.tabs.setCurrentIndex(3)),
        ):
            card = QFrame()
            card.setObjectName("startCard")
            card_layout = QVBoxLayout(card)
            heading = QLabel(title)
            heading.setWordWrap(True)
            heading.setObjectName("cardTitle")
            card_layout.addWidget(heading)
            detail = QLabel(description)
            detail.setWordWrap(True)
            card_layout.addWidget(detail, 1)
            button.clicked.connect(action)
            compact_action(button)
            card_layout.addWidget(button, 0, Qt.AlignmentFlag.AlignLeft)
            cards.addWidget(card, 1)
        welcome_layout.addLayout(cards)
        self.welcome_example_button = QPushButton("Try the public Ernie example")
        self.welcome_example_button.clicked.connect(self.load_ernie)
        self.welcome_model_button = QPushButton("Open a model folder…")
        self.welcome_model_button.setToolTip("Open a SimNIBS head model or an exported project model folder.")
        self.welcome_model_button.clicked.connect(self.choose_model)
        self.welcome_model_button.setFlat(True)
        self.welcome_auxiliary = QWidget()
        auxiliary_layout = QHBoxLayout(self.welcome_auxiliary)
        auxiliary_layout.setContentsMargins(0, 0, 0, 0)
        auxiliary_layout.setSpacing(12)
        for button in (self.welcome_example_button, self.welcome_model_button):
            compact_action(button)
            auxiliary_layout.addWidget(button)
        auxiliary_layout.addStretch(1)
        welcome_layout.addWidget(self.welcome_auxiliary)
        welcome_layout.addStretch()
        self.preview_stack.addWidget(self.welcome)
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
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(processing)
        self.processing_tabs = QTabWidget()
        self.processing_tabs.setObjectName("referenceModes")
        self.processing_tabs.tabBar().setObjectName("referenceModeBar")
        self.processing_tabs.addTab(scroll, "Single MRI")
        self.batch = BatchPanel()
        batch_scroll = QScrollArea()
        batch_scroll.setWidgetResizable(True)
        batch_scroll.setWidget(self.batch)
        self.processing_tabs.addTab(batch_scroll, "CHARM batch")
        self.batch.busy_changed.connect(self.update_controls)
        self.batch.notice.connect(self.show_notice)
        self.reference_page = QFrame()
        self.reference_page.setObjectName("referencePanel")
        reference_layout = QVBoxLayout(self.reference_page)
        reference_layout.setContentsMargins(18, 16, 18, 18)
        reference_layout.setSpacing(10)
        reference_title = QLabel("Reference tools")
        reference_title.setObjectName("referenceTitle")
        reference_layout.addWidget(reference_title)
        reference_hint = QLabel("Choose a mode below: process one MRI or manage a CHARM batch.")
        reference_hint.setWordWrap(True)
        reference_hint.setObjectName("subtitle")
        reference_layout.addWidget(reference_hint)
        reference_layout.addWidget(self.processing_tabs, 1)
        self.reference_shell = centered_page(self.reference_page)
        self.tabs.addTab(self.reference_shell, "Reference tools")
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
        self.inference = InferencePanel(technical=account is None or account.role == "technical")
        self.inference_scroll = QScrollArea()
        self.inference_scroll.setWidgetResizable(True)
        self.inference_scroll.setWidget(self.inference)
        center_page_content(self.inference_scroll, self.inference)
        self.tabs.addTab(self.inference_scroll, "AI segmentation")
        self.tabs.tabBar().setDrawBase(False)
        self.processing_tabs.tabBar().setDrawBase(False)
        for index, help_text in enumerate((
            "Open an MRI, move through its slices, and add a saved tissue overlay.",
            "Optional SimNIBS CHARM reconstruction and batch monitoring. Not needed to view an MRI or use our AI model.",
            "Rotate the loaded result and show or hide its tissues and MRI planes.",
            "Generate a new segmentation with a trained model; E3 and E4 are Technical Team only. This is not model training.",
        )):
            self.tabs.setTabToolTip(index, help_text)
        self.inference.busy_changed.connect(self.update_controls)
        self.inference.notice.connect(self.show_notice)
        self.inference.completed.connect(self.inference_completed)
        self.tabs.currentChanged.connect(self.tab_changed)
        self.model_button.setText("Open 3D mesh in Gmsh")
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
        self.functional_threshold.valueChanged.connect(self.refresh_slices)
        self.functional_opacity.valueChanged.connect(self.refresh_slices)
        for panel in self.panels:
            panel.slider.valueChanged.connect(lambda index, axis=panel.axis: self.mesh_view.move_plane(axis, index))
        self.update_controls()
        self.display = DisplayControls(self, header)
        if account is not None:
            self.configure_workspace(header, layout)

    def configure_workspace(self, header, layout):
        setup = with_standard_model(self.store.setup(self.account), standard_root())
        physician = self.account.role == "physician"
        if physician:
            self.inference.python.clear()
            self.inference.model.clear()
            self.inference.model_paths = dict.fromkeys(PHYSICIAN_MODELS, "")
            if setup is None:
                setup = self.local_physician_setup()
        if not physician:
            self.inference.restore_local_defaults()
        if setup is not None:
            defaults = setup if physician else {key: value for key, value in setup.items() if key not in ("mri", "output")}
            self.inference.apply_local_defaults(defaults)
            for key, field in (("charm", self.charm), ("charm_output", self.output)):
                if key in setup:
                    field.setText(setup[key])
        account_button = self.account_button = QToolButton()
        identity = f"{ROLES[self.account.role]} / {self.account.username}"
        account_button.setToolTip(identity)
        account_button.setAccessibleName(identity)
        account_button.setText(account_button.fontMetrics().elidedText(identity, Qt.TextElideMode.ElideRight, 155))
        account_button.setObjectName("importOptions")
        account_button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        menu = QMenu(account_button)
        menu.setObjectName("accountMenu")
        menu.setFont(account_button.font())
        account_button.setMenu(menu)
        header.addWidget(account_button)
        if physician:
            self.inference.mri.clear()
            self.notifications.setFixedHeight(80)
            self.physician = PhysicianWorkspace(self, self.store, self.account, setup, header, layout)
        else:
            output = setup.get("output", "") if setup is not None else self.inference.output.text()
            self.inference.add_physician_setup(output, self.save_workstation_setup)
            menu.addAction("Physician model setup…", self.open_physician_setup)
            menu.addAction("Create local account…", self.create_local_account)
            menu.addAction("Open Physician workspace…", lambda: self.switch_account("physician"))
            menu.addSeparator()
        if INSTALLED_VERSION and "--smoke-test" not in sys.argv:
            self.updates = UpdateButton(self, menu, INSTALLED_VERSION)
            header.insertWidget(header.indexOf(account_button), self.updates)
        menu.addAction("Switch account…", lambda: self.switch_account("choose"))
        menu.addAction("Sign out", lambda: self.switch_account("signin"))

    def open_physician_setup(self):
        self.tabs.setCurrentWidget(self.inference_scroll)
        self.inference.setup_button.setChecked(True)
        self.inference_scroll.verticalScrollBar().setValue(0)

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

    def local_physician_setup(self):
        local = self.inference.read_local_defaults() or {}
        keys = ("experiment", "models", "python", "output", "device", "tta")
        setup = {key: local[key] for key in keys if key in local}
        try:
            self.validate_physician_setup(setup)
        except (OSError, TypeError, ValueError):
            return None
        return setup

    def save_workstation_setup(self):
        if self.account is None or self.account.role != "technical" or self.busy:
            return
        settings = self.inference.workstation_defaults()
        settings["models"] = {key: value for key, value in settings["models"].items() if key in PHYSICIAN_MODELS}
        settings.update(charm=self.charm.text().strip(), charm_output=self.output.text().strip())
        try:
            self.validate_physician_setup(settings)
            self.store.save_setup(self.account, settings)
        except STORE_ERRORS as error:
            self.show_notice("error", "Setup could not be saved", str(error))
            return
        self.show_notice("success", "Physician model saved",
                         "New physician sessions use this setup with the T1 MRI opened in each study.")

    def create_local_account(self):
        if self.account is None or self.account.role != "technical" or self.busy:
            return
        if self.workspace_pages.currentIndex() != 0:
            return
        form = show_account_form(self.workspace_pages, self.store, actor=self.account)
        form.created.connect(lambda account: self.show_notice(
            "success", "Account created", f"The {ROLES[account.role]} account is ready to sign in."))

    def switch_account(self, destination="choose"):
        if self.busy:
            self.show_notice("info", "Study operation in progress", "Finish or stop the current operation before signing out.")
            return
        title, message = ("Sign out?", "End this session and return to sign-in?") if destination == "signin" else (
            "Switch account?", "End this session and sign in to another workspace?")
        answer = QMessageBox.question(self, title, message,
                                     QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                     QMessageBox.StandardButton.No)
        if answer == QMessageBox.StandardButton.Yes:
            self.switching_account = True
            self.next_workspace = destination
            if not self.close():
                self.switching_account = False

    def refresh_import_options(self):
        assumed = self.e1_assume_mm.isChecked()
        self.standard_import_action.setChecked(not assumed)
        self.assume_import_action.setChecked(assumed)
        self.open_files.setText("Open (assume mm)" if assumed else "Open")
        self.import_menu.setTitle("Segmentation units - " + ("assume mm" if assumed else "standard"))
        self.import_options_button.setProperty("attention", assumed)
        self.import_options_button.setToolTip(
            "Optional. Current choice: assume mm for older E1 files; physical scale is unverified."
            if assumed else "Open an MRI, model folder or saved result. Standard units come from the MRI header.")
        refresh_style(self.import_options_button)

    def import_menu_state(self, opened):
        self.import_options_button.setProperty("menuOpen", opened)
        refresh_style(self.import_options_button)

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
                or (self.inference is not None and self.inference.busy)
                or (self.batch is not None and self.batch.busy))

    def update_controls(self):
        busy = self.busy
        for control in (self.open_button, self.open_model_button, self.example_button, self.selected_button,
                        self.open_e1_button, self.e1_assume_mm, self.import_options_button,
                        self.welcome_open_button, self.welcome_saved_button, self.welcome_generate_button,
                        self.welcome_model_button, self.welcome_example_button):
            control.setEnabled(not busy)
        self.ready_hint.setText("Open an MRI or an existing result to start." if self.volume is None else
                                "Check the model against the MRI slices." if self.head_model is not None else
                                "Review the slices before building a 3D view.")
        self.sidebar_column.setVisible(self.volume is not None)
        self.preview_stack.setCurrentWidget(self.slice_container if self.volume is not None else self.welcome)
        batch_external = self.batch is not None and self.batch.external_active
        self.mesh_view.set_detail_available(not busy and not batch_external)
        self.start_button.setEnabled(not busy and not batch_external)
        self.labels_button.setEnabled(self.volume is not None and not busy)
        if self.volume is None:
            self.functional_map = None
        self.functional_panel.setVisible(self.account is None or self.account.role == "technical")
        self.functional_button.setEnabled(self.volume is not None and not busy)
        self.functional_controls.setVisible(self.functional_map is not None)
        self.functional_controls.setEnabled(not busy)
        for control in (self.level, self.width, self.auto_button):
            control.setEnabled(self.volume is not None)
        self.clear_button.setEnabled(self.overlay is not None and not busy)
        self.opacity.setEnabled(self.overlay is not None)
        self.overlay_title.setText("Overlay opacity" if self.overlay is not None else "Opacity · open a tissue overlay first")
        self.existing_report_button.setEnabled(self.head_model is not None and self.head_model.report is not None and not busy)
        self.export_button.setEnabled(self.export_source is not None and not busy)
        self.open_files.setEnabled(not busy)
        self.update_demo_export()
        if self.inference is not None:
            self.inference.set_available(self.task is None and not self.timer.isActive()
                                         and not self.batch.busy and not batch_external)
        if self.batch is not None:
            self.batch.set_available(self.task is None and not self.timer.isActive()
                                     and not (self.inference is not None and self.inference.busy))
        if self.physician is not None:
            self.physician.refresh()
        if self.closing and not busy:
            QTimer.singleShot(0, self.close)

    def choose_mri(self):
        path, _ = QFileDialog.getOpenFileName(self, "Open T1 MRI", str(Path.home()), "NIfTI images (*.nii *.nii.gz)")
        if path:
            self.load_mri(path)

    def choose_model(self):
        path = QFileDialog.getExistingDirectory(self, "Open a SimNIBS or exported model folder", str(Path.home()))
        if path:
            self.load_head_model(path)

    def choose_e1_prediction(self):
        directory = str(self.volume.path.parent) if self.volume is not None else str(Path.home())
        mri, _ = QFileDialog.getOpenFileName(self, "Choose the MRI for this result", directory, "NIfTI images (*.nii *.nii.gz)")
        if not mri:
            return
        prediction, _ = QFileDialog.getOpenFileName(self, "Choose its saved segmentation", str(Path(mri).parent), "NIfTI labels (*.nii *.nii.gz)")
        if prediction:
            self.load_e1_prediction(mri, prediction, assume_mm=self.e1_assume_mm.isChecked())

    def load_e1_prediction(self, mri_path, prediction_path, assume_mm=False, show_3d=False):
        if self.busy:
            return
        self.clear_model()
        self.volume = None
        self.clear_overlay()
        for panel in self.panels:
            panel.set_volume(None)
        self.metadata.clear()
        self.source.setText(Path(prediction_path).name)
        self.feedback.setText("Opening MRI and prediction; extracting display surfaces…")
        self.tabs.setCurrentIndex(0)
        def loaded(model):
            self.model_loaded(model)
            if show_3d:
                self.tabs.setCurrentIndex(2)
                self.inference.status.setText("Inference complete. New prediction opened in 2D/3D.")
                self.feedback.setText("New result created on this computer · " + self.feedback.text())
        on_error = (lambda error: self.inference.status.setText("Inference complete; could not open the new result in 3D: " + error)) if show_3d else None
        self.run_task(lambda: load_e1_model(mri_path, prediction_path, assume_mm=assume_mm), loaded,
                      on_error=on_error, activity="Opening segmentation and building its 3D preview")

    def inference_completed(self, job):
        if self.closing:
            return
        if self.physician is not None:
            self.physician.inference_completed(job)
            return
        self.e1_assume_mm.setChecked(job.assume_mm)
        self.load_e1_prediction(job.mri, job.prediction, assume_mm=job.assume_mm, show_3d=True)

    def change_surface_detail(self, step, smoothing=None):
        if self.busy or self.head_model is None or self.head_model.kind != "e1":
            return
        current = self.head_model
        if smoothing is None:
            smoothing = current.surface_smoothing
        if step == current.surface_step and smoothing == current.surface_smoothing:
            return
        self.feedback.setText("Rebuilding display surfaces from the saved segmentation…")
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
            self.feedback.setText(f"Preview updated · {detail} · smoothing {smoothing:.2f}. Saved labels unchanged.")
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
            self.feedback.setText("Atlas off. Use Tissues to change the visible layers.")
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
            self.feedback.setText(f"{source} · {len(view.region_items)} regions. Select a name or click the brain.")

        def failed(_):
            view.guide.loading = False
            view.sync_atlas()
            view.region_hint.setText("Could not load this atlas. Choose another or try again.")

        view.region_hint.setText(f"Loading {atlas}...")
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
        self.feedback.setText("Opening model MRI, tissue labels and mesh surfaces…")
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
                self.metadata.setText(self.metadata.text() + "\nMRI/prediction units assumed mm · physical scale unverified")
            export = "" if model.export_source else "Export needs MRI and prediction units stated in their headers. "
            self.feedback.setText("Segmentation ready. Check the result against the MRI. " + export + ("Scale unverified · assumed mm." if model.units_assumed else ""))
        else:
            self.feedback.setText(" ".join(("Model ready. Check that the surfaces match the MRI.", *model.notes)))

    def locate_review(self, position):
        voxel = display_voxel(self.volume, position)
        button = self.mesh_view.mri_button
        button.setEnabled(voxel is not None)
        button.setText("Show MRI" if voxel is not None else "Outside MRI")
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
        path, _ = QFileDialog.getOpenFileName(self, "Open anatomy review", "", "JSON (*.json)")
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
        self.export_files.setToolTip("Export a head model or confirmed demo selection." if self.export_files.isEnabled()
                                     else "Build an exportable model or add an anatomy review entry first.")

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
            view.save_point_button.setText("Point saved")

    def export_demo(self, pdf=False, *, single=False):
        from region_review import write_review
        if self.busy or not self.mesh_view.demo_entries:
            return
        suffix = "pdf" if pdf else "json"
        title, filename = ("Save point", "anatomy-point") if single else ("Save anatomy review", "anatomy-review")
        path, _ = QFileDialog.getSaveFileName(self, title, f"{filename}.{suffix}",
                                               f"{suffix.upper()} (*.{suffix})")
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
        path, _ = QFileDialog.getSaveFileName(self, "Name a new folder for the exported model", str(Path.home() / "head_model"))
        if path:
            self.export_model(path)

    def export_model(self, out, *, callback=None):
        if self.busy or self.export_source is None:
            return
        t1, labels, scheme = self.export_source
        self.feedback.setText("Cleaning labels, building head and brain surfaces, and verifying the export…")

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

    def open_head_report(self):
        if self.head_model is not None and self.head_model.report is not None:
            self.open_path(self.head_model.report)

    def tab_changed(self, index):
        if index == 2:
            self.mesh_view.ensure_renderer()
        if self.physician is not None:
            self.physician.refresh()

    def load_ernie(self):
        self.use_ernie()
        if self.t1.text():
            self.load_mri(self.t1.text())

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
        details = QPlainTextEdit(self.error_detail)
        details.setReadOnly(True)
        layout.addWidget(details, 1)
        controls = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        controls.rejected.connect(dialog.reject)
        layout.addWidget(controls)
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
            self.error_title.setText(title)
            self.error_message.setText(summary)
            if summary == recovery:
                recovery = ""
            self.error_recovery.setText(recovery)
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
            self.result_title.setText(title)
            self.result_title.setVisible(True)
            self.result_message.setText(message if len(message) <= 160 else message[:157].rsplit(" ", 1)[0] + "…")
            self.result_message.setToolTip(message)
            self.notifications.setCurrentWidget(self.result_banner)
        self.notifications.show()
        if hasattr(self, "feedback") and self.task is None:
            self.feedback.setText(message if title == "Ready" else title + " · " + message)

    def refresh_activity(self):
        seconds = self.activity_clock.elapsed() // 1000
        self.activity_label.setText(f"{self.activity_name} · {seconds // 60:02d}:{seconds % 60:02d} elapsed")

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
            self.feedback.setText(failure + error)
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
        self.feedback.setText("Loading MRI and preparing world-aligned slices…")
        self.tabs.setCurrentIndex(0)
        self.run_task(lambda: load_volume(path), self.mri_loaded,
                      error_title="MRI could not be opened",
                      recovery="Use Open MRI to choose a 3D .nii or .nii.gz file.",
                      activity="Opening T1 MRI and preparing slices")

    def mri_loaded(self, volume):
        self.functional_map = None
        self.volume = volume
        self.inference.mri.setText(str(volume.path))
        self.source.setText(volume.path.name)
        self.source.setToolTip(str(volume.path))
        spacing = " × ".join(f"{value:.2f}" for value in volume.source_spacing)
        self.metadata.setText(f"Source: {' × '.join(map(str, volume.source_shape))} voxels\n"
                              f"Spacing: {spacing} mm\nSource axes: {volume.source_orientation}\nDisplay: RAS, world-aligned")
        if volume.units_assumed:
            self.metadata.setText(self.metadata.text() + "\nMRI units assumed mm")
        for panel in self.panels:
            panel.set_volume(volume)
        self.auto_contrast()
        self.feedback.setText("MRI loaded. Drag the sliders to review the slices.")

    def auto_contrast(self):
        if self.volume is not None:
            self.level.setValue(self.volume.window[0])
            self.width.setValue(self.volume.window[1])
            self.refresh_slices()

    def refresh_slices(self):
        functional_threshold = 0.
        if self.functional_map is not None:
            percent = self.functional_threshold.value()
            functional_threshold = self.functional_map.peak * (percent / 100)
            self.functional_threshold_label.setText(f"Min. magnitude: {functional_threshold:.3g} ({percent}% of peak)")
        for panel in self.panels:
            panel.level, panel.width = self.level.value(), self.width.value()
            panel.opacity = self.opacity.value() / 100
            panel.functional_map = self.functional_map
            panel.functional_threshold = functional_threshold
            panel.functional_opacity = self.functional_opacity.value() / 100
            panel.refresh()
        self.mesh_view.indices = [next(panel.slider.value() for panel in self.panels if panel.axis == axis) for axis in range(3)]
        self.mesh_view.level, self.mesh_view.width = self.level.value(), self.width.value()
        self.mesh_view.update_planes()

    def choose_functional_map(self):
        if not self.functional_button.isEnabled():
            return
        path, _ = QFileDialog.getOpenFileName(
            self, "Open a 3D functional map aligned to this T1", str(self.volume.path.parent),
            "NIfTI images (*.nii *.nii.gz)")
        if path:
            self.load_functional_overlay(path)

    def load_functional_overlay(self, path):
        if self.volume is None or self.busy or (self.account is not None and self.account.role != "technical"):
            return
        volume = self.volume

        def loaded(functional_map):
            self.functional_map = functional_map
            self.functional_name.setText(functional_map.path.name)
            self.functional_name.setToolTip(str(functional_map.path))
            self.refresh_slices()
            self.tabs.setCurrentIndex(0)
            self.feedback.setText(
                "Functional map loaded. Confirm the same scan and review alignment in all three views."
                if functional_map.peak else "Functional map has no nonzero values on the display grid.")

        self.run_task(lambda: load_functional_map(path, volume), loaded,
                      error_title="Functional map could not be opened",
                      recovery="Choose a processed 3D NIfTI exported on this exact T1 grid with explicit spatial units.",
                      activity="Opening functional map")

    def clear_functional_map(self):
        self.functional_map = None
        self.refresh_slices()
        self.update_controls()

    def choose_labels(self):
        path, _ = QFileDialog.getOpenFileName(self, "Open tissue labels for this MRI", str(self.volume.path.parent), "NIfTI labels (*.nii *.nii.gz)")
        if path:
            self.load_overlay(path)

    def load_overlay(self, path):
        if self.volume is None or self.busy:
            return
        self.clear_model()
        self.clear_overlay()
        self.feedback.setText("Aligning discrete tissue labels to the MRI grid…")
        self.run_task(lambda: load_labels(path, self.volume), self.labels_loaded, activity="Aligning tissue labels to MRI")

    def labels_loaded(self, result):
        path, self.overlay, ids = result
        self.export_source = (self.volume.path, path, "project")
        entries = []
        for label in ids:
            name, color = self.tissues.get(int(label), (f"Label {label}", label_color(label)))
            entries.append(f'<span style="color:rgb{color}">■</span> {escape(name)} ({label})')
        self.legend.setText("<b>Tissues</b><br>" + "<br>".join(entries))
        for panel in self.panels:
            panel.labels = self.overlay
            panel.colors = {label: tissue[1] for label, tissue in self.tissues.items()}
        self.refresh_slices()
        self.tabs.setCurrentIndex(0)
        self.feedback.setText(f"{path.name} · header-aligned overlay. Confirm same subject and inspect anatomy; this is not automatic QC.")

    def clear_overlay(self):
        self.overlay = None
        self.export_source = None
        self.legend.setText("No tissue overlay loaded.")
        for panel in self.panels:
            panel.labels = None
            panel.refresh()
        self.update_controls()

    def start_job(self):
        if self.busy or (self.batch is not None and self.batch.external_active):
            return
        selected = Path(self.t1.text()).expanduser().resolve()
        source = self.volume.path if self.volume is not None else None
        if self.physician is not None:
            source = self.physician.source_path
        if source != selected:
            self.feedback.setText("Load and inspect the selected T1 MRI before starting CHARM.")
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
                self.show_notice("warning", "Reconstruction cancelled", self.status.text())
            elif not self.runner.complete or self.run_error:
                self.show_notice("error", "Reconstruction did not complete", self.status.text())
            if self.runner.complete and not self.run_error and not self.closing:
                if self.physician is not None:
                    self.physician.reconstruction_completed(self.runner.job.model_dir)
                else:
                    self.load_head_model(self.runner.job.model_dir)

    def confirm_reconstruction_cancel(self):
        if not self.timer.isActive():
            return
        answer = QMessageBox.question(self, "Stop active reconstruction?",
            "Stop CHARM and its child processes? Partial output and logs will remain.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No)
        if answer == QMessageBox.StandardButton.Yes and self.timer.isActive():
            self.cancel_job()

    def closeEvent(self, event):
        if self.task is not None:
            self.feedback.setText("Image loading is finishing. Close again once it completes.")
            event.ignore()
            return
        if self.batch is not None and self.batch.busy:
            answer = QMessageBox.question(self, "Stop this CHARM batch?",
                "Closing will stop this window's batch and its child processes. Partial outputs and logs remain.",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No)
            if answer == QMessageBox.StandardButton.Yes:
                self.closing = True
                if self.batch.busy:
                    self.batch.cancel()
                elif not self.busy:
                    QTimer.singleShot(0, self.close)
            event.ignore()
            return
        if self.inference.busy:
            answer = QMessageBox.question(self, "Stop segmentation inference?",
                "Closing will stop inference and its child workers. Partial files and logs will remain.",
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
        if event.isAccepted() and self.switching_account and self.store is not None:
            try:
                remembered_session.forget(self.store)
            except STORE_ERRORS:
                event.ignore()
                QMessageBox.warning(self, "Sign out failed", "Could not clear the remembered sign-in. Please try again.")
                return
        if event.isAccepted() and hasattr(self, "updates") and not self.updates.before_close():
            event.ignore()
            return
        if event.isAccepted():
            if self.batch is not None:
                self.batch.shutdown()
            if self.inference.runner is not None:
                self.inference.runner.close()
            self.mesh_view.shutdown()
            if self.physician is not None:
                self.physician.progress_timer.stop()
            if self.store is not None:
                self.session_closed.emit(self.switching_account)


def open_startup_selection(window, args):
    if "--model" in args:
        window.load_head_model(args[args.index("--model") + 1])
    elif "--ernie" in args:
        window.load_ernie()
    if "--batch" in args or "--batch-output" in args:
        if "--batch-output" in args:
            window.batch.output.setText(args[args.index("--batch-output") + 1])
        window.tabs.setCurrentIndex(1)
        window.processing_tabs.setCurrentIndex(1)
        window.batch.monitor()


class WorkspaceSession(QObject):
    def __init__(self, app, store, startup_args=()):
        super().__init__(app)
        self.app, self.store = app, store
        self.window = None
        self.dialog = None
        self.startup_args = list(startup_args)
        self.app.setQuitOnLastWindowClosed(False)

    def start(self):
        technical_cli = any(option in self.startup_args for option in ("--model", "--ernie", "--batch", "--batch-output"))
        try:
            account = remembered_session.restore(self.store)
        except STORE_ERRORS:
            account = None
        if account and (not technical_cli or account.role == "technical"):
            self.open_workspace(account)
            return
        self.open_sign_in("technical" if technical_cli else None, animate=True)

    def open_sign_in(self, role=None, *, animate=False):
        self.dialog = SignIn(self.store, role=role, animate=animate)
        self.dialog.finished.connect(self.finish_sign_in)
        self.dialog.showMaximized()

    def finish_sign_in(self, _):
        account = self.dialog.account
        remember = self.dialog.remember.isChecked()
        full_screen = self.dialog.isFullScreen()
        self.dialog.deleteLater()
        self.dialog = None
        if account is None:
            self.app.quit()
            return
        try:
            if remember:
                remembered_session.remember(self.store, account)
            else:
                remembered_session.forget(self.store)
        except STORE_ERRORS:
            QMessageBox.warning(None, "Remember me unavailable",
                                "Could not save your sign-in preference. Check the system credential store and local storage.")
        self.open_workspace(account, full_screen)

    def open_workspace(self, account, full_screen=False):
        try:
            authenticated = Window(self.store, account)
        except STORE_ERRORS as error:
            QMessageBox.critical(None, "Workspace unavailable", str(error))
            self.open_sign_in()
            return
        self.window = authenticated
        authenticated.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        authenticated.session_closed.connect(self.finish_workspace)
        authenticated.show_fitted()
        if full_screen:
            authenticated.display.toggle_full()
        startup_args, self.startup_args = self.startup_args, []
        if account.role == "technical":
            open_startup_selection(authenticated, startup_args)

    def finish_workspace(self, switch):
        destination = self.window.next_workspace

        def return_from_session():
            self.window = None
            if not switch:
                self.app.quit()
                return
            self.open_sign_in(destination if destination in ROLES else None)

        QTimer.singleShot(0, return_from_session)


def main():
    for option in ("--model", "--batch-output"):
        if option in sys.argv and sys.argv.index(option) + 1 >= len(sys.argv):
            raise SystemExit(f"{option} needs a folder path")
    app = QApplication(sys.argv)
    app.setApplicationName("MRI Workbench")
    app.setOrganizationName("TMS HeadSeg")
    if INSTALLED_VERSION:
        app.setApplicationVersion(INSTALLED_VERSION)
    apply_light_theme(app)
    if "--smoke-test" in sys.argv:
        with TemporaryDirectory(prefix="workbench-smoke-") as directory:
            session = WorkspaceSession(app, WorkspaceStore(directory))
            session.start()
            QTimer.singleShot(2600, session.dialog.close)
            code = app.exec()
        sys.exit(code)
    store = WorkspaceStore(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppLocalDataLocation))
    session = WorkspaceSession(app, store, sys.argv[1:])
    session.start()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
