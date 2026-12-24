"""Manual anatomy review records. No functional inference or targeting."""
from datetime import datetime, timezone
import json
from math import ceil, dist
from pathlib import Path

from localization import translate
from PySide6.QtCore import QIODevice, QSaveFile, QMarginsF, QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPageSize, QPainter, QPdfWriter, QTextLayout, QTextOption


def review_record(entries):
    """Distances use consecutive entries in the same model's RAS frame."""
    if not entries:
        raise ValueError("Add a region or point first.")
    distances = [
        {"from": i, "to": i + 1, "straight_line_mm": round(dist(a["ras_mm"], b["ras_mm"]), 2)}
        for i, (a, b) in enumerate(zip(entries, entries[1:]), 1)
    ]
    return {
        "schema": "anatomy-review-v3", "model_key": entries[0]["model_key"], "frame": "model RAS (mm)",
        "units_assumed": entries[0]["units_assumed"],
        "atlas": entries[0]["atlas"], "source": entries[0]["source"],
        "fmri_used": False, "clinical_use": False,
        "entries": entries, "distances": distances,
    }


def wrapped(text, font, width, device):
    """Measure actual glyphs, including notes without spaces."""
    layout = QTextLayout(text, font, device)
    option = QTextOption()
    option.setWrapMode(QTextOption.WrapMode.WrapAtWordBoundaryOrAnywhere)
    layout.setTextOption(option)
    layout.beginLayout()
    lines = []
    while True:
        line = layout.createLine()
        if not line.isValid():
            break
        line.setLineWidth(width)
        lines.append(text[line.textStart():line.textStart() + line.textLength()])
    layout.endLayout()
    return lines


