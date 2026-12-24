"""Run segmentation for the current study without the development model panel."""

from datetime import datetime, timezone
import json
from pathlib import Path
import time
from uuid import uuid4

from nibabel.filebasedimages import ImageFileError
from localization import translate

from PySide6.QtCore import QObject, QTimer, Signal
from PySide6.QtWidgets import QMessageBox

from inference_runner import InferenceJob, InferenceRunner
from time_estimates import duration, prediction_progress


PHYSICIAN_MODELS = ("E1", "E2", "E5")


class StudyInference(QObject):
    busy_changed = Signal()
    completed = Signal(object)
    notice = Signal(str, str, str)

    def __init__(self, window, setup):
        super().__init__(window)
        self.experiment = setup.get("experiment", "E1")
        self.python = setup.get("python")
        self.model = setup.get("models", {}).get(self.experiment)
        self.device = setup.get("device", "cpu")
        self.tta = setup.get("tta", False)
        self.runner = None
        self.available = True
        self.timer = QTimer(self)
        self.timer.setInterval(250)
        self.timer.timeout.connect(self.tick)

    @property
    def ready(self):
        return self.experiment in PHYSICIAN_MODELS and bool(self.python and self.model)

    @property
    def busy(self):
        return self.timer.isActive()

    def set_available(self, available):
        self.available = available

    def start(self, mri, output):
        if self.busy or not self.available or not self.ready:
            return
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        job = InferenceJob(Path(self.python).expanduser().absolute(), Path(self.model).expanduser().resolve(),
                           mri, output, f"{self.experiment.lower()}_{stamp}_{uuid4().hex[:8]}",
                           self.device, self.tta, experiment=self.experiment)
        runner = InferenceRunner(job)
        try:
            runner.start()
        except (ValueError, OSError, ImageFileError) as error:
            self.notice.emit("error", "Inference could not start", str(error))
            return
        self.runner = runner
        self.error = ""
        self.log_tail = ""
        self.metrics = "Preparing the model and MRI"
        self.timer.start()
        self.busy_changed.emit()

    def confirm_cancel(self):
        if self.busy and QMessageBox.question(self.parent(), translate("Stop segmentation inference?"),
                translate("Stop this prediction? Partial output and logs will remain."),
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No) == QMessageBox.StandardButton.Yes:
            self.cancel()

    def cancel(self):
        if self.busy:
            try:
                self.runner.cancel()
            except OSError as error:
                self.parent().show_notice("error", "Could not stop inference", str(error))

    def tick(self):
        runner = self.runner
        try:
            self.log_tail = (self.log_tail + runner.read_output())[-65536:]
            code = runner.poll()
        except OSError as error:
            self.error = str(error)
            runner.close()
            code = -1
        if code is None:
            elapsed = duration(max(0, time.monotonic() - runner.started_at))
            progress = prediction_progress(self.log_tail)
            stage = "Preparing the model and MRI"
            if progress:
                stage = ("Saving result" if progress["stage"] == "saving" else
                         f"Segmenting MRI · {progress['done']} / {progress['total']} tiles")
            self.metrics = f"Elapsed: {elapsed} · {stage}"
            return
        self.timer.stop()
        runner.close()
        self.busy_changed.emit()
        if self.error or (not runner.cancelled and not runner.complete):
            self.notice.emit("error", "Inference failed", f"{self.error} See {runner.log_path}")
        elif runner.cancelled:
            self.notice.emit("warning", "Inference cancelled", "Partial output and logs were preserved.")
        else:
            self.completed.emit(runner.job)

    @staticmethod
    def read_local_defaults(path=None):
        path = Path(path) if path is not None else Path(__file__).resolve().parents[2] / "outputs/workbench/settings.json"
        try:
            if path.stat().st_size > 32_768:
                return None
            data = json.loads(path.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else None
        except (OSError, ValueError):
            return None
