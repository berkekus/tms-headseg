---
type: Experiment
title: Current Workbench Interface Demo Video
description: Reproducible native interface capture and a Turkish-captioned product demonstration using an existing public Ernie E2 result.
status: completed
experiment_state: completed_demo_export
---

# Current Workbench Interface Demo Video

## Extended Turkish introduction, 2026-12-16

The new local cut `outputs/demo-voice-tr/MRI_Workbench_Tanitim_TR.mp4` combines the current MNI152 capture below with new sign-up, sign-in, MR, tissue, surface, atlas, study reopening and Technical Team captures. It uses the existing Ernie E2 prediction and a separate MNI152 atlas model. No new inference, CHARM reconstruction or model training ran. Both entries matched after reopening the named view. The recording is edited, with automated input, chapter captions and an overlaid cursor.

Microsoft Emel Neural synthesized the Turkish script. Only narration text was submitted for speech synthesis. The local edit shortened extended pauses and normalized volume. FFmpeg decoded all 6,090 frames with Turkish AAC audio at 48 kHz. The file has 14 chapters, 1920 × 1080 at 24 fps and a duration of 253.80 seconds. The separate subtitle file is `Tam_TR.srt`. Listening checks sampled the introduction and the MR section. User assessment of voice quality is pending.

## New narrated atlas walkthrough, 2026-12-16

A separate local cut in `outputs/demo-voice-tr/MRI_Workbench_TR.mp4` uses fresh application window captures, a temporary Physician account and the MNI152 example. It shows DK40 and a2009s, the aphasia exercise, two manual points, linked MRI slices, note and view saving and the resulting PDF. Reopening the study reproduced both entries. No new segmentation or clinical validation was performed.

The edit combines captured states and a rotation sequence with a pointer overlay, a magnified comparison and Turkish narration from the local Microsoft Tolga voice. File and naming dialogs were automated. FFmpeg decoded 2,899 frames at 1920 × 1080 and 24 fps, with 48 kHz AAC audio over 120.80 seconds. The subtitle transcript is available separately as `Anlatim.srt`. The November recording was left intact.

## Resumed interrupted export and delivered version 6

The user requested immediate continuation of the interrupted video production. The local MP4 was only 9,885,184 bytes and no capture process remained; the prior version-5 record below describes the earlier durable artifact. Re-ran the existing `physician_slow_mouse.py` without changing application source or the established sequence. Registration, matching MRI/result identity and exact saved-view restoration assertions passed. The completed export is **111.6833333 s, 1440 x 960, 60 fps**, **35,175,787 bytes**, SHA-256 `55cf66e2cf29d4f481033b5f801af565d7b7d271b74dbcf49ab454348ca1e3fe`. `verify_physician_final.py` decoded all **6,701 frames**, last timestamp 111.6666666 s. A decoded progress frame was visually inspected. The same persistent item was successfully replaced as **version 6**. Primary captions are Turkish; two brief progress detail captions remain English. The prior same-MRI E2 replay provenance and absence of new inference remain unchanged. User acceptance is not yet recorded.

## Build, segmentation progress, and automatic 3D opening

The user asked for the Physician's new-study path to click **Build 3D view**, show segmentation progress to completion, and continue into the 3D result without opening that E2 result from **Open saved study**. The video retains the two-minute limit, slower cursor, registration/sign-in, 3D settings, colored Brain regions, and view save/resume.

The current writable roots did not provide an output folder that both avoids the repository `.git` guard and can be written by the app. `C:/workspace` creation was denied by the host ACL, and the authorized temporary root has a `.git` ancestor. The app's guard was preserved and no new inference was started. Instead, the capture replays a previously completed E2 run for the **exact same Ernie T1 MRI** that is opened in the new study. The run record reports completion in **147.385 s (2:27)**, CPU, no TTA; its report records **125.031 s prediction time**. The source MRI SHA-256 is `27e33241fc7c44b42dd63d613e81cadaefdfad271fd7e844fea71d0db75942ad`; the result SHA-256 is `dd310cffb37f9ab694e69bb7fafc67fb98090084ce6c0b5ce682f15637e1b6de`.

The visible progress values come from that run's saved launcher log: 8/27 at 00:33, 18/27 at 01:14, 26/27 at 01:48, and 27/27 at 01:52; the desktop record supplies the 02:27 total. The wait is explicitly marked as shortened. In this capture, the Build button's signal is routed to a demo-only replay and the exact-matching existing prediction is loaded into the active study with the normal result loader. Thus the interface shows the real workflow and a real matching completed result, but the displayed progress is a replay, not a new live inference. The E2 result does **not** come from Open saved study. That action remains later only for the atlas-compatible MNI152 example used by Brain regions.

