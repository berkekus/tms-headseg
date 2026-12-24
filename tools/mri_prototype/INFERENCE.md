# Run our E1, E2, E3, E4 or E5 model in MRI Workbench

The **AI segmentation** tab creates a new prediction using the selected model version. The header's **Open saved result…** action opens an already-saved prediction.

## E5 for both workspaces

[Workbench Standard](../../packaging/standard/README.md) selects the bundled E5 model on first use. In Physician, go directly to step 4. The following setup steps apply to source installations.

1. In **Technical Team → AI segmentation**, select **E5**. In **Model setup**, choose the parent folder containing `plans.json`, `dataset.json` and `fold_1/checkpoint_final.pth`. Use the existing inference Python. Keep the model and results outside Git.
2. For a test run, choose a T1 NIfTI with millimetre units and a writable results folder. Select **Run test E5 segmentation**. The loader checks Dataset005_E5DKT, nnUNetTrainer_E5FineTune, epoch 100, fold 1, 37 output heads and the exact DKT31 mapping. Only the final checkpoint path is read.
3. Select **Save for Physician workspace** to set the workstation model. Saved settings take priority over local defaults. E1 and E2 remain available. E3 and E4 stay technical only.
4. In a new **Physician** session, open a T1 MRI and select **Build 3D model**. Each study uses its own MRI. In either workspace select **3D view → Anatomy review → Brain regions → DKT31**. Keep `prediction_regions.nii.gz` and `region_labels.json` beside `prediction.nii.gz` when moving a result.

On CPU builds without oneDNN, E5 computes large 3×3×3 convolutions in depth slices. Each slice includes its adjacent planes for context. The 512 MiB target applies to the temporary unfolded convolution input. The model, image, prediction buffers and export steps use additional memory. The full nnU-Net tile and normalization are unchanged. CUDA and oneDNN builds keep their usual convolution implementation.

E5 predicts five tissues and 31 cortical classes. The tissue image merges labels 6–36 into gray matter. Label 37 is ignored during training and excluded from predictions. The viewer estimates sides from symmetry and reuses DK40 colors by matching region names. Manual demo JSON identifies DKT31 and E5_prediction. These previews are for research only. Clinical accuracy and target selection have not been validated.

## E2 model selection

Select **E2** under **Model version**, then choose the completed E2 model directory with `plans.json`, `dataset.json` and `fold_0/checkpoint_final.pth`. Each version remembers its selected folder during the session. The supplied `Downloads/E2_L4_001` model is offered when present. Click **Create E2 segmentation** to run it locally.

E2 rebuilds the reviewed standard architecture from its plans, loads the epoch-100 weights strictly and manually initializes nnU-Net. The original E2 notebook and custom trainer source are optional for this inference route. MRI headers must declare millimetre units. K3's `headmodel.model_io` prepares a lossless RAS copy and restores predicted labels to the input grid. The run retains `model_input_0000.nii.gz`, `geometry.json` and `prediction_model.nii.gz` alongside the final source-grid `prediction.nii.gz`. E1 retains its existing loading and stored-axis behavior.

For an E1/E2 comparison, use the same MRI and mirror-augmentation setting. A validation score against E2's CHARM-based labels measures agreement with that reference. The E1 and E2 cohort scores use different references and cohort sizes.

## E3: Technical Team only

Technical Team can select **E3** in **AI segmentation** for an optional test run. Choose the completed `Dataset003_E3Face/nnUNetTrainer_E3Preliminary__nnUNetPlans__3d_fullres` folder with `plans.json`, `dataset.json` and `fold_0/checkpoint_final.pth`. The five-epoch smoke checkpoint and E1/E2 checkpoints are rejected for E3. E3 requires known millimetre MRI units and uses the same reversible RAS preparation, head crop and source-grid restoration as E2.

The exact E3 label mapping includes training-only `ignore: 6`; the network still has six output heads (background plus five tissues), and predictions contain labels 0–5. Checkpoint loading uses the standard architecture and restricted deserialization, without importing the downloaded trainer code. Main trainer identity, epoch 100, plans/dataset agreement, finite weights and strict network shape checks are enforced. Reports and desktop records explicitly identify E3, including the checkpoint hash.

**Save for Physician workspace** is disabled for E3, and programmatic attempts to save E3 as the physician model are rejected. Saving E1/E2 physician setup excludes the technical E3 path. Adding an E3 path to local defaults does not change the selected physician model. Reopen Workbench after updating its code; do not interrupt an active study to restart it.

E3's sixteen-case validation score was lower than E2's on the same references; its face-specific benefit remains unmeasured. Availability in this technical menu does not establish superiority or clinical acceptance.

