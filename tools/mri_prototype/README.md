# MRI Workbench prototype

A local PySide6 desktop tool for inspecting NIfTI MRI, reopening SimNIBS head models and exported project models, displaying E1/E2/E3/E4/E5 predictions, viewing tissue surfaces in 3D, exporting a model, and launching installed CHARM. E3 and E4 inference are available to Technical Team only; E4 and E5 results also color brain regions in 3D without charm. Only the development tool loads the CHARM launcher. Both windows use the `tools/charm_gui` process runner and the `tools/headmodel` geometry package, and reuses `tools/e1_training/surface_view.py` for display geometry; keep those sibling folders together.

## Language

Use the language menu to the left of **Open** in either workspace. Choose **Türkçe** or **English** at startup or with a study open. English is the default. The app remembers the choice in the local OS profile. Switching languages keeps the current slices, contrast, region selection and notes. File names, user text, model identifiers and raw tool output retain their original values. Native file pickers may use the system language.

## Standard installation

[Workbench Standard](../../packaging/standard/README.md) includes the E5 fold 1 CPU runtime. Install the application, open a T1 MRI and select **Build 3D model**. No model folder, Python environment or internet connection is needed for this operation. The following instructions are for source installations.

Standard builds from 0.2.1 show [update notifications](../../packaging/standard/README.md#update-notifications). In the public 0.2.1 release, signed installers download inside Workbench and the user chooses when to restart. Use **Settings** for manual checks and the automatic check preference. Source and Trial sessions do not poll GitHub.

## Run

After the initial Windows setup below, double-click **Open MRI Workbench.vbs** in
the project root. It uses this tool's `.venv` and opens the app without a terminal.
You can create a normal Windows shortcut to that file; keep the original in the
project root. No setup or package download runs automatically. Startup failures
show a message with a local log path under `%LOCALAPPDATA%\TMSHeadSeg\logs`.
The command-line method below remains available for troubleshooting.

On macOS, complete the initial setup below, then double-click **Open MRI
Workbench.command** in Finder. It opens Terminal and starts Workbench using
`tools/mri_prototype/.venv/bin/python`; no commands need to be typed on later
launches. Keep the file in the project root. It never installs dependencies or
starts inference automatically. Startup errors show a dialog and retain a log
under `~/Library/Logs/TMSHeadSeg/`; Terminal also stays readable on failure.

Git checkouts preserve the launcher's executable permission. If a ZIP download
or copy loses it, run `chmod +x "Open MRI Workbench.command"` once from the project
root. If macOS asks whether to open the downloaded file, use Finder's **Open**
action only for your trusted checkout. The launcher does not bypass system checks.

In VS Code, open the repository folder, select **Run and Debug** (`Ctrl+Shift+D`),
choose **MRI Workbench** for studies or **MRI Workbench · Model testing** for development, and press **F5** or the green start button. The checked-in
launch configuration selects this tool's `.venv` on Windows/macOS/Linux and sends
diagnostics to the Debug Console. **Ctrl+F5** starts without debugging. This needs
the Microsoft Python Debugger extension and the initial environment setup below.

Use Python 3.11 or newer and install dependencies into this tool's own environment. From the repository root on macOS:

```bash
python3 -m venv tools/mri_prototype/.venv
tools/mri_prototype/.venv/bin/python -m pip install --upgrade pip
tools/mri_prototype/.venv/bin/python -m pip install -r tools/mri_prototype/requirements.txt
tools/mri_prototype/.venv/bin/python tools/mri_prototype/prototype.py
```

Windows PowerShell:

```powershell
py -3 -m venv tools/mri_prototype/.venv
& tools/mri_prototype/.venv/Scripts/python.exe -m pip install --upgrade pip
& tools/mri_prototype/.venv/Scripts/python.exe -m pip install -r tools/mri_prototype/requirements.txt
& tools/mri_prototype/.venv/Scripts/python.exe tools/mri_prototype/prototype.py
```

SimNIBS must be installed separately to create a model. MRI and existing-model inspection do not require an installed SimNIBS runtime. Do not install these dependencies in SimNIBS's bundled Python environment. Embedded 3D uses VTK and PyVistaQt's Qt framebuffer adapter, with a desktop OpenGL context. The framebuffer adapter avoids the native-window repaint loop observed with the stock VTK Qt widget on this Mac.

## Physician and Technical Team workspaces

1. Both installers open the study viewer only. The development tools below require a source checkout. Start Workbench to open Physician directly. For model tests run `tools/mri_prototype/.venv/bin/python tools/mri_prototype/technical.py` from the project root on macOS or use the VS Code model testing configuration above.
2. In the development tool, open **AI segmentation → Model setup** and choose the model version, trained model folder, inference Python, and physician results folder. Select **Save for Physician workspace** to configure the source viewer. Standard always uses the installed E5 model. The **Settings** menu’s **Physician model setup** shortcut opens the same section. **Test T1 MRI** and **Test results folder** are for optional technical test runs. Until the first save, Workbench can use a valid existing `outputs/workbench/settings.json` model configuration. Physician runs always use the T1 MRI opened in the study. Choose output folders outside Git.
3. In Physician, select **Open T1 MRI**, inspect the slices, then choose **Build 3D model**. Only the development tool can run CHARM, under **Reference tools**. Existing head models can still be opened for review.
4. Use **Tissues**, **Surface**, and **Brain regions** in the 3D inspector. **Reset camera** restores the default orientation and fits the visible geometry. The available controls depend on the result. Tissue detail and smoothing use segmentation labels. Atlas colors, region visibility, click-to-identify, and M1/DLPFC highlighting use compatible CHARM cortical surfaces and locally available atlas data. Eye surfaces are listed when present in the model.
5. Select **Save view** to keep the camera, tissue settings, slices, overlays, active atlas, and confirmed reviews with their notes in one named view. **Back to studies** is at the lower right of an open study and prompts about unsaved view changes. **Open saved study** reopens the linked result and the active saved view. If the source moved, **Locate original MRI** verifies the file before opening it. Keep the original NIfTI and result files in place for subsequent review.

### Local studies

The current source opens without registration or sign-in. Everyone using the same OS profile can access its saved studies. Use separate OS profiles for separate study libraries. The new `studies.sqlite3` starts empty. Earlier `workbench.sqlite3` records, credentials and result files are left untouched. Earlier studies and settings are not automatically imported. Keep the original MRI and result files for reopening studies.

Segmentation results start with **1-voxel surface detail** and **0.50 surface smoothing** in both workspaces, including results reopened without a saved view. Users can change them; saved views keep their explicit settings. Imported meshes retain their original geometry.

**E3 technical test:** Launch `technical.py`, open **AI segmentation**, select **E3**, then choose the completed `nnUNetTrainer_E3Preliminary__nnUNetPlans__3d_fullres` folder. Use the 100-epoch main model, not `E3Smoke`. Choose a Test T1 MRI and Test results folder, then **Run test E3 segmentation**. E3 cannot be saved for Physician workspace; physicians can use E1, E2 or [E5](INFERENCE.md#e5-for-both-workspaces). The same separate inference Python is used for all models. See [E3 inference details](INFERENCE.md#e3-technical-team-only).

## Workflow

The first screen offers three tasks: **Open an MRI**, **Open a saved result**, and
**Create a segmentation**. A public Ernie example and model-folder import remain
available below. MRI-only controls appear after an image loads. **Open** groups MRI, model and result imports. **Export** lists head models and confirmed demo selections.

Action buttons size to their labels rather than spanning the page. The Ernie
example and model-folder actions share one compact row below the three task
cards. AI/reference/batch actions use the same sizing; section disclosure headers
retain their full width to show which settings they contain.

Reference tools and AI segmentation use a centered page column up to 1120 logical
pixels wide. Headings, forms, actions and progress share that column instead of
leaving a short form on the left of a wide page. Smaller windows use the available
width; Reference tools retains its existing inner scrolling. Choose/Browse stays
next to its field. Long paths remain fully editable and selectable. MRI slice
and 3D workspaces retain their available viewing area.

The tabs are **MRI images**, **Reference tools** (optional SimNIBS/CHARM),
**3D view**, and **AI segmentation**. Creating a result opens the AI page but
starts no process. **Model setup**, **Advanced settings**, and the technical log
can be expanded when needed. An optional ignored `outputs/workbench/settings.json`
prefills reviewed local Python/model/MRI/output paths at normal startup; it never
starts processing or enables unit assumptions. Missing setup stays visible.

**Reference tools** groups **Single MRI** and **CHARM batch** inside one bordered
section with a shared heading. Their smaller, softly selected mode tabs are
visually subordinate to the main navigation. Numbered scan/job headings sit above
their form boxes with separate title and content spacing.

The selected tab is filled teal. Expandable sections display **Show** or **Hide**,
a directional icon and a highlighted header while open. **Open > Segmentation units** shows the selected policy. **Standard** uses MRI file units;
**Assume mm** is the same explicit older-E1 assumption and appears in amber.
Its menu marks the selected choice with a check. This presentation does not change
units, model settings, processing or export behavior on its own.

During AI inference, elapsed time is measured. A remaining-time estimate becomes
available after two reported prediction iterations, uses the current measured
speed, and applies only to prediction. Saving, report generation and 3D preview
are separate steps. A full prediction bar is not whole-job completion; stale
estimates are withdrawn instead of counting down indefinitely. Batch estimates
use the median of at least two completed cases in that batch and cover only
queued cases, excluding the active case. All estimates may change.

Both workspaces start maximized within the available desktop, respecting display scaling
and the taskbar. Inspection controls scroll on shorter displays; smaller windows
can scroll the inspection page instead of clipping slice controls.
The E1/E2 inference page also scrolls in shorter windows so model settings and
run/cancel controls remain reachable.

Opening an MRI, saved segmentation or head model, aligning labels, and exporting
a model display a banner above the tabs with an indeterminate progress bar and
elapsed time. It stays visible when switching tabs and clears when the background
operation finishes. It does not estimate a completion percentage or certify image
quality. Empty slice views distinguish loading from a failed import and point to
the persistent error banner for recovery.

Technical notifications share a fixed area so messages do not move the tabs.
In Physician 3D review, routine updates appear in the footer to leave room for the model.
Setup requirements appear next to the unavailable controls. **Open > MRI** and **Open > Head model folder** stay
above the scrollable inspection settings. Long errors keep their full text under
**Details…**. Inference/batch validation failures and terminal states also appear
in this area; a successful load/export confirms execution only, not anatomical
quality. Closing active reconstruction, batch or inference retains an explicit
stop confirmation with **No** as the default, as do the cancel buttons. Reading a
file needs no confirmation.

**Batch mode:** **Reference tools** contains **Single MRI** and **CHARM batch**. The batch page runs the shared training-only assignment, shows per-case records and live logs, and can monitor an existing CLI run without owning or cancelling it. Read the [batch guide](BATCH.md) before starting a long job. `--batch` opens monitoring mode without launching CHARM.

1. **Open > MRI** or choose **Open > Ernie example**. Ernie selection fills the public T1/T2 paths and subject ID and opens the MRI preview; it never starts CHARM reconstruction. `--ernie` performs the same preload on startup.
2. Scroll the three slice controls. Adjust window level/width or use **Auto contrast**. Source dimensions, spacing, and axis codes are displayed. The views use neurological convention: left is screen left in axial/coronal views. Sagittal anterior is screen right. Positions are RAS world millimeters, and image proportions account for voxel spacing.
3. Optionally **Add tissue overlay** from a discrete NIfTI segmentation of the same subject. Standalone overlays identify numeric IDs. Adjust opacity or clear the overlay.
4. In **CHARM processing**, review T1, optional T2, installed CHARM, a new subject ID, and an output folder outside Git. If the T1 path changes there, return to inspection and use **Load T1 selected in CHARM tab** before starting.
5. **Create head model** uses the existing safe runner, live logs, child-scoped thread limits, and process-tree cancellation. On successful completion with expected outputs, the generated model folder is loaded automatically for slice and 3D inspection. **Open report** and **Open 3D mesh in Gmsh** remain available for external inspection.

### Reopen a precreated model

Choose **Open > Head model folder** in the header and select an `m2m_SUBJECT` directory. It must contain `T1.nii.gz` (or `T1.nii`), `final_tissues.nii.gz`, and the subject's `.msh` file. If no matching subject filename exists, there must be exactly one `.msh` file. `final_tissues_LUT.txt` and the HTML report are optional. Missing or ambiguous required assets produce an error and clear the previous model.

The same button opens a folder exported by [`tools/headmodel`](../headmodel/README.md), recognized by its `model.json`. Such a folder must pass `verify_model` first; a failed check refuses the model and clears the view. Its face-coverage status and warnings stay visible beside the 3D view. SimNIBS and project label numbers mean different tissues, so the viewer finds head and brain surfaces by role rather than by number.

**Export > Head model** turns the open SimNIBS folder, a T1 with loaded project labels, or an E1 prediction whose MRI and prediction headers state their units, into a new exported folder and opens it. An E1 import that relies on **Open > Segmentation units > Assume mm** is not exported, because the export reads both files under the coordinate contract; the status line says so. Name a new folder outside any Git checkout. SimNIBS labels use the mapping proposed in EXP-002, which is not accepted.

MRI, segmentation, and tagged mesh surfaces are read in the background. The lookup table supplies tissue names and colors for both the slice overlays and 3D controls; absent names stay numeric. **Open model report** opens the selected folder's report without needing a processing job in this session.

Select **3D view** to rotate with left drag, pan with Shift-drag, and zoom with the wheel. Each surface has visibility and opacity controls. The initial view shows gray matter with transparent scalp where those tags exist. **Brain** and **Head (skin)** are tissue presets. **Reset camera** above the canvas restores orientation and framing while keeping the visible layers. Check a tissue to enable its opacity control. Tap the track, drag its handle or use arrow keys to adjust the value. Scrolling over a sidebar setting moves the panel without editing slider, number or closed dropdown values. During a drag the preview uses simpler transparency. Release the handle to restore full rendering. **Hide panel** expands the canvas. The header offers **Dark mode** and **Full screen** (F11, Esc to exit) in both workspaces. In Physician, **Review** groups results, saved views and reports. The orientation cube labels R/L, A/P, and S/I.

**Show MRI slice planes** places the three current MRI slices into the same physical coordinate system as the mesh. Slice positions and contrast follow the inspection tab's controls. Original mesh node coordinates are retained in subject-world millimeters; the MRI affine places the image planes. No additional mesh transform, smoothing, decimation, or registration is applied. Visual checks remain necessary; bounding-box overlap alone does not establish anatomical alignment.

### Study guide

In **3D view > Study guide**, select one of five examples. The guide loads DKT31 on supported E5 results and focuses on the estimated parcel. Missing or hidden parcels are reported.

| Example | Anatomical region shown on E5 |
| --- | --- |
| Aphasia | Right pars triangularis |
| Depression | Left rostral middle frontal gyrus |
| Speech production | Left pars opercularis |
| Motor function | Left precentral gyrus |
| Sensory function | Left postcentral gyrus |

The last three examples use the left hemisphere for illustration. A parcel cannot establish language dominance or locate individual hand or finger representations. Click inside the bright parcel to add your own point to Anatomy review. E5 has no geometric reference or distance comparison. The exercise is for anatomy review only.

In **Brain regions**, list colors follow the surface palette. Gray indicates unlabeled areas in atlas mode. With target highlighting on, gray also covers regions outside the red M1 and orange approximate DLPFC groups.

For a template exercise, open the MNI152 example. Choose **DK40** or **a2009s**, then any of the five examples. If the atlas is off, choosing an example loads DK40. The guide highlights the corresponding parcel. The a2009s depression example covers a broader middle frontal region, so the two atlases have different geometric references. Other models remain in reading mode. Use **How was this region chosen?** for sources.

On MNI152, click inside the bright region. The white dot is a manual preview. **Compare with example** optionally projects a gold ring over the in-label vertex nearest its mean. **Add to Anatomy review** adds only the manual point to the in-memory review and opens it immediately. The example label and straight-line distance to the geometric reference are included in JSON and PDF even if you skip the comparison. Choose **Show MRI** to check the point, add a note and press **Save point**. The reference is a geometric example without clinical validation. For unrestricted measurements start with **Anatomy review** directly. See the [Turkish worksheet](../../docs/Anatomik_Hedef_Arastirma_Rehberi.md).

### Anatomy review

1. Use **Open > Head model folder** with a compatible model, such as the MNI152 example below. In **3D view**, select **Anatomy review**. In **Brain regions**, choose a cortical atlas. **Off** restores the tissue view. DK40 provides broader regions and a2009s offers finer subdivisions.
2. Click the cortex and press **Add point** for a surface position. Select a name and press **Add region** for its vertex mean, which can lie outside the surface. Green checks control visibility. **Show MRI** opens three linked slices. Gold rings mark the nearest display voxel. Moving away from that slice hides the ring. Positions outside the display grid have no slice marker.
3. Add another entry to show the straight distance to the previous one. Switch projected lines on or off under **Review tools**. Lines can appear over occluding tissue. They do not trace the surface. A selected surface marker is gold and other surface markers are cyan.
4. Estimated surface area uses the current mesh. Each triangle contributes one third of its area to each corner. The comparison uses the opposite hemisphere only for a unique matching atlas name. Values can vary with mesh resolution, surface smoothing and label boundaries. E4 outputs are unvalidated estimates.
5. Select an entry to edit its note. Avoid identifying information. **Review tools** provides undo and redo for the last 30 changes, and can clear all entries. **Remove** deletes the selected entry. The review holds up to 1,000 entries.
6. Switching atlases keeps separate entries for each map in the current model. In Physician, **Save point** saves the point and its note together with the whole view. **Save view** also includes confirmed entries across atlases, even when the atlas is off. Name the view on first save. Reopen it via **Open saved study** or the same head model folder. In Technical Team, **Save point** writes the selected entry to JSON. Use **Export > Anatomy review (JSON)** for all entries of the current atlas before changing model or surface detail. Use **Review tools > Open saved review** on the same model and atlas. The v3 file checks surface geometry, labels, source image grid, units and atlas, and recalculates measurements. This verifies compatibility, not patient identity. Earlier exports lack the model fingerprint and cannot be reopened here. A successful import replaces the current entries and can be undone.
7. **Export > Anatomy report (PDF)** lists model RAS coordinates, area estimates, distance to the preceding entry (**Previous**), distance to the geometric example for guided points (**Reference**), source, method, UTC time and notes. A dash indicates no comparison. Short tables include three projections. Export with Anatomy review visible in 3D to include the current rendered view. Files can contain sensitive notes, geometry and images. This is an anatomical demonstration without functional inference or clinical targeting.

### Explore an atlas

From Physician, choose **Open existing head model…** and select the complete model folder. In Technical Team, choose **Open > Head model folder**. Opening only the T1 image does not load its surfaces.

1. Choose **3D view → Tissues → Brain** for an unobstructed view.
2. In **Brain regions**, select **DK40** (34 regions per side) or **a2009s** (74 per side). These atlases ship with the app. A compatible SimNIBS installation can also supply HCP-MMP1. A surface-based model needs registered sphere and pial files for both hemispheres. E4 provides a predicted DK40 preview. E5 offers DKT31 for both workspaces.
3. Filter the list with **Both**, **Left** or **Right**. Search by side, label or group, for example `left M1`. Hover over a name for the original atlas label. Select the name to highlight a region. Clicking the cortex also marks the point and locates the row. Dragging rotates the model. The temporary highlight is excluded from saved views.
4. **Center region** centers the selected region while preserving viewing direction. **Dim other regions** is temporary. **Show only this** hides the other atlas regions on both sides. Choose **Show all regions** to display the entire atlas again. Use the checkboxes for visibility. **Show all regions** and **Hide all regions** apply to the whole atlas even during search. **Highlight M1 and approximate DLPFC** colors the corresponding groups red and orange. These are display aids without clinical target validation.
5. The atlas replaces the overlapping brain layer. **Off** removes the atlas and restores that layer if it was previously visible. See the [region mapping guide](../brain_regions/README.md).

To preload an existing model without starting CHARM:

```bash
tools/mri_prototype/.venv/bin/python tools/mri_prototype/technical.py --model /path/to/m2m_SUBJECT
```

Loading and resampling run in a background thread. Import controls are disabled during loading or processing; slice and contrast controls remain available. Closing during image loading asks you to wait for loading to finish. Closing during a CHARM run retains the existing confirmation/cancellation behavior. No reconstruction starts automatically, and original MRI/label files are never written.

### Open a saved segmentation

1. Start the Workbench using the command above. If its environment predates this extension, install the updated requirements first; E1 surfaces need `scikit-image==0.26.0`.
2. Click **Open > Saved segmentation** in the header. Choose the source T1 MRI, then its matching saved prediction (`.nii` or `.nii.gz`). Select the corresponding subject's prediction from `fold_0/validation/`, or an output from a completed inference run. This action reads a prediction; it does not run the neural network.
3. Original E1 handoff MRIs have unknown header units. For those originals only, explicitly enable **Open > Segmentation units > Assume mm** before importing if using the handoff's millimetre assumption. It is off by default, applies only to this E1 import, and never rewrites headers. The metadata and 3D view state that units are assumed and physical scale is unverified. Later team-prepared copies with explicit units need no opt-in. Ordinary MRI and SimNIBS imports remain strict.
4. Inspect the three slice overlays, then select **3D view**. Rotate, zoom, change tissue visibility/opacity, choose **Brain** or **Head (skin)**, and optionally show the linked MRI slice planes.

E1 IDs are **1 skin / 2 skull / 3 CSF / 4 gray matter / 5 white matter**. These differ from SimNIBS IDs; names, colors and presets switch with the imported source. The prediction must contain nonempty integer IDs 0–5 and match the original MRI's shape and affine after unit normalization. Different grids are rejected, not registered. Matching metadata does not prove subject identity or anatomical accuracy.

The shared marching-cubes extractor uses the prediction's original affine for surface placement and bounded, approximate geometry (at most 360,000 triangles). The summary states the display sampling step. Source labels and scores are unchanged. These surfaces need no `.msh` conversion and are **not** a simulation-ready tetrahedral FEM mesh. Loading a new input that fails clears the previous scene; canceling a file picker leaves it unchanged.

The header import action displays a completed prediction. To generate a new one, open **AI segmentation**: select the inference Python, trusted model folder, MRI and output parent, then click **Create E1 segmentation**. Successful new output opens automatically in 2D/3D. See the [desktop inference guide](INFERENCE.md) for setup, cancellation, provenance and checks. The existing K3 import/export workflow is preserved; training and model weights remain outside the desktop environment in the [E1 handoff](../e1_training/HANDOFF.md).

### Inspect a processed functional map

1. In **Technical Team → Inspect MRI**, open the reference T1 NIfTI.
2. Click **Add functional map…** and select a processed 3D NIfTI already aligned and exported on that T1's source voxel grid. Use images from the same subject and check the overlay in all three planes.
3. Orange shows positive values and blue shows negative values. **Min. magnitude** filters by absolute value as a percentage of the map's displayed peak. **Functional map opacity** controls visibility. If tissue labels are already displayed, their opacity can be adjusted independently.

The import requires explicit spatial units and a coded spatial transform. It checks the source dimensions and compares world coordinates at all eight grid corners within 0.01 mm. These checks establish grid compatibility. Confirm subject identity and anatomical alignment separately. The T1 and map files are read only. The map is removed when another MRI is opened.

This workflow displays a supplied activation or connectivity map. Upstream processing, registration, and functional target validation are separate steps. For initial data intake, request the matching T1, the processed 3D map, and a description of its task or connectivity seed, value scale, and registration.

## Geometry and validation

- Failed image/model loads and exports show a persistent error banner above the
  tabs, with error details and a recovery action. MRI failures identify the accepted
  NIfTI input and keep Open MRI available after the worker finishes. Starting a
  new operation clears the banner; canceling a file picker leaves it unchanged.
- Supports real numeric, finite 3D `.nii`/`.nii.gz` volumes with coded qform/sform and explicit mm, meter, or micron spatial units. Trailing singleton dimensions are accepted (as used by supplied SimNIBS labels); multi-volume 4D data is rejected. Unsupported or malformed data produces an inline error. A failed MRI replacement clears the old preview.
- Unit normalization and orientation changes affect the in-memory display only. Source geometry is retained. Axis permutations/flips use NiBabel; oblique/sheared scans are resampled linearly to an axis-aligned RAS display grid.
- Labels must be non-negative integer IDs up to 65535, with 1–256 foreground classes. They are resampled by affine using nearest-neighbor interpolation, preserving discrete IDs. Nonoverlapping/empty overlays are rejected.
- Matching header coordinates does **not** prove the same patient or anatomically correct registration. Confirm the subject and inspect boundaries. The tool does not register arbitrary scans or assess anatomical quality. The optional T2 input is passed to CHARM; this prototype previews T1 only.
- Source and resampled volumes are each limited to 128 million voxels. Several arrays can coexist during loading; allow memory beyond the approximately 512 MB float32 volume size at that limit.
- Model import reads tagged triangles from Gmsh files, including SimNIBS binary version 2.2. Tetrahedra are not rendered, and missing triangle tags are rejected. Surface tags `1000 + tissue ID` use the corresponding lookup-table entry; other tags remain explicit. At most 256 surface groups and mesh files up to 1 GB are accepted. Whole-mesh parsing and rendering can consume several times the input file size in memory.

## Checks

```bash
tools/mri_prototype/.venv/bin/python -m unittest discover -s tools/mri_prototype -v
```

The checks use asymmetric synthetic volumes for left/right and plane orientation, permuted anisotropic axes, oblique resampling, unit conversion, affine-aware discrete overlays, rejected inputs, stale-preview clearing, and a complete stand-in CHARM/automatic-model workflow. Binary Gmsh fixtures check unchanged mesh coordinates, tissue tags, lookup tables, missing/ambiguous assets, and reopening without processing. These checks avoid creating an OpenGL window and do not execute real CHARM. On Windows use the environment's `Scripts/python.exe` as above.

For an explicit native graphics check, supply an existing model directory:

```bash
tools/mri_prototype/.venv/bin/python tools/mri_prototype/check_3d.py /path/to/m2m_SUBJECT
```

This first measures where a single bright voxel lands in an orthographic render of its MRI plane, then opens and closes a native window and checks rendered geometry, mouse rotation, tissue visibility/opacity, linked MRI-plane bounds, and reopening. It never starts CHARM. Optional `--screenshots /path/to/local/review` saves inspection images; keep those outside Git. Run this check in a normal desktop session with graphics access, not the Qt offscreen platform.

`--smoke-test` opens the window and exits once any requested preload finishes. For example:

```bash
tools/mri_prototype/.venv/bin/python tools/mri_prototype/technical.py --ernie --smoke-test
```

Initial slice-only prototype observations on 2026-11-02 on the development Apple Silicon Mac:

- All 12 prototype checks passed, including changed-input gating and closing during an image load. The existing launcher suite passed 19 checks with one native Windows check skipped.
- The public Ernie T1 loaded as a 256 × 256 × 208 source volume with PSR source axes. Its RAS display and the separately loaded, supplied Ernie tissue labels rendered in all three views. This is supplied-example inspection, not a new reconstruction.
- The native macOS `--ernie --smoke-test` exited successfully. Inspection screenshots were also reviewed from offscreen rendering.
- The isolated environment used Python 3.14.7, PySide6 Essentials 6.12.0, NiBabel 5.4.2, NumPy 2.5.4, and SciPy 1.18.1. These checks do not establish Windows behavior or anatomical accuracy.

Embedded 3D extension observations on the same date:

- All 18 prototype checks passed. The native `check_3d.py` passed on the completed November 2 Ernie reconstruction: 10 surfaces and 1,160,466 triangles. It verified mesh/actor bounds, mouse rotation, tissue controls, MRI-plane bounds/position linkage, and reopening in an existing renderer.
- The model folder's MRI, generated labels, subject mesh, lookup table, and report loaded without rerunning CHARM. Native inspection screenshots were reviewed. This demonstrates viewing that existing reconstruction; it does not establish anatomical accuracy or a new reconstruction through the extended prototype.
- The environment additionally used meshio 5.3.5, VTK 9.7.1, and PyVistaQt 0.13.1. Native Windows rendering, packaged installers, and broad hardware compatibility remain unverified.

Windows observations on 2026-11-02 on an NVIDIA RTX 4070 SUPER, with Python 3.13.1 and VTK 9.7.1:

- All 26 prototype checks passed. `check_3d.py` passed natively on the supplied Ernie folder and on a project export built from its labels. Screenshots of the export were reviewed by the agent running the check, not by a clinician.
- Opening an exported Ernie model includes verification, which took about 10 seconds. This demonstrates viewing on Windows, not anatomical accuracy. Packaged installers and other graphics hardware remain unverified.
- After merging the E1 display on 2026-11-03, all 38 prototype checks passed on Windows, and `check_3d.py` passed natively for a SimNIBS folder, a project export, and the E1 path. The E1 run used fresh Ernie labels mapped to the project schema as a stand-in prediction, with stated millimetre units; no real E1 prediction was available on this machine.

- On 2026-11-03 (K3), E1 predictions with stated units became exportable; all 64 prototype checks passed on Windows, including two new export checks on a synthetic prediction. No real E1 prediction was exported on this machine.

E1 desktop extension observations on 2026-11-03:

- All 29 prototype checks passed, including ten new E1 checks and a SimNIBS/E1 switching regression. The E1 tool suite passed 37 checks; CHARM passed 19 with one native Windows check skipped.
- The native check below passed on the original GU011 MRI and its recorded prediction, using explicit `--assume-mm`. Five surfaces / 348,104 triangles rendered. Actor bounds, mouse rotation, visibility/opacity, linked MRI planes and reopening passed; screenshots were inspected. Source MRI/prediction hashes remained unchanged.
- The native macOS environment added scikit-image 0.26.0. NumPy 2.5 emits dependency deprecation warnings during marching cubes; the display checks still passed. Windows rendering and anatomical/physical-scale validation are not established.

```bash
tools/mri_prototype/.venv/bin/python tools/mri_prototype/check_3d.py \
  --e1-mri /outside/git/GU011_0000.nii.gz \
  --e1-prediction /outside/git/GU011.nii \
  --assume-mm --screenshots /outside/git/e1-desktop-review
```

`--assume-mm` explicitly opts into the provisional original-handoff assumption; omit it for inputs with known units. The check opens and closes a native window and never runs the model.

## Prototype boundaries

No DICOM conversion, editing, measurements, model training, automatic QC, electric-field display, coil placement, or installer is included. The embedded viewer displays existing SimNIBS surfaces or display surfaces extracted from E1 predictions; it does not reproduce the full SimNIBS simulation interface. Windows execution and a new full CHARM reconstruction through this prototype require separate checks; supplied Ernie segmentation files are example data, not new reconstruction evidence.

Dependencies and interfaces: [NiBabel processing](https://nipy.org/nibabel/reference/nibabel.processing.html), [Qt for Python](https://doc.qt.io/qtforpython-6/), [PyVistaQt framebuffer adapter](https://github.com/pyvista/pyvistaqt/blob/main/pyvistaqt/rwi.py), [SimNIBS coordinates](https://simnibs.github.io/simnibs/build/html/documentation/coordinates.html), [surface numbering](https://simnibs.github.io/simnibs/build/html/tutorial/visualization.html), and [existing CHARM launcher](../charm_gui/README.md).