**Verified artifact:** `outputs/demo-video-20261120/MRI_Workbench_Physician_Slow_Mouse_60fps_TR.mp4`, **111.6833333 s**, 1440 x 960 / 60 fps, silent H.264; **35,210,696 bytes**, SHA-256 `5463f8baba5a79fed24ccf476d901782aecf9fb28bc24d7b5fc836f14743485b`. Windows Media Foundation decoded all **6,701 frames**; last timestamp 111.6666666 s. Registration, new-study source identity, exact E2 prediction identity, atlas interactions, and exact saved-view restoration assertions passed. Progress, completion and result-open frames at 15-20 s were visually inspected. Turkish progress captions are finalized in this render; the sequence and timings are unchanged. The same Library item is now **version 5**. `physician-slow-mouse-manifest.json` records run provenance and compressed timing. No application source, production profile, training, or new inference was changed or run.

## Accepted flow; slower mouse revision

The user explicitly chose the 60 fps Physician video for use and requested only somewhat slower mouse movements. The follow-up keeps the same scene sequence, captions, controls and data examples. Cursor travel between controls now takes **0.55 s instead of 0.35 s**; 3D drag gestures last **15% longer**. Other intentional holds and demonstrations retain their prior timing. The genuine 60 fps capture was regenerated with `physician_slow_mouse.py`, prepared by `make_slow_cursor.py`, under `outputs/demo-video-20261120/`. Disposable study identifiers were regenerated; application source and production profiles were unchanged.

The resulting `MRI_Workbench_Physician_Slow_Mouse_60fps_TR.mp4` is **112.0333333 seconds**, 1440 x 960, 60 fps, silent H.264; **35,390,531 bytes**, SHA-256 `3eeb1c073822911d302a4125e92b148326095c506a52954ef6cc67c5dde2c17a`. All **6,722 frames decoded**, with 60/1 frame rate and last timestamp 112.0166666 s. Native registration, study, atlas and exact saved-view restoration checks passed again. The movie remains under the user's two-minute limit. The same persistent video was replaced successfully as **version 3**. `physician-slow-mouse-manifest.json` records the changed timing parameters. No new inference or training occurred.

## Local reference obtained and Physician-flow revision

The user supplied the explicit local path `C:/Users/user/Downloads/mri-workbench-save-and-resume-smooth.mp4` and clarified that both new-study and saved-study flows should be shown as a Physician walkthrough. The file was successfully decoded locally: **1440 x 960, 60 fps, 7,404 frames**, last timestamp 123.3833333 s; 12,077,038 bytes, SHA-256 `3376bab94bf75529c70d0f234e0020f70b7b5ff2e024c2e61f2da5118220d291`. Its sampled scenes show workspace/sign-in, new MRI, illustrative preparation, 3D/tissue controls, opening a different saved head model, colored atlas regions, saving a named view and reopening it. The supplied reference is visibly labeled **Design concept / Illustrative data**; it is a style/sequence reference, not new evidence of application execution. Registration is the user's additional explicit requirement.

`physician_flow.py` produced a replacement from the actual Qt/VTK application at 1440 x 960 / 60 fps, using the reference's full-interface and white numbered-footer format. It creates and signs into a disposable local Physician account, opens a real public Ernie MRI in a new study, then opens an existing E2 result. The Build 3D button is described but no new inference is represented as completed: two attempts failed at preflight because `C:/workspace` could not be created, and the alternate temporary directory falls under a home directory with a `.git` ancestor. The application guard was preserved and source was not changed. Those failed attempts were discarded; the final capture explicitly says it uses the existing E2 result. No inference process started in those attempts.

The revision retains real 3D/tissue/surface interactions and adds an actual saved-study dialog to open the atlas-compatible MNI152 model, then named-view saving and reopening. It uses intermediate cursor/scroll/camera frames and brief transitions rather than increasing the old 12 fps container's nominal frame rate. The actual `Cortical review` save/reopen sequence passed exact equality of the full view-state dictionary, including camera, tissues, atlas, slice positions and display settings. No claim of unscripted OS input certification or clinical validation is implied.

