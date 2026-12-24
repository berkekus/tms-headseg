"""Anatomy exercises on predicted DKT31 regions and the MNI152 example."""
from dataclasses import dataclass
from math import dist

import numpy as np
from localization import item_source, set_ui

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel, QPushButton, QHBoxLayout

# SHA-256 of the MNI152 surface, labels and source grid used in EXP-012.
DEMO_KEYS = {
    "DK40": "1e414c64cdb0ac75a8289e0d420d3c82dfb107f4f160d730ddb44a489d2398e7",
    "a2009s": "84ba98decde4e2d9b07c4a285f426ac41eb9270511990fc2f1eb82697b527411",
}


@dataclass(frozen=True)
class Study:
    title: str
    cohort: str
    side: str
    labels: dict[str, str]
    anatomy: str
    method: str
    limit: str
    papers: tuple


STUDIES = (
    Study("Aphasia", "Chronic nonfluent aphasia after left hemisphere stroke",
          "rh", {"DKT31": "parstriangularis", "DK40": "parstriangularis", "a2009s": "G_front_inf-Triangul"}, "Right pars triangularis",
          "Low et al. used each participant's T1 MRI. Look for the wedge between the anterior and ascending branches of the lateral fissure.",
          "This example has no stroke lesion. One trial found a difference at 15 weeks with language therapy. NORTHSTAR-CA found no added effect in the chronic group at 30 days.",
          (("Low 2025", "https://pmc.ncbi.nlm.nih.gov/articles/PMC11863782/"),
           ("Naeser 2011", "https://pubmed.ncbi.nlm.nih.gov/21864891/"),
           ("NORTHSTAR-CA", "https://pubmed.ncbi.nlm.nih.gov/35337223/"))),
    Study("Depression", "Treatment-resistant major depression",
          "lh", {"DKT31": "rostralmiddlefrontal", "DK40": "rostralmiddlefrontal", "a2009s": "G_front_middle"}, "Left rostral middle frontal gyrus",
          "Fitzgerald et al. studied the left DLPFC near the BA 9/46 junction. Inspect the middle frontal gyrus on the left lateral surface.",
          "The atlas gives a broad anatomical proxy. It cannot identify the BA 9/46 border or a person's connectivity. The example does not reproduce the trial site.",
          (("Fitzgerald 2009", "https://pubmed.ncbi.nlm.nih.gov/19145228/"),
           ("ROI definition", "https://pmc.ncbi.nlm.nih.gov/articles/PMC4571636/"),
           ("Cardenas 2022", "https://pubmed.ncbi.nlm.nih.gov/34767967/"))),
    Study("Speech production", "Functional anatomy · Left hemisphere example",
          "lh", {"DKT31": "parsopercularis", "DK40": "parsopercularis", "a2009s": "G_front_inf-Opercular"}, "Left pars opercularis",
          "Lu et al. mapped interruptions of speech in several areas, including the pars opercularis and the lower precentral gyrus.",
          "The highlighted region is one part of the speech network. Its outline cannot establish language dominance.",
          (("Lu 2021", "https://pubmed.ncbi.nlm.nih.gov/33792674/"),)),
    Study("Motor function", "Functional anatomy · Left hemisphere example",
          "lh", {"DKT31": "precentral", "DK40": "precentral", "a2009s": "G_precentral"}, "Left precentral gyrus",
          "Look just in front of the central sulcus. Yousry et al. described a knob-shaped landmark here associated with hand movement.",
          "The entire gyrus is highlighted. The atlas cannot pinpoint the hand area.",
          (("Yousry 1997", "https://pubmed.ncbi.nlm.nih.gov/9055804/"),)),
    Study("Sensory function", "Functional anatomy · Left hemisphere example",
          "lh", {"DKT31": "postcentral", "DK40": "postcentral", "a2009s": "G_postcentral"}, "Left postcentral gyrus",
          "Look just behind the central sulcus. Functional MRI studies have mapped responses to finger stimulation along this gyrus and the sulcus.",
          "The entire gyrus is highlighted. Individual finger representations cannot be distinguished here.",
          (("PMID 10841363", "https://pubmed.ncbi.nlm.nih.gov/10841363/"),)),
)


