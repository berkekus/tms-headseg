"""Additional checks for the packaged app's existing --smoke-test mode."""
from pathlib import Path
from tempfile import TemporaryDirectory


def check(app, window_type):
    import os
    expected = os.environ.get("WORKBENCH_EXPECTED_VERSION")
    if expected and app.applicationVersion() != expected:
        raise RuntimeError("The update checker version differs from the installer")
    if expected:
        from remembered_session import native_vault
        native_vault()  # Ensure the platform backend was bundled without accessing credentials.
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
    window = window_type()
    window.show()
    app.processEvents()
    window.hide()
    print("Bundle checks passed", flush=True)