**Verified final artifact:** `outputs/demo-video-20261120/MRI_Workbench_Physician_Flow_60fps_TR.mp4`, 97.7833333 seconds, 1440 x 960, 60 fps, silent H.264; **32,287,615 bytes**, SHA-256 `0a8ec6ce95a86dc0b240e236e50289a196b66ad88e02e20594678f9e28a09802`. The Windows decoder confirmed 60/1 frame rate and decoded all **5,867 frames**, ending at 97.7666666 seconds. Decoded samples at 0, 2, 5, 7, 9, 12, 15, 20, 35, 50, 65, 80 and 90 seconds were extracted; registration, new-study entry, a saved-study transition, raw smoothing and the final restored view were visually inspected. The persistent video was replaced successfully as **version 2** of the same Library identity. User acceptance of this revision remains pending. The six sections are account registration/sign-in, new study, MRI/3D inspection, saved study, Brain regions, and save/resume. No application source, training or production account was changed.

## Pending revision: reference-video flow and smoother motion

The user subsequently confirmed that using the real application interface was good, but requested the supplied video's flow and fluidity, including registration and sign-in. The earlier requirement of at most two minutes, emphasis on 3D controls, and colored Brain regions remains in force. The current 12 fps walkthrough is not the final requested revision.

Resolved the supplied `mri-workbench-save-and-resume-smooth.mp4`, Library ID `libfile_6ea0fbc1b1508191bcdffc9c9918bcd2`, backing file `file_00000000fabc8210b2189b9edc3f6e7c`, 12,077,038 bytes. The authorized materialization helper failed with `download failed: DNS`; the content-read route returned no readable video content. **The reference has not been viewed**, so its exact scene order and frame rate are unknown. No replacement has been produced for this latest request. Obtain an accessible attachment or the user's explicit local file path before claiming to match its flow. Plan to retain the actual UI, add the demonstrated account flow in an isolated demo profile, and render motion at a higher genuine frame rate rather than claiming repeated 12 fps frames remove stutter.

## User-requested revision: click walkthrough and colored brain regions

The user rejected the initial promotional edit as a mismatch. They requested at most two minutes showing mouse actions and their consequences, with emphasis on 3D settings and colored Brain regions. The initial artifact below is retained as production history, not an accepted deliverable.

The replacement is `outputs/demo-video-20261120/MRI_Workbench_Adim_Adim_TR.mp4`: **73.75 seconds, 1920 x 1080, 12 fps, H.264, silent**, 15,496,816 bytes; SHA-256 `9b8328521ed70a73d97ea22520dae31749f4a984c50efe99acf06134501b3f69`. All **885 frames** decoded through Windows Media Foundation, ending at 73.6666666 seconds. Decoded sample frames were extracted at 0, 5, 12, 20, 35, 48, 60 and 70 seconds. Native captures of opacity, raw smoothing, region identification and target coloring were inspected.

The new edit shows the full interface with an instructional cursor and yellow click ring at event coordinates. `walkthrough.py` drives actual Qt widget events and VTK interaction handlers, rather than recording an unscripted operating-system mouse session. It shows saved-study opening, overlay on/off, slice changes, 3D navigation, Brain/Head presets, tissue visibility and opacity, camera reset, MRI planes, 4/1-voxel detail, and smoothing 0.00/0.50 with Apply. Rendering waits are cut and explicitly labeled. The E2 label hash still matches the original input above.

For colored regions, the film explicitly switches to the existing public **MNI152 SimNIBS model**, `C:/Users/user/Downloads/simnibs4_examples/m2m_MNI152`. It has compatible pial/registered-sphere files; the supplied Ernie example has central surfaces but lacks pial surfaces, and E2-only results do not support atlas coloring. No surfaces were invented or copied between subjects. The application mapped DK40 (68 regions) and a2009s (148 regions), displayed a picked **Right parsopercularis** region, changed region visibility, and toggled M1/red and approximate DLPFC/orange highlighting. The approximate nature of the DLPFC group appears in the caption. No new CHARM run, model inference or training was started.

Capture attempts initially clicked whitespace in stretched checkboxes and failed to name a picked cortex point with synthetic viewport events. The helper was corrected to click the checkbox indicator, scroll controls into view and require a named pick before invoking the existing press/release handlers. Final assertions passed for loaded E2/atlases, visible brain tissue, named cortex picking and region hiding. This establishes scripted demonstration behavior, not a separate certification of native OS input delivery.

The revised MP4 replaced the earlier persistent file as version 1, preserving its identity and version history. `walkthrough-manifest.json` records duration, event coordinates, model source and omitted waits. Application source and production account settings remain unchanged. User acceptance of the replacement is pending.

## User direction and scope

On 2026-11-20, the user requested a demonstration video introducing the current application interface. Created a **73-second, 1920 x 1080, 24 fps H.264 MP4**, with Turkish captions and no audio. This is a product demonstration, not a new inference run, accuracy measurement or clinical validation.

