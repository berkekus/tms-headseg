"""Run a finished E5 model on Mindboggle subjects, the same way demo.py runs E4 (D-005).

Each T1 goes through the project's reversible RAS preparation and E2's head crop, nnU-Net predicts with
mirroring, and the labels return to the source grid. Per subject the run folder holds
prediction_regions.nii.gz (tissues + DKT31 regions without hemisphere) and region_labels.json, the input
of tools/brain_regions/mindboggle_score.py. The model is loaded once for all subjects.

    python predict_e5.py --model E5_MODEL_FOLDER --fold 0|1 --volumes COHORT_VOLUMES --out RUNS [--device cuda]
"""
import argparse
import inspect
import json
import os
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
TRAINER = "nnUNetTrainer_E5FineTune"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def load_network(model_folder, fold, device):
    import torch
    from nnunetv2.inference.predict_from_raw_data import nnUNetPredictor
    from nnunetv2.training.nnUNetTrainer.nnUNetTrainer import nnUNetTrainer
    from nnunetv2.utilities.label_handling.label_handling import determine_num_input_channels
    from nnunetv2.utilities.plans_handling.plans_handler import PlansManager

    folder = Path(model_folder)
    with torch.serialization.safe_globals([np.core.multiarray.scalar,
                                           (np.core.multiarray.scalar, "numpy.core.multiarray.scalar"), np.dtype,
                                           type(np.dtype("float32")), type(np.dtype("float64"))]):
        checkpoint = torch.load(folder / f"fold_{fold}/checkpoint_final.pth", map_location="cpu", weights_only=True)
    require(checkpoint.get("trainer_name") == TRAINER and checkpoint.get("current_epoch") == 100,
            "Expected a completed 100-epoch E5 checkpoint.")
    plans_data = json.loads((folder / "plans.json").read_text())
    dataset = json.loads((folder / "dataset.json").read_text())
    require(checkpoint["init_args"]["plans"] == plans_data and checkpoint["init_args"]["dataset_json"] == dataset,
            "Checkpoint and model folder disagree.")
    require(dataset["labels"].get("ignore") == 37, "Expected E5 DKT31 labels (ignore 37).")
    plans = PlansManager(plans_data)
    configuration = plans.get_configuration("3d_fullres")
    num_output = plans.get_label_manager(dataset).num_segmentation_heads
    require(num_output == 37, "Expected 37 output heads (labels 0–36).")
    num_input = determine_num_input_channels(plans, configuration, dataset)
    builder = nnUNetTrainer.build_network_architecture
    if "plans_manager" in inspect.signature(builder).parameters:
        network = builder(plans, configuration, num_input, num_output, enable_deep_supervision=False)
    else:
        network = builder(configuration.network_arch_class_name, configuration.network_arch_init_kwargs,
                          configuration.network_arch_init_kwargs_req_import, num_input, num_output,
                          enable_deep_supervision=False)
    network.load_state_dict(checkpoint["network_weights"], strict=True)
    predictor = nnUNetPredictor(tile_step_size=.5, use_gaussian=True, use_mirroring=True, device=torch.device(device),
                                perform_everything_on_device=device == "cuda", verbose=False,
                                verbose_preprocessing=False, allow_tqdm=False)
    predictor.manual_initialization(network, plans, configuration, [checkpoint["network_weights"]], dataset,
                                    checkpoint["trainer_name"], checkpoint.get("inference_allowed_mirroring_axes"))
    return predictor, dataset["labels"]


def predict_one(predictor, labels, mri, run):
    from headmodel.images import write_nifti
    from headmodel.model_io import prepare
    from headmodel.reversible import GeometryRecord, read_model_output
    from nnunet_prep.head_crop import crop_file, paste_file
    run.mkdir(parents=True)
    canonical = run / "model_input_ras.nii.gz"
    prepare(mri, canonical, run / "geometry.json")
    cropped = run / "model_input_0000.nii.gz"
    crop = crop_file(canonical, cropped)
    (run / "head_crop.json").write_text(json.dumps(crop, indent=2) + "\n")
    predictor.predict_from_files([[str(cropped)]], [str(run / "prediction_model")], save_probabilities=False,
                                 overwrite=False, num_processes_preprocessing=1, num_processes_segmentation_export=1)
    full = run / "prediction_model_full.nii.gz"
    paste_file(run / "prediction_model.nii.gz", canonical, crop, full)
    record = GeometryRecord.from_json(json.loads((run / "geometry.json").read_text(encoding="utf-8"))["geometry"])
    values = np.asarray(read_model_output(full, record))
    require(values.min() >= 0 and values.max() < 37, "E5 output labels must be 0–36.")
    write_nifti(run / "prediction_regions.nii.gz", values.astype(np.uint8), record.source_affine)
    (run / "region_labels.json").write_text(json.dumps({"labels": labels}, indent=2) + "\n", encoding="utf-8")
    for name in ("model_input_ras.nii.gz", "model_input_0000.nii.gz", "prediction_model_full.nii.gz"):
        (run / name).unlink()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--model", type=Path, required=True, help="E5 trainer__plans__3d_fullres folder")
    parser.add_argument("--fold", type=int, choices=(0, 1), required=True)
    parser.add_argument("--volumes", type=Path, required=True, help="Mindboggle <cohort>_volumes folder")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--device", choices=("cpu", "cuda"), default="cuda")
    args = parser.parse_args(argv)
    os.environ["nnUNet_compile"] = "false"
    predictor, labels = load_network(args.model, args.fold, args.device)
    args.out.mkdir(parents=True, exist_ok=True)
    subjects = sorted((p for p in args.volumes.iterdir() if p.is_dir()), key=lambda p: (len(p.name), p.name))
    for folder in subjects:
        run = args.out / folder.name
        if (run / "region_labels.json").is_file():
            continue
        require(not run.exists(), f"{run} is incomplete; remove it first.")
        start = time.perf_counter()
        predict_one(predictor, labels, folder / "t1weighted.nii.gz", run)
        print(f"{folder.name}: {time.perf_counter() - start:.1f} s", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