## E4: Technical Team only, with brain regions

E4 (`Dataset004_E4Regions/nnUNetTrainer_E4Preliminary__nnUNetPlans__3d_fullres`) predicts the tissues and the 34 DK40 cortical regions without hemisphere ([EXP-011](../../knowledge/experiments/region-volume-labels.md)). Its label mapping must be exact (labels 0–39, training-only `ignore: 40`; 40 output heads), and the trainer identity, epoch 100 and plans/dataset agreement are checked as for E3. It needs known millimetre MRI units and uses E2's RAS preparation, head crop and source-grid restoration.

The run folder holds `prediction.nii.gz` with the five tissues (gray matter = other gray matter + regions), so reports, 2D overlays and tissue surfaces work as for E2, plus `prediction_regions.nii.gz` and `region_labels.json`. When such a result is open, **3D view → Brain regions → DK40** colors the predicted brain surface without charm; left and right are split at the brain's symmetry plane (`tools/brain_regions/volume_regions.py`). Other atlases stay disabled. E4 cannot be saved for Physician workspace.

Checked 2026-12-06 on the K1 desktop: the SimNIBS Ernie T1 (not an E4 training subject; a copy with the header's units set to mm, values unchanged) ran in 12 s model load + 20 s prediction on an RTX 4070 without mirroring. Opening the result and building the colored surfaces took about 15 s and 6–8 s. 84–85% of colored vertices had the same DK40 region as charm's own atlas regions on Ernie. Not validated against manual anatomy; a technical preview.

Native E3 CPU verification remains incomplete: the November 19 rehearsal was stopped at the user's request after a first-tile wait. Unit checks passed, but no completed native E3 prediction is claimed. E2 remains available for earlier demos.

## First run

1. Start Workbench as described in [README.md](README.md), then open **AI segmentation** and select **E1** for the original model workflow.
2. Select **Inference Python**, the executable inside a separate inference environment containing nnU-Net 2.8.1, torch 2.6.0 and the [E1 demo dependencies](../e1_training/DEMO.md). The existing local demo environment is prefilled if found beside this checkout. Keep its virtual-environment executable path; selecting the base interpreter or SimNIBS Python will not provide the same environment. No installation/download happens automatically.
3. Select your trusted **trained model folder**, containing `plans.json`, `dataset.json` and `fold_0/checkpoint_final.pth`. The known local demo model is prefilled if available. See the [model handoff](../e1_training/HANDOFF.md).
4. Select **Source T1 MRI** and an existing **Output parent folder** outside Git and outside the model directory. An MRI opened in the inspection tab fills this input too.
5. Keep **CPU** and mirror augmentation off for the initial Mac workflow. CUDA requires an independently configured NVIDIA inference environment. Mirror augmentation is optional and slower; the original full validation used it, so the default CPU demo has a different inference setting. For original handoff MRIs with unknown header units, explicitly enable **Use handoff mm assumption for unknown MRI units**. This workflow accepts mm or that explicit provisional assumption; other units need an independently prepared mm-space copy. Original files stay unchanged.
6. Click **Create E1 segmentation**. A separate owned process runs the reviewed `demo.py predict` CLI. Qt remains responsive, the log is retained on disk, and elapsed time is shown. No completion percentage is fabricated.
7. On success, the new prediction opens automatically in **3D view**, with the matching MRI and overlays also available in **MRI images**. A failed run never falls back to an old prediction. A failed display load is distinguished from a completed inference.

**Cancel inference** stops the owned process tree and preserves partial output. Closing an active run asks whether to stop it and waits for cleanup. Import, K3 export, CHARM and E1 inference cannot run simultaneously. The K3 project-model import/export path remains available after the inference ends; E1 display does not automatically run cleanup or change its geometry/export contract.

## Surface display detail

In **3D view**, use the **Surface appearance** section: choose **Surface detail · voxel step**, then **Apply surface settings**. **Auto** keeps the fast bounded preview. Explicit **4**, **2** and **1 voxel** settings rebuild the surfaces at the selected sampling step. A smaller step retains more of the original label detail and uses more rendering memory. The step is measured in source voxels, with their existing spacing. The sidebar scrolls in short windows so these settings and the tissue controls remain reachable. While rebuilding, the notification shows elapsed time; completion or failure appears in the same notification area.

Both Physician and Technical Team start segmentation display surfaces at **1 voxel** and **surface smoothing 0.50**. Reopening a result without a saved view uses these defaults too. Controls remain editable; an explicitly saved view retains its own settings. This affects display surfaces, not MRI voxel spacing, segmentation labels, trained weights or exported model geometry. Imported prebuilt meshes retain their supplied geometry.

The update uses the saved prediction and preserves the camera and tissue visibility/opacity. MRI slices, labels and inference outputs remain unchanged. Explicit choices have an eight-million-triangle limit. If exceeded, an error asks for a coarser step while retaining the previous model. This control applies to E1/E2 predictions; imported meshes keep their supplied geometry.

**Surface smoothing** controls a display-only Windowed Sinc filter. **0** shows the raw surface. **0.50** uses Slicer's default factor mapping (40 iterations, passband 0.01). Start with **1 voxel** and **0.50** for a detailed smooth view. Higher factors can remove small features. The filter runs in label voxel space before applying the world affine, matching Slicer's treatment of anisotropic spacing. The underlying triangulation remains our existing marching-cubes extraction. This reproduces Slicer's smoothing settings rather than guaranteeing identical meshes from different conversion algorithms. [Slicer conversion implementation](https://github.com/Slicer/Slicer/blob/main/Libs/vtkSegmentationCore/vtkBinaryLabelmapToClosedSurfaceConversionRule.cxx).

## Outputs and provenance

The Windows rehearsal also completed with an isolated Python 3.13.6 environment,
torch 2.6.0+cpu, torchvision 0.21.0+cpu and NumPy 2.2.6. This is a measured local
configuration, not a replacement for the Linux/Colab training lock. See the
[Windows E2 timing record](../../knowledge/experiments/k4-inference-timing.md).

Each run has a new UTC-stamped ID; existing runs and model files are never overwritten:

```text
OUTPUT_PARENT/
├── e1.RUN_ID.TIMESTAMP.launcher.log
├── RUN_ID.desktop.json
└── RUN_ID/
    ├── prediction.nii.gz
    ├── status.json
    └── report/
        ├── report.html
        ├── report.json
        └── comparison.png
```

The desktop record captures input/model/runtime paths, exact command, device, mirror augmentation, unit opt-in, four math-library threads, elapsed time, exit code and final outcome. It is the cancellation record when a terminated child retains an incomplete `running` status. The child report contains model hashes and measured model-load/prediction timings. No reference is supplied by the desktop form, so no case Dice or new cohort score is claimed.

The MRI reaches the model in its stored axis order. E1 was trained on RAS-stored MultiAxial scans, so a PSR scan such as IXI or Ernie arrives in a different order; the effect is unmeasured, and `tools/headmodel/model_io.py` offers the reversible alternative (see the open gap in the [coordinate contract](../../knowledge/concepts/coordinates.md)). The direct E1 3D scene uses approximate display surfaces, not a simulation-ready tetrahedral FEM mesh. Its unit/anatomical limitations remain visible. K3's strict geometry/export requirements are not bypassed by the inference unit opt-in.

## Developer interfaces

- `InferenceJob` captures immutable settings and creates the existing prediction CLI command.
- `InferenceRunner` reuses the launcher's process ownership, logging and cancellation; E1 uses its own log prefix and four child math-library threads. CHARM retains its original prefix, one-thread defaults and the K3 Windows job-object fix.
- `InferencePanel.completed(job)` fires only after successful exit plus completed status, prediction and report files. The Workbench worker then loads `job.prediction` and selects the 3D tab.
- `Window.run_task(function, callback, failure="Could not load: ", on_error=None)` preserves K3's positional failure-prefix interface while allowing a display-specific error callback.

Run synthetic UI/process checks from repository root with the prototype environment:

```bash
tools/mri_prototype/.venv/bin/python -m unittest discover -s tools/mri_prototype -q
```

The optional native check below performs a **new CPU inference**, not a quick saved-result preview. It can take several minutes and saves screenshots plus a verification record outside Git:

```bash
tools/mri_prototype/.venv/bin/python tools/mri_prototype/check_inference.py \
  --python /outside/git/e1-env/bin/python \
  --model /outside/git/completed_e1_model \
  --mri /outside/git/GU011_0000.nii.gz \
  --output /outside/git/existing_output_parent --assume-mm
```

Omit `--assume-mm` for known-mm inputs. Actual execution evidence and platform limitations belong in [EXP-003](../../knowledge/experiments/e1-preparation.md); synthetic checks alone do not prove successful model inference.

For an E2 rehearsal, pass `--experiment E2`, the reviewed E2 model folder and a
known-mm MRI. The check uses the selected model through the actual desktop panel,
records its experiment ID and starts one new prediction. Existing saved
predictions are not used as fallback evidence for a failed new run.
