"""Source-only workstation for testing models and running CHARM batches."""

from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from localization import load_language, set_ui, source_text, translate

from PySide6.QtCore import QStandardPaths, Qt, QTimer
from PySide6.QtGui import QAction, QActionGroup
from PySide6.QtWidgets import (
    QApplication, QFileDialog, QFrame, QHBoxLayout, QLabel, QMessageBox, QPushButton,
    QScrollArea, QTabWidget, QVBoxLayout, QWidget,
)

# Reuse launcher behavior, including process ownership and packaged-runtime handling.
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "charm_gui"))
from app import Window as LauncherWindow
from prototype import WorkbenchWindow
from batch_panel import BatchPanel
from inference_panel import InferencePanel
from study_inference import PHYSICIAN_MODELS
from model import load_e1_model
from visual_theme import (RowCheckBox, ValueSlider, apply_light_theme, center_page_content,
                          centered_page, compact_action, refresh_style)
from volume import load_functional_map, load_labels, load_volume
from workspace_store import STORE_ERRORS, WorkspaceStore


class TechnicalWindow(WorkbenchWindow, LauncherWindow):
    show_model_names = True

    def __init__(self, store=None):
        self.batch = None
        super().__init__(store)
        set_ui(self, "MRI Workbench · Model testing", "windowTitle")

    def configure_imports(self, root):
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
        set_ui(self.assume_import_action, self.e1_assume_mm.toolTip(), "toolTip")
        self.e1_assume_mm.toggled.connect(self.refresh_import_options)
        menu.aboutToShow.connect(lambda: self.import_menu_state(True))
        menu.aboutToHide.connect(lambda: self.import_menu_state(False))
        self.refresh_import_options()
        self.open_menu.addSeparator()
        self.existing_report_button = self.open_menu.addAction("Model report", self.open_head_report)
        self.example_button = self.open_menu.addAction("Ernie example", self.load_ernie)
        self.selected_button = self.open_menu.addAction("T1 selected in CHARM", lambda: self.load_mri(self.t1.text()))

    def add_map_controls(self, controls):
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
        self.functional_name.setProperty("literalText", True)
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
        self.functional_threshold.valueChanged.connect(self.refresh_slices)
        self.functional_opacity.valueChanged.connect(self.refresh_slices)

    def add_label_controls(self, controls):
        self.labels_button = QPushButton("Add tissue overlay…")
        self.labels_button.setToolTip("Choose a segmentation of the same MRI to color its tissues.")
        self.labels_button.clicked.connect(self.choose_labels)
        controls.addWidget(self.labels_button)
        self.clear_button = QPushButton("Remove overlay")
        self.clear_button.clicked.connect(self.clear_overlay)
        controls.addWidget(self.clear_button)

    def add_home(self):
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

    def add_processing(self, processing):
        self.cancel_button.clicked.disconnect()
        self.cancel_button.clicked.connect(self.confirm_reconstruction_cancel)
        for button in processing.findChildren(QPushButton):
            compact_action(button)
        processing.layout().setContentsMargins(16, 12, 16, 12)
        self.start_button.setStyleSheet("")
        self.start_button.setObjectName("primary")
        self.cancel_button.setObjectName("stopAction")
        set_ui(self.model_button, "Open 3D mesh in Gmsh")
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

    def add_inference(self):
        self.inference = InferencePanel()
        self.inference_scroll = QScrollArea()
        self.inference_scroll.setWidgetResizable(True)
        self.inference_scroll.setWidget(self.inference)
        center_page_content(self.inference_scroll, self.inference)
        self.tabs.addTab(self.inference_scroll, "AI segmentation")
        self.processing_tabs.tabBar().setDrawBase(False)
        for index, help_text in enumerate((
            "Open an MRI, move through its slices, and add a saved tissue overlay.",
            "Optional SimNIBS CHARM reconstruction and batch monitoring. Not needed to view an MRI or use our AI model.",
            "Rotate the loaded result and show or hide its tissues and MRI planes.",
            "Generate a new segmentation with a trained model; E3 and E4 are Technical Team only. This is not model training.",
        )):
            self.tabs.setTabToolTip(index, help_text)

    def configure_workspace(self, header, layout):
        setup = self.store.setup()
        self.inference.restore_local_defaults()
        if setup is not None:
            defaults = {key: value for key, value in setup.items() if key not in ("mri", "output")}
            self.inference.apply_local_defaults(defaults)
            for key, field in (("charm", self.charm), ("charm_output", self.output)):
                if key in setup:
                    field.setText(setup[key])
        menu = self.settings_menu(header)
        output = setup.get("output", "") if setup is not None else self.inference.output.text()
        self.inference.add_physician_setup(output, self.save_workstation_setup)
        menu.addAction("Physician model setup…", self.open_physician_setup)

    def open_physician_setup(self):
        self.tabs.setCurrentWidget(self.inference_scroll)
        self.inference.setup_button.setChecked(True)
        self.inference_scroll.verticalScrollBar().setValue(0)

    def save_workstation_setup(self):
        if self.busy:
            return
        settings = self.inference.workstation_defaults()
        settings["models"] = {key: value for key, value in settings["models"].items() if key in PHYSICIAN_MODELS}
        settings.update(charm=self.charm.text().strip(), charm_output=self.output.text().strip())
        try:
            self.validate_physician_setup(settings)
            self.store.save_setup(settings)
        except STORE_ERRORS as error:
            self.show_notice("error", "Setup could not be saved", str(error))
            return
        self.show_notice("success", "Physician model saved",
                         "New physician sessions use this setup with the T1 MRI opened in each study.")

    def refresh_import_options(self):
        assumed = self.e1_assume_mm.isChecked()
        self.standard_import_action.setChecked(not assumed)
        self.assume_import_action.setChecked(assumed)
        set_ui(self.open_files, "Open (assume mm)" if assumed else "Open")
        set_ui(self.import_menu, "Segmentation units - " + ("assume mm" if assumed else "standard"), "title")
        self.import_options_button.setProperty("attention", assumed)
        set_ui(self.import_options_button, "Optional. Current choice: assume mm for older E1 files; physical scale is unverified."
            if assumed else "Open an MRI, model folder or saved result. Standard units come from the MRI header.", "toolTip")
        refresh_style(self.import_options_button)

    def import_menu_state(self, opened):
        self.import_options_button.setProperty("menuOpen", opened)
        refresh_style(self.import_options_button)


    @property
    def busy(self):
        return super().busy or self.timer.isActive() or (self.batch is not None and self.batch.busy)

    @property
    def processing_blocked(self):
        return self.timer.isActive() or (self.batch is not None and (self.batch.busy or self.batch.external_active))

    def closeEvent(self, event):
        if self.batch is not None and self.batch.busy:
            answer = QMessageBox.question(self, translate("Stop this CHARM batch?"),
                translate("Closing will stop this window's batch and its child processes. Partial outputs and logs remain."),
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No)
            if answer == QMessageBox.StandardButton.Yes:
                self.closing = True
                if self.batch.busy:
                    self.batch.cancel()
                elif not self.busy:
                    QTimer.singleShot(0, self.close)
            event.ignore()
            return
        super().closeEvent(event)
        if event.isAccepted() and self.batch is not None:
            self.batch.shutdown()

    def update_controls(self):
        super().update_controls()
        busy = self.busy
        self.start_button.setEnabled(not busy and not self.processing_blocked)
        if self.batch is not None:
            self.batch.set_available(self.task is None and not self.timer.isActive()
                                     and not (self.inference is not None and self.inference.busy))
        for control in (self.open_button, self.open_model_button, self.example_button, self.selected_button,
                        self.open_e1_button, self.e1_assume_mm, self.import_options_button,
                        self.welcome_open_button, self.welcome_saved_button, self.welcome_generate_button,
                        self.welcome_model_button, self.welcome_example_button):
            control.setEnabled(not busy)
        self.preview_stack.setCurrentWidget(self.slice_container if self.volume is not None else self.welcome)
        self.labels_button.setEnabled(self.volume is not None and not busy)
        if self.volume is None:
            self.functional_map = None
        self.functional_button.setEnabled(self.volume is not None and not busy)
        self.functional_controls.setVisible(self.functional_map is not None)
        self.functional_controls.setEnabled(not busy)
        self.clear_button.setEnabled(self.overlay is not None and not busy)
        self.existing_report_button.setEnabled(self.head_model is not None and self.head_model.report is not None and not busy)

    def start_job(self):
        if self.busy or self.processing_blocked:
            return
        selected = Path(self.t1.text()).expanduser().resolve()
        source = self.volume.path if self.volume is not None else None
        if source != selected:
            set_ui(self.feedback, "Load and inspect the selected T1 MRI before starting CHARM.")
            self.show_notice("error", "MRI inspection required", self.feedback.text())
            self.tabs.setCurrentIndex(0)
            return
        super().start_job()
        if self.timer.isActive():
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
                self.load_head_model(self.runner.job.model_dir)

    def confirm_reconstruction_cancel(self):
        if not self.timer.isActive():
            return
        answer = QMessageBox.question(self, translate("Stop active reconstruction?"),
            translate("Stop CHARM and its child processes? Partial output and logs will remain."),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No)
        if answer == QMessageBox.StandardButton.Yes and self.timer.isActive():
            self.cancel_job()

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

    def model_loaded(self, model):
        self.t1.setText(str(model.volume.path))
        self.t2.clear()
        super().model_loaded(model)

    def choose_mri(self):
        path, _ = QFileDialog.getOpenFileName(self, translate("Open T1 MRI"), str(Path.home()), translate("NIfTI images (*.nii *.nii.gz)"))
        if path:
            self.load_mri(path)

    def choose_model(self):
        path = QFileDialog.getExistingDirectory(self, translate("Open a SimNIBS or exported model folder"), str(Path.home()))
        if path:
            self.load_head_model(path)

    def choose_e1_prediction(self):
        directory = str(self.volume.path.parent) if self.volume is not None else str(Path.home())
        mri, _ = QFileDialog.getOpenFileName(self, translate("Choose the MRI for this result"), directory, translate("NIfTI images (*.nii *.nii.gz)"))
        if not mri:
            return
        prediction, _ = QFileDialog.getOpenFileName(self, translate("Choose its saved segmentation"), str(Path(mri).parent), translate("NIfTI labels (*.nii *.nii.gz)"))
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
        set_ui(self.feedback, "Opening MRI and prediction; extracting display surfaces…")
        self.tabs.setCurrentIndex(0)
        def loaded(model):
            self.model_loaded(model)
            if show_3d:
                self.tabs.setCurrentIndex(2)
                set_ui(self.inference.status, "Inference complete. New prediction opened in 2D/3D.")
                set_ui(self.feedback, "New result created on this computer · " + source_text(self.feedback))
        on_error = (lambda error: set_ui(self.inference.status, "Inference complete; could not open the new result in 3D: " + error)) if show_3d else None
        self.run_task(lambda: load_e1_model(mri_path, prediction_path, assume_mm=assume_mm), loaded,
                      on_error=on_error, activity="Opening segmentation and building its 3D preview")

    def inference_completed(self, job):
        if self.closing:
            return
        self.e1_assume_mm.setChecked(job.assume_mm)
        self.load_e1_prediction(job.mri, job.prediction, assume_mm=job.assume_mm, show_3d=True)

    def open_head_report(self):
        if self.head_model is not None and self.head_model.report is not None:
            self.open_path(self.head_model.report)

    def load_ernie(self):
        self.use_ernie()
        if self.t1.text():
            self.load_mri(self.t1.text())

    def mri_loaded(self, volume):
        self.inference.mri.setText(str(volume.path))
        super().mri_loaded(volume)

    def set_map_display(self, panel):
        functional_threshold = 0.
        if self.functional_map is not None:
            percent = self.functional_threshold.value()
            functional_threshold = self.functional_map.peak * (percent / 100)
            set_ui(self.functional_threshold_label, f"Min. magnitude: {functional_threshold:.3g} ({percent}% of peak)")
        panel.functional_map = self.functional_map
        panel.functional_threshold = functional_threshold
        panel.functional_opacity = self.functional_opacity.value() / 100

    def choose_functional_map(self):
        if not self.functional_button.isEnabled():
            return
        path, _ = QFileDialog.getOpenFileName(
            self, translate("Open a 3D functional map aligned to this T1"), str(self.volume.path.parent),
            translate("NIfTI images (*.nii *.nii.gz)"))
        if path:
            self.load_functional_overlay(path)

    def load_functional_overlay(self, path):
        if self.volume is None or self.busy:
            return
        volume = self.volume

        def loaded(functional_map):
            self.functional_map = functional_map
            self.functional_name.setText(functional_map.path.name)
            self.functional_name.setToolTip(str(functional_map.path))
            self.refresh_slices()
            self.tabs.setCurrentIndex(0)
            set_ui(self.feedback, "Functional map loaded. Confirm the same scan and review alignment in all three views."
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
        path, _ = QFileDialog.getOpenFileName(self, translate("Open tissue labels for this MRI"), str(self.volume.path.parent), translate("NIfTI labels (*.nii *.nii.gz)"))
        if path:
            self.load_overlay(path)

    def load_overlay(self, path):
        if self.volume is None or self.busy:
            return
        self.clear_model()
        self.clear_overlay()
        set_ui(self.feedback, "Aligning discrete tissue labels to the MRI grid…")
        self.run_task(lambda: load_labels(path, self.volume), self.labels_loaded, activity="Aligning tissue labels to MRI")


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


def main():
    for option in ("--model", "--batch-output"):
        if option in sys.argv and sys.argv.index(option) + 1 >= len(sys.argv):
            raise SystemExit(f"{option} needs a folder path")
    app = QApplication(sys.argv)
    app.setApplicationName("MRI Workbench")
    app.setOrganizationName("TMS HeadSeg")
    load_language()
    apply_light_theme(app)
    with TemporaryDirectory() as temp:
        smoke = "--smoke-test" in sys.argv
        directory = temp if smoke else QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppLocalDataLocation)
        window = TechnicalWindow(WorkspaceStore(directory))
        window.show_fitted()
        open_startup_selection(window, sys.argv[1:])
        if smoke:
            QTimer.singleShot(2600, window.close)
        sys.exit(app.exec())


if __name__ == "__main__":
    main()