def print_report(writer, record, snapshot=None):
    writer.setTitle(translate("Anatomy review | MRI Workbench"))
    writer.setPageSize(QPageSize(QPageSize.PageSizeId.A4))
    writer.setResolution(120)
    writer.setPageMargins(QMarginsF(0, 0, 0, 0))
    ink, teal, muted = "#163047", "#08796f", "#4a6172"
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d   %H:%M UTC")
    entries = record["entries"]
    points = sum(item["method"] == "surface_click" for item in entries)
    source = {"E4_prediction": "E4 prediction", "E5_prediction": "E5 prediction"}.get(record["source"], "Surface atlas")
    painter = QPainter(writer)
    if not painter.isActive():
        raise OSError("Could not initialize PDF output.")

    def font(size, bold=False):
        face = QFont("Segoe UI")
        face.setPixelSize(size)
        face.setBold(bold)
        return face

    def label(x, y, value, size=16, color=ink, bold=False, right=False, *, literal=False):
        painter.setFont(font(size, bold))
        painter.setPen(QColor(color))
        align = Qt.AlignmentFlag.AlignRight if right else Qt.AlignmentFlag.AlignLeft
        painter.drawText(QRectF(0 if right else x, y, x if right else 1000-x, size+10),
                         align | Qt.AlignmentFlag.AlignVCenter, str(value) if literal else translate(str(value)))

    def band(x, y, width, height, color):
        painter.fillRect(QRectF(x, y, width, height), QColor(color))

    def projections():
        """Shared scale in all three planes. These are positions, not MRI slices."""
        radius = max(abs(v) for item in entries for v in item["ras_mm"])
        limit = max(10, 10 * ceil(radius * 1.18 / 10))
        label(62, 754, "Position plots", 22, ink, True)
        label(938, 758, f"Each axis: -{limit} to +{limit} mm", 16, muted, right=True)
        for plot, (a, b, title) in enumerate(((0, 1, "Axial"), (0, 2, "Coronal"), (1, 2, "Sagittal"))):
            x, y = 201 + plot*299, 967
            band(x-139, y-155, 278, 319, "#f3f7fa")
            label(x-119, y-147, title, 16, ink, True)
            for t in (-100, -50, 0, 50, 100):
                color = "#849ba9" if t == 0 else "#d4e1e6"
                band(x+t, y-100, 1, 201, color)
                band(x-100, y+t, 201, 1, color)
            label(x+108, y-12, "RAS"[a], 14, muted, True)
            label(x-125, y-12, "LPI"[a], 14, muted, True)
            label(x-5, y-125, "RAS"[b], 14, muted, True)
            label(x-5, y+100, "LPI"[b], 14, muted, True)
            for number, item in enumerate(entries, 1):
                xyz = item["ras_mm"]
                px = x + 100 * xyz[a] / limit
                py = y - 100 * xyz[b] / limit
                color = teal if item["method"] == "surface_click" else "#435baf"
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QColor(color))
                painter.drawEllipse(QPointF(px, py), 6, 6)
                label(px+9, py-21, str(number), 14, color, True)
        band(62, 1155, 12, 12, teal)
        label(83, 1148, "Surface click", 15, ink)
        band(225, 1155, 12, 12, "#435baf")
        label(245, 1148, "Vertex mean", 15, ink)
        label(938, 1148, "IDs match the table. Projected points can overlap.", 15, muted, right=True)

    try:
        pages = [[]]
        used = 0
        for i, entry in enumerate(entries):
            name = entry["name"]
            if entry.get("study_example"):
                name = f"{entry['study_example']} example / {name}"
            names = wrapped(translate(name), font(16, True), 280, writer)
            notes = wrapped(entry["note"], font(15), 760, writer) if entry["note"] else []
            height = 76 + len(names)*23 + (len(notes)*22 + 14 if notes else 0)
            if used + height > 805 and pages[-1]:
                pages.append([])
                used = 0
            pages[-1].append((i, names, notes, height))
            used += height

        include_image = snapshot is not None and not snapshot.isNull()
        total_pages = len(pages) + int(include_image)
        for page, rows in enumerate(pages, 1):
            if page > 1 and not writer.newPage():
                raise OSError("Could not create a report page.")
            painter.setWindow(0, 0, 1000, 1414)
            band(0, 0, 1000, 9, teal)
            label(62, 44, "MRI WORKBENCH    /    ANATOMICAL MEASUREMENTS", 15, teal, True)
            label(938, 44, stamp, 15, muted, right=True)
            label(60, 85, "Anatomy review", 39, ink, True)
            label(938, 98, "RESEARCH DEMO", 16, teal, True, True)
            band(62, 163, 876, 94, "#eaf5f3")
            for x, title, value in ((81, "ATLAS", record["atlas"]), (260, "SOURCE", source),
                                    (495, "SURFACE POINTS", points), (719, "REGION MEANS", len(entries)-points)):
                label(x, 176, title, 14, muted, True)
                label(x, 204, value, 21, ink, True)
            label(62, 282, "Model coordinates", 23, ink, True)
            label(938, 288, "RAS   /   millimetres", 16, muted, True, True)
            band(62, 335, 876, 45, ink)
            label(76, 345, "ID", 15, "#ffffff", True)
            label(132, 345, "Region / method", 15, "#ffffff", True)
            for x, title in ((506, "R"), (597, "A"), (688, "S"), (798, "Previous"), (922, "Reference")):
                label(x, 345, title, 15, "#ffffff", True, True)
            y = 380
            for i, names, notes, height in rows:
                entry = entries[i]
                band(62, y, 876, height, "#f3f7fa" if i % 2 else "#ffffff")
                label(76, y+12, f"{i+1:02}", 16, teal, True)
                for j, line in enumerate(names):
                    label(132, y+12+j*23, line, 16, ink, True)
                method = "Surface click" if entry["method"] == "surface_click" else "Vertex mean"
                label(132, y+12+len(names)*23, f"{method}   /   label {entry['label_index']}", 14, muted)
                area = f"Region surface {entry['area_mm2']:,.1f} mm\u00b2"
                if entry["opposite_mm2"] is not None:
                    area += f"    /    Opposite side {entry['opposite_mm2']:,.1f} mm\u00b2"
                label(132, y+36+len(names)*23, area, 15, teal)
                for x, value in zip((506, 597, 688), entry["ras_mm"]):
                    label(x, y+12, f"{value:.2f}", 17, ink, right=True)
                distance = record["distances"][i-1]["straight_line_mm"] if i else None
                label(798, y+12, f"{distance:.2f}" if i else "-", 17, teal, True, True)
                ref = entry.get("reference_distance_mm")
                label(922, y+12, f"{ref:.2f}" if ref is not None else "-", 17, teal, True, True)
                if notes:
                    base = y + 69 + len(names)*23
                    label(76, base, "Note", 15, teal, True)
                    for j, line in enumerate(notes):
                        label(132, base+j*22, line, 15, muted, literal=True)
                y += height
                band(62, y-1, 876, 1, "#d6e3ea")
            if len(pages) == 1 and y <= 730:
                projections()
            band(62, 1201, 876, 1, "#b9cdd7")
            label(62, 1214, "Measurement conventions", 16, teal, True)
            label(62, 1243, "R / A / S = right, anterior, superior. Previous = straight-line distance to the preceding ID (mm).", 15, muted)
            label(62, 1268, "Reference = straight-line distance to the study parcel\u2019s geometric example (mm). No clinical optimum.", 15, muted)
            warnings = []
            if record["units_assumed"]:
                warnings.append("Assumed mm. Scale unverified.")
            if record["source"] in ("E4_prediction", "E5_prediction"):
                warnings.append(f"{record['source'][:2]} regions and estimated sides are unvalidated.")
            if warnings:
                label(62, 1294, "  ".join(warnings), 15, "#885219", True)
            else:
                label(62, 1294, "A vertex mean can fall outside the cortical surface. A dash indicates no comparison.", 15, muted)
            band(62, 1330, 876, 2, teal)
            label(62, 1342, "Anatomy only. No fMRI analysis or clinical targeting.", 15, muted)
            label(938, 1342, f"{page}  /  {total_pages}", 15, ink, True, True)
        if include_image:
            if not writer.newPage():
                raise OSError("Could not create a 3D report page.")
            painter.setWindow(0, 0, 1000, 1414)
            band(0, 0, 1000, 9, teal)
            label(62, 44, "MRI WORKBENCH    /    SURFACE VIEW", 15, teal, True)
            label(938, 44, stamp, 15, muted, right=True)
            label(62, 90, f"{record['atlas']}   /   3D review", 33, ink, True)
            scale = min(876 / snapshot.width(), 860 / snapshot.height())
            w, h = snapshot.width()*scale, snapshot.height()*scale
            painter.drawImage(QRectF((1000-w)/2, 168, w, h), snapshot)
            y = 205 + h
            label(62, y, "View at export", 22, ink, True)
            label(62, y+45, "The camera and visible layers match the active view. Hidden or occluded points may be absent.", 15, muted)
            label(62, y+75, "Projected lines show straight distances between 3D positions and can cross hidden surfaces.", 15, muted)
            label(62, y+105, "Surface area assigns one third of each triangle to each vertex. Opposite sides match by atlas name.", 15, muted)
            band(62, 1330, 876, 2, teal)
            label(62, 1342, "Anatomy only. No fMRI analysis or clinical targeting.", 15, muted)
            label(938, 1342, f"{total_pages}  /  {total_pages}", 15, ink, True, True)
    finally:
        painter.end()


def write_review(path, entries, pdf=False, snapshot=None):
    record = review_record(entries)
    output = QSaveFile(str(Path(path)))
    if not output.open(QIODevice.OpenModeFlag.WriteOnly):
        raise OSError(output.errorString())
    if pdf:
        writer = QPdfWriter(output)
        print_report(writer, record, snapshot)
        del writer
        if output.size() == 0:
            raise OSError("No PDF data was written.")
    else:
        data = json.dumps(record, indent=2, ensure_ascii=False, allow_nan=False).encode("utf-8")
        if output.write(data) != len(data):
            raise OSError(output.errorString())
    if not output.commit():
        raise OSError(output.errorString())