def supports_template(view):
    regions = view.regions
    return (regions is not None and regions.surface == "pial"
            and regions.atlas in DEMO_KEYS and view.review_key == DEMO_KEYS[regions.atlas])


def predicted_guide(view):
    if view.regions is not None:
        return view.regions.atlas == "DKT31" and view.regions.surface == "predicted brain surface"
    return view.regions_supported and getattr(view, "predicted_atlas", None) == "DKT31"


def supports_guide(view):
    return view.regions is not None and (supports_template(view) or predicted_guide(view))


def study_key(regions, study):
    """Resolve by anatomical name on the requested side, never by atlas index."""
    for hemi in regions.hemispheres:
        if hemi.name == study.side:
            name = study.labels.get(regions.atlas)
            if name in hemi.names:
                return hemi.name, hemi.names.index(name)
    return None


def example_vertex(regions, study):
    """The nearest in-label vertex to the arithmetic vertex mean, with stable ties."""
    hemi = next(h for h in regions.hemispheres if h.name == study.side)
    label = hemi.names.index(study.labels[regions.atlas])
    indices = np.flatnonzero(hemi.labels == label)
    if not len(indices):
        raise ValueError("No vertices for the study region.")
    points = hemi.points[indices]
    center = points.mean(axis=0, dtype=float)
    index = int(indices[np.argmin(np.linalg.norm(points - center, axis=1))])
    return (hemi.name, label), index, hemi.points[index].copy()


def add_study_reference(entry, view, title):
    """Derive the comparison from the verified surface even when reopening a saved point."""
    study = next((s for s in STUDIES if s.title == title), None)
    if study is None or entry["method"] != "surface_click" or not supports_template(view):
        raise ValueError("The study example does not match this model.")
    key, index, point = example_vertex(view.regions, study)
    if key != (entry["hemisphere"], entry["label_index"]):
        raise ValueError("The study example does not match this manual point.")
    entry.update(study_example=title, reference_vertex_index=index,
                 reference_ras_mm=point.tolist(), reference_distance_mm=round(dist(entry["ras_mm"], point), 2))


