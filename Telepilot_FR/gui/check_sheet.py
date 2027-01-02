# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""The PDF sheet of the checks: what was found at a point or over an area,
the procedures to plan, on paper or to attach to a file.

Content, on A4 pages:

* title, day and time of the checks, day of the flight, the point (or the
  area and its size), the drone chosen (name, model, class, mass);
* the warning: nothing found is not an authorisation;
* an extract of the map of the project around the point or the area,
  marked on it (:func:`render_map`);
* each check: its status in words, its title, what was found, its details
  and its source; then the procedures to plan, with their links, their
  sources and the day they were read;
* in the Mission tab, the profile of the FlyPath flight computed in the
  Profile section: its chart, its warnings (height limit, path out of the
  flight zone, ground or obstacles above the drone) and its summary;
* the version of Télépilote FR.

Built as HTML (:func:`sheet_html`, the texts of the Checks section,
every text of the data escaped), printed to PDF by Qt
(:func:`write_pdf`). Nothing is asked to the services again: the sheet is
the report shown.
"""

from __future__ import annotations

import html
from datetime import datetime
from pathlib import Path

from qgis.core import (
    QgsCoordinateReferenceSystem,
    QgsMapRendererSequentialJob,
    QgsMapSettings,
    QgsProject,
    QgsRectangle,
)
from qgis.PyQt.QtCore import QBuffer, QByteArray, QCoreApplication, QPointF, QSize
from qgis.PyQt.QtGui import (
    QColor,
    QImage,
    QPageSize,
    QPainter,
    QPen,
    QPolygonF,
    QTextDocument,
)
from qgis.PyQt.QtPrintSupport import QPrinter

from Telepilot_FR.__about__ import (
    __author__,
    __title__,
    __uri_author__,
    __uri_laboratory__,
    __uri_plugins__,
    __version__,
)
from Telepilot_FR.core import checks, contacts, procedures, verification
from Telepilot_FR.core.atomic_file import replacing
from Telepilot_FR.core.offline import lonlat_to_mercator
from Telepilot_FR.gui import messages
from Telepilot_FR.toolbelt.compat import qenum

#: Size of the map extract, in pixels (printed about 17 cm wide).
MAP_SIZE = QSize(1200, 700)

#: Ground margin around the area shown on the map, and half side of the
#: map around a point, in metres.
MAP_MARGIN_M = 300
POINT_HALF_SIDE_M = 1000

#: Colours of the statuses in the sheet.
_COLOURS = {
    checks.FORBIDDEN: "#b00020",
    checks.LIMITED: "#b35c00",
    checks.UNKNOWN: "#b35c00",
    checks.NOTE: "#1f4e79",
    checks.CLEAR: "#555555",
}


# ----------------------------------------------------------------------
# Map extract
# ----------------------------------------------------------------------
def map_extent(report: verification.Report) -> QgsRectangle:
    """Web Mercator extent of the map: the area and a margin, or a square
    around the point."""
    if report.is_area:
        xmin, ymin, xmax, ymax = report.area.grown(MAP_MARGIN_M)
    else:
        point = verification.Area.point(report.lon, report.lat)
        xmin, ymin, xmax, ymax = point.grown(POINT_HALF_SIDE_M)
    # Widened or heightened to the shape of the image: nothing stretched.
    ratio = MAP_SIZE.width() / MAP_SIZE.height()
    width, height = xmax - xmin, ymax - ymin
    if width / height < ratio:
        width = height * ratio
    else:
        height = width / ratio
    cx, cy = (xmin + xmax) / 2, (ymin + ymax) / 2
    return QgsRectangle(
        cx - width / 2, cy - height / 2, cx + width / 2, cy + height / 2
    )


def render_map(report: verification.Report, project=None, layers=None) -> QImage:
    """The visible layers of the project around the point or the area, the
    point (a circle) or the area (its outline) drawn on it.

    :param layers: the layers to draw (the visible layers of the project's
        layer tree by default).
    """
    project = project or QgsProject.instance()
    if layers is None:
        layers = [
            node.layer()
            for node in project.layerTreeRoot().findLayers()
            if node.isVisible() and node.layer() is not None
        ]
    settings = QgsMapSettings()
    settings.setDestinationCrs(QgsCoordinateReferenceSystem("EPSG:3857"))
    settings.setTransformContext(project.transformContext())
    settings.setLayers(layers)
    settings.setOutputSize(MAP_SIZE)
    settings.setBackgroundColor(QColor("white"))
    extent = map_extent(report)
    settings.setExtent(extent)
    job = QgsMapRendererSequentialJob(settings)
    job.start()
    job.waitForFinished()
    image = job.renderedImage()

    # The point or the area, in map pixels.
    visible = settings.visibleExtent()
    scale_x = MAP_SIZE.width() / visible.width()
    scale_y = MAP_SIZE.height() / visible.height()

    def pixel(x, y):
        return (
            (x - visible.xMinimum()) * scale_x,
            (visible.yMaximum() - y) * scale_y,
        )

    painter = QPainter(image)
    painter.setRenderHint(qenum(QPainter, "RenderHint.Antialiasing"))
    pen = QPen(QColor(230, 120, 0))
    pen.setWidth(4)
    painter.setPen(pen)
    if report.is_area and report.area.is_polygon:
        # A flight zone: its polygon, not its bounding rectangle.
        painter.drawPolygon(
            QPolygonF([QPointF(*pixel(x, y)) for x, y in report.area.outline])
        )
    elif report.is_area:
        area = report.area
        left, top = pixel(area.xmin, area.ymax)
        right, bottom = pixel(area.xmax, area.ymin)
        painter.drawRect(int(left), int(top), int(right - left), int(bottom - top))
    else:
        x, y = pixel(*lonlat_to_mercator(report.lon, report.lat))
        painter.drawEllipse(int(x) - 12, int(y) - 12, 24, 24)
        painter.drawLine(int(x) - 4, int(y), int(x) + 4, int(y))
        painter.drawLine(int(x), int(y) - 4, int(x), int(y) + 4)
    painter.end()
    return image


def image_data_uri(image: QImage) -> str:
    """The image as a PNG ``data:`` address, for the HTML of the sheet."""
    data = QByteArray()
    buffer = QBuffer(data)
    buffer.open(qenum(QBuffer, "OpenModeFlag.WriteOnly"))
    image.save(buffer, "PNG")
    buffer.close()
    return "data:image/png;base64," + bytes(data.toBase64()).decode("ascii")


# ----------------------------------------------------------------------
# HTML
# ----------------------------------------------------------------------
def _e(text) -> str:
    return html.escape("" if text is None else str(text))


def _link(text: str, url: str) -> str:
    if not url:
        return _e(text)
    return f'<a href="{_e(url)}">{_e(text)}</a>'


def _card(status: str, title: str, text: str, details, source: str) -> str:
    colour = _COLOURS.get(status, "#000000")
    word = (
        f'<span style="color: {colour}; font-weight: bold">'
        f"{_e(messages.status_word(status))}</span> · "
        if status
        else ""
    )
    rows = "".join(
        f"<li>{_link(detail, link)}</li>" for detail, link, _tip in details if detail
    )
    return (
        '<table width="100%" cellspacing="0" cellpadding="4" '
        'style="border: 1px solid #bbbbbb; margin-bottom: 6px">'
        f"<tr><td>{word}<b>{_e(title)}</b><br/>"
        f"{_e(text)}"
        + (f"<ul>{rows}</ul>" if rows else "")
        + f'<br/><span style="color: #666666; font-size: small">{_e(source)}</span>'
        "</td></tr></table>"
    )


def sheet_html(page, report: verification.Report, map_uri: str = "", extra=None) -> str:
    """The HTML of the sheet, with the texts of the Verification ``page``
    (its descriptions of the checks and procedures, its drone).

    :param extra: ``(title, image, warnings, lines)`` added after the
        checks (the profile of the FlyPath mission, the perimeter free of
        uninvolved persons of the zone: its image None), a list of them, or
        None.
    """
    when = messages.time_text(datetime.now())
    if report.is_area:
        title = QCoreApplication.translate("CheckSheet", "Checks over the mission area")
        width, height = report.area.sides_m()
        west, south, east, north = report.area.lonlat()
        where = QCoreApplication.translate(
            "CheckSheet",
            "Area from {:.5f}° E, {:.5f}° N to {:.5f}° E, {:.5f}° N "
            "({:.1f} × {:.1f} km)",
        ).format(
            west,
            south,
            east,
            north,
            messages.number(width / 1000),
            messages.number(height / 1000),
        )
        if report.area.is_polygon:
            where += " " + QCoreApplication.translate(
                "CheckSheet", "(polygon of {} vertices, drawn on the map)"
            ).format(len(report.area.outline))
    else:
        title = QCoreApplication.translate("CheckSheet", "Checks at the take-off point")
        where = QCoreApplication.translate(
            "CheckSheet", "Point: {:.5f}° N, {:.5f}° E"
        ).format(report.lat, report.lon)
    parts = [
        f"<h2>{_e(__title__)} — {_e(title)}</h2>",
        "<p>"
        + _e(
            QCoreApplication.translate(
                "CheckSheet", "Checked on {}; day of the flight: {}."
            ).format(when, messages.day_text(report.day))
        )
        + "<br/>"
        + _e(where),
    ]
    # Beside the coordinates: what to tell someone who has to come.
    nearest = page.nearest_texts(report)
    if nearest is not None:
        parts.append("<br/>" + _e(messages.labelled(*nearest)))
    if report.zone_id:
        parts.append(
            "<br/>"
            + _e(
                QCoreApplication.translate("CheckSheet", "Flight zone: {}").format(
                    report.zone_name
                )
            )
        )
    aircraft = page.drone()
    if aircraft is not None:
        # Drone.full_model is a property (a string), not a method: calling
        # it raised "'str' object is not callable" as soon as a drone was
        # chosen. Mass and class are written as in the list of the drones
        # (gui/messages.py), "?" when not filled in.
        parts.append(
            "<br/>"
            + _e(
                QCoreApplication.translate(
                    "CheckSheet", "Drone: {} ({}), class {}, {}"
                ).format(
                    aircraft.name,
                    aircraft.full_model or "?",
                    messages.class_label(aircraft.class_mark) or "?",
                    messages.mass_text(aircraft.mass_g) or "?",
                )
            )
        )
    pilot, category = page.header.pilot_name(), page.header.category()
    if pilot:
        parts.append(
            "<br/>"
            + _e(
                QCoreApplication.translate("CheckSheet", "Remote pilot: {}").format(
                    pilot
                )
            )
        )
    if category:
        parts.append(
            "<br/>"
            + _e(
                QCoreApplication.translate("CheckSheet", "Category: {}").format(
                    messages.category_label(category)
                )
            )
        )
    issues = page.header.issues()
    if issues:
        parts.append("<br/>" + "<br/>".join(_e("⚠ " + issue) for issue in issues))
    parts.append("</p>")
    parts.append(
        '<p style="color: #b00020"><b>'
        + _e(
            QCoreApplication.translate(
                "CheckSheet",
                '"Nothing found" never means that the flight is allowed: the data '
                "may be incomplete or late, some rules are in no data, and the "
                "regulations in force, the decision to fly and its responsibility "
                "stay with the remote pilot.",
            )
        )
        + "</b></p>"
    )
    if map_uri:
        parts.append(f'<p><img src="{map_uri}" width="640"/></p>')

    heading = QCoreApplication.translate("CheckSheet", "What the data say")
    parts.append(f"<h3>{_e(heading)}</h3>")
    results = sorted(
        (r for r in report.results if r.check != verification.SUN),
        key=lambda r: checks.SEVERITY.index(r.finding.status),
    ) + [r for r in report.results if r.check == verification.SUN]
    for result in results:
        text, details = page.describe(result, report)
        parts.append(
            _card(
                result.finding.status,
                page.title(result.check),
                text,
                details,
                page.source_text(result),
            )
        )

    found = procedures.procedures(report, aircraft)
    if found:
        heading = QCoreApplication.translate("CheckSheet", "Procedures to plan")
        parts.append(f"<h3>{_e(heading)}</h3>")
        for procedure in found:
            title_text, text, details = page.describe_procedure(procedure)
            source_title, _url = procedures.SOURCES.get(procedure.source, ("", ""))
            parts.append(
                _card(
                    procedure.status,
                    title_text,
                    text,
                    details,
                    QCoreApplication.translate(
                        "CheckSheet", "Source: {}; read on {}"
                    ).format(source_title, messages.day_text(procedures.CHECKED)),
                )
            )
    if extra is not None and not isinstance(extra, list):
        extra = [extra]
    for title_text, image, warnings, lines in [e for e in extra or [] if e]:
        parts.append(f"<h3>{_e(title_text)}</h3>")
        if image is not None:
            parts.append(f'<p><img src="{image_data_uri(image)}" width="640"/></p>')
        if warnings:
            parts.append(
                '<p style="color: #b00020"><b>'
                + "<br/>".join(_e(w) for w in warnings)
                + "</b></p>"
            )
        parts.append("<p>" + "<br/>".join(_e(line) for line in lines) + "</p>")
    contact_texts = page.contact_texts(report)
    if contact_texts:
        heading = QCoreApplication.translate("CheckSheet", "Contacts")
        parts.append(f"<h3>{_e(heading)}</h3>")
        source = QCoreApplication.translate(
            "CheckSheet", "Annuaire de l'administration, {} (Licence Ouverte 2.0)"
        ).format(contacts.ATTRIBUTION)
        for title_text, text, details in contact_texts:
            parts.append(_card("", title_text, text, details, source))
    parts.append(_signature())
    return "<html><body>" + "".join(parts) + "</body></html>"


def _signature() -> str:
    """The end of the sheet: what made it, who develops it and where to read
    more, for the reader of a PDF who does not know the plugin."""
    made = QCoreApplication.translate("CheckSheet", "Made with {} {}.")
    # Translators: {0} and {1} surround the word that links to the plugins of
    # the author; {2} is the author.
    developed = QCoreApplication.translate(
        "CheckSheet", "{0}Plugin{1} for QGIS 3/4, mainly developed by {2}"
    )
    # "Name - institution - laboratory": the name and the laboratory are links.
    name, *institution, laboratory = __author__.split(" - ")
    author = " - ".join(
        (
            _link(name, __uri_author__),
            *map(_e, institution),
            _link(laboratory, __uri_laboratory__),
        )
    )
    # Translators: the documentation in your language, if it exists.
    address = QCoreApplication.translate(
        "CheckSheet", "https://telepilote-fr.readthedocs.io/"
    )
    lines = (
        _e(made.format(__title__, __version__)),
        _e(developed).format(f'<a href="{_e(__uri_plugins__)}">', "</a>", author),
        _link(address, address),
    )
    return '<p style="color: #666666; font-size: small">' + "<br/>".join(lines) + "</p>"


def write_pdf(path: Path, html_text: str) -> Path:
    """Print the HTML of the sheet to a PDF file (A4).

    Qt says nothing when it cannot write (folder read-only, file open in a
    PDF reader on Windows): the sheet is printed beside, checked, then put
    in place, which raises ``OSError`` and leaves the previous file whole.
    """
    with replacing(path) as temporary:
        _print_pdf(temporary, html_text)
        if not temporary.stat().st_size:
            raise OSError(f"PDF: {path}")
    return Path(path)


def _print_pdf(path: Path, html_text: str) -> None:
    printer = QPrinter(qenum(QPrinter, "PrinterMode.HighResolution"))
    printer.setOutputFormat(qenum(QPrinter, "OutputFormat.PdfFormat"))
    printer.setPageSize(QPageSize(qenum(QPageSize, "PageSizeId.A4")))
    printer.setOutputFileName(str(path))
    document = QTextDocument()
    document.setHtml(html_text)
    # print_ in PyQt5 (print was a keyword of Python 2), print in PyQt6.
    print_document = getattr(document, "print_", None) or document.print
    print_document(printer)
