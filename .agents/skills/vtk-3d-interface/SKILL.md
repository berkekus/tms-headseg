---
name: vtk-3d-interface
description: "Modify the MRI Workbench Qt/VTK viewer, camera, tissue visibility, region picking, MRI planes or 3D inspector controls. Use for display and interaction tasks."
---

# VTK 3D Interface

Follow [mesh_viewer.py](../../../tools/mri_prototype/mesh_viewer.py) from `MeshView` controls to actor updates and `render`. Inspect the caller in `prototype.py` and state handling in `physician_workspace.py` when switching studies.

- Keep `configure_surface_format` before top-level window creation and preserve the Qt framebuffer adapter. Defer renderer work until the context is ready. Perform widget and renderer changes on the UI thread. Avoid rebuilding geometry for opacity, camera and visibility changes.
- Preserve the RAS millimeter convention. `plane_geometry` uses voxel edges and applies the affine once. Keep side labels, slice indices and picks aligned. A display change should leave source voxels, labels, affine and exported geometry intact.
- Compare `view_state()` before and after each action and after `restore_view`. Keep camera, clipping, visible layers, active region selection and surface settings unless the action intentionally changes them. Test **Reset camera** separately. Respect explicit saved settings and distinguish imported meshes from generated surfaces.
- Exercise atlas availability, Off, the gray matter fallback, hidden regions and click versus drag. Check E4 predicted regions separately from atlas surfaces. Clear stale selection text and actors when changing models.

From `tools/mri_prototype` in its environment run `python -m unittest test_regions_view test_e4_regions test_workspace.WorkspaceTests.test_one_mri_prediction_save_and_resume`. For plane changes include `test_prototype`. For native rendering inspect [check_3d.py](../../../tools/mri_prototype/check_3d.py) and its help with a compatible, authorized local fixture. Record renderer and inputs separately. Offscreen widget tests do not establish that the GL scene rendered.