class StudyGuide:
    """Keep the geometric reference separate from manually recorded review entries."""

    def __init__(self, view, layout):
        self.view = view
        self.index = 0
        self.key = self.point = self.ring = self.camera = None
        self.manual = None
        self.loading = False

        def label(text="", style=""):
            widget = QLabel(text)
            widget.setWordWrap(True)
            widget.setTextFormat(Qt.TextFormat.PlainText)
            if style:
                widget.setObjectName(style)
            layout.addWidget(widget)
            return widget

        maps = QHBoxLayout()
        layout.addLayout(maps)
        self.maps = {}
        for atlas in DEMO_KEYS:
            button = QPushButton(atlas)
            button.setCheckable(True)
            button.clicked.connect(lambda _, name=atlas: self.switch_atlas(name))
            maps.addWidget(button)
            self.maps[atlas] = button
        self.step = label("1 / 3    Choose an example", "reviewStep")
        self.buttons = []
        for i, study in enumerate(STUDIES):
            button = QPushButton(study.title)
            button.setCheckable(True)
            button.clicked.connect(lambda _, i=i: self.choose(i, locate=True))
            self.buttons.append(button)
            layout.addWidget(button)
        self.cohort = label(style="subtitle")
        self.anatomy = label(style="pickedRegion")
        self.hint = label()
        self.start = QPushButton("Show study region")
        self.start.setObjectName("primary")
        self.start.clicked.connect(self.locate)
        layout.addWidget(self.start)
        self.transfer = QPushButton("Add to Anatomy review")
        self.transfer.setObjectName("primary")
        self.transfer.clicked.connect(self.transfer_mark)
        layout.addWidget(self.transfer)
        self.reveal = QPushButton("Compare with example (optional)")
        self.reveal.clicked.connect(self.show_example)
        layout.addWidget(self.reveal)
        self.result = label(style="pickedRegion")
        self.background = QPushButton("How was this region chosen?")
        self.background.setCheckable(True)
        self.background.toggled.connect(self.show_background)
        layout.addWidget(self.background)
        self.method = label()
        self.limit = label()
        self.sources = label()
        self.sources.setTextFormat(Qt.TextFormat.RichText)
        self.sources.setOpenExternalLinks(True)
        self.scope = label(style="subtitle")
        layout.addStretch()
        self.show_background(False)
        self.choose(0)

    def show_background(self, visible):
        for widget in (self.method, self.limit, self.sources):
            widget.setVisible(visible)
        set_ui(self.background, "Hide study details" if visible else "How was this region chosen?")

    def choose(self, index, locate=False):
        self.reset()
        self.index = index
        study = STUDIES[index]
        for i, button in enumerate(self.buttons):
            button.setChecked(index == i)
        set_ui(self.cohort, study.cohort)
        set_ui(self.method, study.method)
        set_ui(self.sources, " &nbsp; ".join(f'<a href="{url}">{name}</a>' for name, url in study.papers))
        self.refresh()
        if locate and self.start.isEnabled():
            self.locate()

    def reset(self):
        v = self.view
        if self.ring is not None:
            v.renderer.RemoveViewProp(self.ring)
        if self.camera is not None:
            v.renderer.GetActiveCamera().DeepCopy(self.camera)
            v.renderer.ResetCameraClippingRange()
            v.renderer.UpdateLightsGeometryToFollowCamera()
        active = self.key is not None
        self.key = self.point = self.ring = self.camera = self.manual = None
        if active:
            v.clear_pick()
            v.send_position(None)
            v.render()

    def refresh(self):
        v = self.view
        loaded = v.regions is not None
        predicted = predicted_guide(v)
        ready = supports_guide(v)
        set_ui(self.scope, "DKT31 · Regions and sides are estimated. For anatomy review only, not treatment planning."
               if predicted else "Template exercise only. No patient recommendation or treatment coordinates.")
        set_ui(self.limit, "This example uses predicted anatomy. It does not identify a lesion or a treatment site."
               if predicted and self.index == 0 else STUDIES[self.index].limit)
        atlas = v.regions.atlas if loaded else "DK40"
        for name, button in self.maps.items():
            item = v.region_atlas.model().item(v.region_atlas.findData(name))
            button.setVisible(v.regions_supported and getattr(v.model, "kind", "") == "simnibs")
            button.setEnabled(v.detail_available and item is not None and item.isEnabled())
            button.setChecked(loaded and atlas == name)
        anatomy = STUDIES[self.index].anatomy
        if atlas == "a2009s" and STUDIES[self.index].labels[atlas] == "G_front_middle":
            anatomy = "Left middle frontal gyrus (broader than DK40)"
        set_ui(self.anatomy, anatomy)
        loadable = (not loaded and v.regions_supported and (predicted or getattr(v.model, "kind", "") == "simnibs")
                    and v.region_atlas.model().item(1).isEnabled())
        requested = study_key(v.regions, STUDIES[self.index]) if ready else None
        missing = ready and requested not in v.region_items
        marked = self.manual is not None
        inside = marked and v.selected_key == self.key and self.key is not None
        for button in self.buttons:
            button.setEnabled(v.detail_available)
        self.start.setVisible(self.key is None and (ready or loadable))
        self.start.setEnabled(v.detail_available and (ready or loadable) and not missing)
        self.transfer.setVisible(inside)
        self.transfer.setEnabled(inside and v.detail_available and len(v.demo_entries) < 1000)
        self.reveal.setVisible(inside and not predicted and self.ring is None)
        self.reveal.setEnabled(v.detail_available)
        self.result.setVisible(self.ring is not None)
        step = "1 / 3    Choose an example"
        if not v.detail_available:
            text = "Loading the map..." if self.loading else "Waiting for the current task to finish."
        elif missing:
            step = "Region unavailable"
            text = "This region is missing from the current surface. Choose another example."
        elif ready and requested in v.hidden_regions:
            text = "This region is hidden. Tick its name in Brain regions and try again."
        elif not ready and not loadable:
            step = "Reading mode"
            text = "Reading mode. Open a DKT31 prediction or the MNI152 example with DK40 or a2009s."
        elif self.key is None:
            text = ("Find the region studied in the paper, then mark a point to inspect on MRI. "
                    "The study does not identify one best point.")
        elif not marked:
            step = "2 / 3    Mark a point"
            text = ("Click inside the bright region. The white dot will be your own choice. "
                    "You can move it by clicking again.")
        elif not inside:
            step = "2 / 3    Outside the region"
            text = f"You clicked {self.manual[1]}. Click inside the bright region to continue. Nothing has been added."
        else:
            step = "3 / 3    Check your point"
            text = ("Click again to move the white dot. Add it to Anatomy review to see MRI slices, "
                    "measure distances, write notes and export a report.")
            if len(v.demo_entries) >= 1000:
                text = "The review is full. Remove an entry before adding another."
        set_ui(self.step, step)
        set_ui(self.hint, text)
        if self.ring is not None:
            detail = "Gold ring: geometric example, not a treatment target."
            if marked:
                distance = np.linalg.norm(self.manual[0] - self.point)
                detail += f"\nDistance from your mark: {distance:.2f} mm."
            set_ui(self.result, detail)

    def switch_atlas(self, atlas):
        v = self.view
        if v.regions is not None and v.regions.atlas == atlas:
            self.refresh()
            return
        self.loading = self.key is not None
        v.select_atlas(v.region_atlas.findData(atlas))

    def atlas_loaded(self):
        pending, self.loading = self.loading, False
        if pending and self.view.inspector.currentIndex() == 3 and self.view.regions is not None:
            self.locate()

    def locate(self):
        v = self.view
        if v.regions is None:
            self.loading = True
            v.select_atlas(1)
            return
        if not supports_guide(v) or v.renderer is None:
            return
        self.reset()
        study = STUDIES[self.index]
        key = study_key(v.regions, study)
        if key not in v.region_items:
            self.refresh()
            return
        point = None if predicted_guide(v) else example_vertex(v.regions, study)[2]
        if key in v.hidden_regions:
            set_ui(self.hint, "This region is hidden. Tick its name in Brain regions and try again.")
            return
        self.key, self.point = key, point
        v.show_pick(None, item_source(v.region_items[key]), key)
        camera = v.renderer.GetActiveCamera()
        self.camera = camera.NewInstance()
        self.camera.DeepCopy(camera)
        camera.SetParallelProjection(False)
        camera.SetViewAngle(30)
        v.flight.stop()
        # Patient scans may have an arbitrary world origin. Center the lateral
        # view on the parcel without creating a predicted reference point.
        center = v.region_mean(key) if predicted_guide(v) else np.array([0., 0., 15.])
        camera.SetFocalPoint(*center)
        camera.SetPosition(*(center + [420 if study.side == "rh" else -420, 0, 0]))
        camera.SetViewUp(0, 0, 1)
        v.renderer.ResetCameraClippingRange()
        v.renderer.UpdateLightsGeometryToFollowCamera()
        v.render()
        self.refresh()

    def compare(self, point, name):
        if self.key is not None:
            self.manual = np.asarray(point), name
            self.refresh()

    def transfer_mark(self):
        """Only an explicit in-region click can become a review entry."""
        v = self.view
        if (self.manual is None or self.key is None or v.selected_key != self.key
                or not v.detail_available or len(v.demo_entries) >= 1000):
            return
        point, name = self.manual
        key = self.key
        # Keep the viewpoint so the point stays in sight during the transition.
        self.camera = None
        v.demo_toggle.setChecked(True)
        v.show_pick(point, name, key)
        v.confirm_region(study_example=STUDIES[self.index].title if supports_template(v) else None)

    def show_example(self):
        if self.point is None or self.ring is not None:
            return
        from vtkmodules.vtkFiltersSources import vtkRegularPolygonSource
        from vtkmodules.vtkRenderingCore import vtkActor2D, vtkPolyDataMapper2D
        circle = vtkRegularPolygonSource()
        circle.SetNumberOfSides(48)
        circle.SetRadius(11)
        circle.GeneratePolygonOff()
        mapper = vtkPolyDataMapper2D()
        mapper.SetInputConnection(circle.GetOutputPort())
        self.ring = vtkActor2D()
        self.ring.SetMapper(mapper)
        self.ring.GetPositionCoordinate().SetCoordinateSystemToWorld()
        self.ring.GetPositionCoordinate().SetValue(*self.point)
        self.ring.GetProperty().SetColor(1, .83, .15)
        self.ring.GetProperty().SetLineWidth(3)
        self.ring.PickableOff()
        self.ring.UseBoundsOff()
        self.view.renderer.AddViewProp(self.ring)
        self.view.render()
        self.refresh()
