"""Isolated inference entry point. Runs under the installed Python, outside Qt."""
import os
from pathlib import Path
import runpy
import sys


def main():
    root = Path(__file__).resolve().parent
    sys.path[:0] = [str(root), str(root / "tools"), str(root / "tools/e1_training")]
    from bundled_e5 import verify_model
    verify_model(root / "model")
    os.environ["nnUNet_compile"] = "false"
    if sys.argv[1:] == ["--check"]:
        import torch
        import matplotlib.pyplot
        import plotly.graph_objects
        import skimage.measure
        from headmodel import model_io
        from nnunet_prep import head_crop
        from nnunetv2.inference.predict_from_raw_data import nnUNetPredictor
        import demo
        demo.validate_model(root / "model", "E5")
        predictor = nnUNetPredictor(device=torch.device("cpu"), perform_everything_on_device=False)
        demo.initialize_e5(predictor, root / "model")
        print("E5 fold 1 ready")
        return
    runpy.run_path(str(root / "tools/e1_training/demo.py"), run_name="__main__")


if __name__ == "__main__":
    main()