The filmed checkout was `cfa29c8a087cf45a51fbae0c5659918173ecbf8b`. Application source, model configuration, weights and production accounts were not changed. No commit or push was requested or performed. A separate generated demo profile contains demonstration accounts, a link to the existing public-data result and a programmatically saved `Brain overview` view; this is not evidence of a human review.

## Actual inputs

- MRI: public SimNIBS `org/ernie_T1.nii.gz`, SHA-256 `27e33241fc7c44b42dd63d613e81cadaefdfad271fd7e844fea71d0db75942ad`.
- Existing E2 result: `C:/Projects/tms-demo/e2_20261112T193613Z_2f4f30f2/prediction.nii.gz`, SHA-256 `dd310cffb37f9ab694e69bb7fafc67fb98090084ce6c0b5ce682f15637e1b6de`.
- That result's existing `status.json` reports completed CPU prediction with no TTA. Its recorded 125.031 s prediction timing belongs to the earlier run and was not remeasured for this video.
- Native surface settings are **1 voxel / smoothing 0.50**. The video does not show E3 execution or start CHARM, inference or training.

## Capture and edit

Generated work is under ignored `outputs/demo-video-20261120/`. The capture program instantiates the actual `SignIn`, `Window`, `PhysicianWorkspace`, slice widgets and VTK renderer through application APIs, as used by the existing native checks. It does not substitute a redesigned interface or inject operating-system input. Real slice changes and VTK camera rotations were rendered into **214 native PNG frames**. The captured widget images are 1800 x 1013 pixels at the workstation's display scaling.

The film covers workspace selection, starting a study, three-plane MRI inspection, the existing E2 tissue overlay, 3D viewing, brain rotation, Brain/Head presets, linked MRI planes and a saved named view. Intro/outro graphics and captions are editorial additions. A transition explicitly states that an existing E2 result is being opened and its processing wait is omitted. No processing speed or accuracy claim is made.

Initial desktop-control discovery worked, but input calls failed with changing-window/geometry errors; capture therefore used the application's own rendering APIs. In the first direct fixture callback, the MRI home panel remained selected because the normal post-load control refresh had been omitted. The MR sequence was recaptured with `update_controls()`. A final manifest serialization initially used `Window.width()`, shadowed by the app's contrast control; the helper was corrected to `size().width()`. All required captures were already present, and the input-equality assertion had passed. These are capture-helper issues, not inferred application failures.

Reproduction commands from the repository root, using the installed GUI environment:

```powershell
& tools/mri_prototype/.venv/Scripts/python.exe outputs/demo-video-20261120/launch_demo.py welcome
& tools/mri_prototype/.venv/Scripts/python.exe outputs/demo-video-20261120/capture_demo.py
& tools/mri_prototype/.venv/Scripts/python.exe outputs/demo-video-20261120/render_video.py
& tools/mri_prototype/.venv/Scripts/python.exe outputs/demo-video-20261120/verify_video.py C:/Projects/tms-headseg/outputs/demo-video-20261120/MRI_Workbench_Demo_TR.mp4
```

The launcher initializes only its isolated profile and links the already existing MRI/prediction; it does not sign into or change an existing user profile. Capture/edit scripts and manifests are generated local artifacts, outside tracked application code.

## Verified deliverable

- [Local MP4](../../outputs/demo-video-20261120/MRI_Workbench_Demo_TR.mp4): **22,717,767 bytes**.
- SHA-256: `08f034515321e4c9e5919c9b673d2a1dce33f8c1aeff688461acabe63ed597a1`.
- Windows Media Foundation encoded the video. Its source-reader decoder subsequently decoded **all 1,752 frames**, at 1920 x 1080; last frame timestamp **72.9583333 s**, consistent with a 73-second 24 fps timeline.
- Decoded frames at 0, 5, 12, 20, 35, 48, 60 and 70 seconds were extracted. The layout, Turkish text, MRI view and MRI-plane scene were visually inspected, including decoded frames. This verifies export/readability, not universal player compatibility.
- MRI and prediction SHA-256 values were unchanged across the capture. No new scientific results were produced.
- The finished MP4 was saved successfully as a persistent user deliverable. User acceptance of the edit is not yet recorded.

The generated directory also contains `capture-manifest.json`, `edit-manifest.json`, a poster, source frames and the helper scripts. Its relative links require these ignored local outputs; they are not included in a fresh clone. No regression suite was rerun because application source was unchanged.
