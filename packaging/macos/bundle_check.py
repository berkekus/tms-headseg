"""Additional checks for the packaged app's existing --smoke-test mode."""
from pathlib import Path
from tempfile import TemporaryDirectory


def check(app, window_type):
    import os
    expected = os.environ.get("WORKBENCH_EXPECTED_VERSION")
    if expected and app.applicationVersion() != expected:
        raise RuntimeError("The update checker version differs from the installer")
    import nibabel as nib
    import numpy as np
    from brain_regions.regions import load_template
    from pyvistaqt.rwi import QVTKRenderWindowInteractor
    from vtkmodules.vtkFiltersSources import vtkSphereSource
    from visual_theme import ASSETS
    from volume import load_functional_map, load_volume

    if not (ASSETS / "check.svg").is_file() or not QVTKRenderWindowInteractor:
        raise RuntimeError("Missing desktop resources")
    for hemisphere in ("lh", "rh"):
        for atlas in ("DK40", "a2009s"):
            load_template(hemisphere, atlas)
    sphere = vtkSphereSource()
    sphere.Update()
    if not sphere.GetOutput().GetNumberOfPoints():
        raise RuntimeError("VTK geometry unavailable")
    with TemporaryDirectory() as folder:
        t1, overlay = Path(folder) / "t1.nii", Path(folder) / "map.nii"
        data = np.arange(512, dtype=np.float32).reshape(8, 8, 8)
        for path, values in ((t1, data), (overlay, data - 256)):
            image = nib.Nifti1Image(values, np.eye(4))
            image.header.set_xyzt_units("mm")
            nib.save(image, path)
        if load_functional_map(overlay, load_volume(t1)).peak != 256:
            raise RuntimeError("Functional overlay check failed")
    from importlib.util import find_spec
    from workspace_store import WorkspaceStore
    from localization import language, localize, use_language
    for name in ("technical", "batch_panel", "batch_runner", "inference_panel"):
        if find_spec(name) is not None:
            raise RuntimeError(f"Development module included in installer: {name}")
    with TemporaryDirectory() as folder:
        window = window_type(WorkspaceStore(folder))
        window.show()
        app.processEvents()
        if window.physician is None or window.tabs.count() != 2 or hasattr(window, "batch") or hasattr(window, "start_job"):
            raise RuntimeError("Expected only the study viewer")
        if expected and window.inference.experiment != "E5":
            raise RuntimeError("Standard must use bundled E5")
        original = language()
        try:
            use_language("tr")
            localize(window)
            if (window.open_files.text() != "Aç" or window.physician.build_button.text() != "3B model oluştur"
                    or not getattr(app, "_workbench_translator", None)):
                raise RuntimeError("Turkish Workbench or Qt translations missing")
        finally:
            use_language(original)
            window.close()
    print("Bundle checks passed", flush=True)
