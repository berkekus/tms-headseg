"""Check installer staging and the Standard worker without a trained model."""

from contextlib import redirect_stderr
import importlib.util
import io
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch


PACKAGING = Path(__file__).resolve().parents[2] / "packaging"


class ReleaseTests(unittest.TestCase):
    def test_installers_stage_only_the_study_viewer(self):
        for options in ([], ["--standard", "1.2.3"]):
            with self.subTest(options=options), tempfile.TemporaryDirectory() as directory:
                stage = Path(directory) / "staged"
                subprocess.run([sys.executable, PACKAGING / "macos/stage.py", stage, *options], check=True)
                modules = {path.stem for path in stage.glob("*.py")}
                self.assertTrue({"prototype", "study_inference", "physician_workspace", "localization", "turkish"} <= modules)
                self.assertFalse(modules & {"technical", "inference_panel", "batch_panel", "batch_runner",
                                            "workspace_login", "remembered_session", "check_3d", "check_inference"})
                self.assertEqual((stage / "standard.marker").exists(), bool(options))

    def test_worker_accepts_only_bundled_e5(self):
        from inference_runner import InferenceJob
        spec = importlib.util.spec_from_file_location("worker", PACKAGING / "standard/worker.py")
        worker = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(worker)
        root = Path(worker.__file__).parent
        job = InferenceJob(Path(sys.executable), root / "model", Path("scan.nii"), Path("results"),
                           "example", experiment="E5")
        demo = Mock()
        with (patch.dict(sys.modules, demo=demo), patch("bundled_e5.verify_model"),
              patch("inference_runner.standard_root", return_value=root),
              patch.object(sys, "path", sys.path.copy()), patch.dict(worker.os.environ)):
            args = job.command()[4:]
            with patch.object(sys, "argv", args):
                worker.main()
            demo.predict.assert_called_once_with(job.model, job.mri, job.run_dir,
                                                 device="cpu", tta=False, experiment="E5")
            for key, value in (("--experiment", "E4"), ("--model", "external")):
                invalid = args.copy()
                invalid[args.index(key) + 1] = value
                with (patch.object(sys, "argv", invalid), redirect_stderr(io.StringIO()),
                      self.assertRaises(SystemExit) as error):
                    worker.main()
                self.assertEqual(error.exception.code, 2)
            self.assertEqual(demo.predict.call_count, 1)
