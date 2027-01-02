# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Colours, icons and small widgets shared by the pages and dialogs.

Look and feel rules of Télépilote FR
------------------------------------

* **No style sheet of our own.** The panel is often tabified next to
  FlyPath's dock, whose style sheet is dark, and QGIS itself may use the
  "Night Mapping" theme: a style sheet of ours would clash with one or the
  other. Colours are therefore derived from the widget's **palette** at
  paint time, so they follow the dark and the light themes alike.
* **Colour is never the only signal.** Every coloured state (conflict,
  unreadable file, missing folder) also has an icon, a dot or a
  word, which matters to colour-blind users and on poor screens in the
  field.
* **QGIS icons** are used for the actions, so that they look familiar.
  QGIS renames an icon now and then: :func:`theme_icon` checks the file
  exists and the buttons fall back to a short text, so a missing icon
  never leaves an empty button.
"""

from __future__ import annotations

import html

from qgis.core import QgsApplication
from qgis.PyQt.QtCore import QFile, QSize, Qt
from qgis.PyQt.QtGui import QColor, QIcon, QPalette
from qgis.PyQt.QtWidgets import (
    QFrame,
    QLabel,
    QScrollArea,
    QSizePolicy,
    QToolButton,
    QWidget,
)

from Telepilot_FR.__about__ import DIR_PLUGIN_ROOT
from Telepilot_FR.toolbelt import preferences
from Telepilot_FR.toolbelt.compat import qenum

# ----------------------------------------------------------------------
# Colours
# ----------------------------------------------------------------------


def palette_role(name: str):
    """A QPalette colour role, Qt5 and Qt6 alike."""
    return qenum(QPalette, f"ColorRole.{name}")


def is_dark(widget) -> bool:
    """True when ``widget`` is drawn with a dark background.

    The *Base* role (background of lists and text fields) is what our
    coloured texts are drawn on.
    """
    return widget.palette().color(palette_role("Base")).lightness() < 128


def warning_color(widget) -> QColor:
    """Orange used for conflicts and differences, readable on the palette.

    A light orange on dark backgrounds, a dark (brownish) orange on light
    ones: both have a contrast ratio above 4.5:1 with the usual backgrounds.
    """
    return QColor("#f0a43a") if is_dark(widget) else QColor("#9a5200")


def error_color(widget) -> QColor:
    """Red used for unreadable files and name clashes."""
    return QColor("#ff8a80") if is_dark(widget) else QColor("#b3261e")


def muted_color(widget) -> QColor:
    """Grey of secondary texts (second line of a list row, metadata).

    Computed as a mix of the text and background colours rather than taken
    from ``PlaceholderText``, which some styles leave unset (black on dark
    backgrounds).
    """
    palette = widget.palette()
    text = palette.color(palette_role("Text"))
    back = palette.color(palette_role("Base"))
    return mix(text, back, 0.62)


def contrast(first: QColor, second: QColor) -> float:
    """Contrast ratio of two colours, 1 (the same) to 21 (WCAG 2)."""

    def luminance(color: QColor) -> float:
        parts = [
            value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4
            for value in (color.redF(), color.greenF(), color.blueF())
        ]
        return 0.2126 * parts[0] + 0.7152 * parts[1] + 0.0722 * parts[2]

    low, high = sorted((luminance(first), luminance(second)))
    return (high + 0.05) / (low + 0.05)


def readable_on(back: QColor, wanted: QColor, other: QColor) -> QColor:
    """``wanted``, or ``other`` when ``wanted`` can hardly be read on ``back``."""
    if contrast(wanted, back) >= 3 or contrast(wanted, back) >= contrast(other, back):
        return wanted
    return other


def mix(first: QColor, second: QColor, ratio: float) -> QColor:
    """``ratio`` of ``first`` plus ``1 - ratio`` of ``second``."""
    return QColor(
        round(first.red() * ratio + second.red() * (1 - ratio)),
        round(first.green() * ratio + second.green() * (1 - ratio)),
        round(first.blue() * ratio + second.blue() * (1 - ratio)),
    )


def css(color: QColor) -> str:
    """``#rrggbb`` for the HTML of the details panes."""
    return color.name()


# ----------------------------------------------------------------------
# Icons
# ----------------------------------------------------------------------

#: Folder of the plugin's own icons.
IMAGES_DIR = DIR_PLUGIN_ROOT / "resources" / "images"

#: The plugin's own icons, by role:
#:
#: * ``plugin``: the plugin itself (Plugins submenu, toolbar button,
#:   settings page), the quadcopter on the navy square;
#: * ``select_all``, ``select_none``: two stacked tick boxes, ticked or
#:   empty (the Layers tab). QGIS's own "select all" icons show selected
#:   map features, a different idea, hence our own;
#: * ``select_default``: a ticked box with a blue "restore" badge, to tick
#:   the default layers again (the Layers tab);
#: * ``fold``, ``unfold``: the chevrons of the choices of the Mission tab; the
#:   arrows of the styles are hardly visible.
#:
#: Settings and Help keep the standard QGIS icons, known to every user.
PLUGIN_ICONS: dict[str, str] = {
    "plugin": "icon-small.svg",
    "select_all": "select_all.svg",
    "select_none": "select_none.svg",
    "select_default": "select_default.svg",
    "fold": "fold.svg",
    "unfold": "unfold.svg",
    "todo": "todo.svg",
}


def plugin_icon(role: str) -> QIcon:
    """One of the plugin's own icons (see :data:`PLUGIN_ICONS`)."""
    return QIcon(str(IMAGES_DIR / PLUGIN_ICONS[role]))


#: Icons of the actions, as candidate QGIS theme file names (the first
#: one found is used) and a short text used when none exists.
ICONS: dict[str, tuple[tuple[str, ...], str]] = {
    "save": (("/mActionFileSave.svg",), "↓"),
    "compare": (("/mActionShowSelectedLayers.svg", "/mActionIdentify.svg"), "≠"),
    "update": (("/mActionRefresh.svg", "/mActionReload.svg"), "⟳"),
    "resolve": (("/mIconWarning.svg",), "⚠"),
    "more": ((), "⋯"),
    "sort": (("/mActionSort.svg", "/sort.svg"), "⇅"),
    "folder": (("/mActionFileOpen.svg", "/mIconFolderOpen.svg"), "▤"),
    "settings": (("/mActionOptions.svg",), "⚙"),
    "new": (("/symbologyAdd.svg", "/mActionAdd.svg"), "+"),
    "edit": (("/mActionToggleEditing.svg",), "✎"),
    "delete": (("/mActionDeleteSelected.svg",), "✕"),
    "duplicate": (("/mActionEditCopy.svg",), "⧉"),
    "import": (("/mActionAddLayer.svg", "/mActionFileOpen.svg"), "⤓"),
    "export": (("/mActionFileSaveAs.svg",), "⤒"),
    "web": (("/mIconGlobe.svg", "/mIconNetwork.svg", "/mIconWms.svg"), "🌐"),
    "help": (("/mActionHelpContents.svg",), "?"),
    # Entries of the plugin menu (gui/main_menu.py).
    "new_mission": (("/mActionFileNew.svg", "/mActionAdd.svg"), "+"),
    "open_mission": (("/mActionFileOpen.svg",), "▤"),
    "go_to": (("/mActionZoomToSelected.svg", "/mActionZoomIn.svg"), "⌖"),
    "new_zone": (("/mActionCapturePolygon.svg", "/mActionAddPolygon.svg"), "+"),
    "record_flight": (("/mActionNewTableRow.svg", "/mActionAdd.svg"), "+"),
    "layers": (("/mActionDataSourceManager.svg", "/mActionAddLayer.svg"), "▤"),
    "tidy": (("/mActionMoveItemsToTop.svg", "/mActionRaiseItems.svg"), "⇅"),
    # States shown in the lists.
    "team": (("/mIconCloud.svg", "/user.svg"), "⇄"),
    "warning": (("/mIconWarning.svg",), "⚠"),
    "error": (("/mIconWarning.svg",), "⚠"),
    "drone": (("/mIconFile.svg",), ""),
}

_cache: dict[str, QIcon | None] = {}


def theme_icon(key: str) -> QIcon | None:
    """The QGIS icon of an action or state, ``None`` if QGIS has none.

    :func:`QgsApplication.iconPath` returns the path in the active theme,
    or in the default theme when the active one lacks the icon; the file is
    then checked, because a missing file would give an empty, invisible
    icon rather than an error.
    """
    if key not in _cache:
        icon = None
        for name in ICONS.get(key, ((), ""))[0]:
            path = QgsApplication.iconPath(name.lstrip("/"))
            if QFile.exists(path):
                icon = QIcon(path)
                break
        _cache[key] = icon
    return _cache[key]


def icon_text(key: str) -> str:
    """Short text replacing the icon ``key`` when QGIS has none."""
    return ICONS.get(key, ((), ""))[1]


def layer_theme_icon(theme: str) -> QIcon:
    """The icon of a theme of the catalogue (``resources/images/themes``), in
    the Layers tab and in the Layers menu."""
    return QIcon(str(IMAGES_DIR / "themes" / f"{theme}.svg"))


def section_icon(section: str) -> QIcon:
    """The icon of a section of the Mission and Team tabs
    (``resources/images/sections``)."""
    return QIcon(str(IMAGES_DIR / "sections" / f"{section}.svg"))


def tab_icon(tab: str) -> QIcon:
    """The icon of a tab of the panel (``resources/images/tabs``), shown when
    there is room for it (see gui/panel_tabs.py)."""
    return QIcon(str(IMAGES_DIR / "tabs" / f"{tab}.svg"))


def tool_button(key: str, tooltip: str, parent=None, text: str = "") -> QToolButton:
    """Square tool button showing the QGIS icon ``key`` (text as fallback).

    :param key: key of :data:`ICONS`.
    :param tooltip: what the button does (always set: icon-only buttons
        must explain themselves).
    :param text: optional text shown beside the icon.
    """
    button = QToolButton(parent)
    button.setToolTip(tooltip)
    button.setAutoRaise(False)
    icon = theme_icon(key)
    if icon is not None:
        button.setIcon(icon)
        button.setIconSize(QSize(18, 18))
    if text:
        button.setText(text)
        style = "ToolButtonTextBesideIcon" if icon is not None else "ToolButtonTextOnly"
    elif icon is not None:
        style = "ToolButtonIconOnly"
    else:
        button.setText(icon_text(key))
        style = "ToolButtonTextOnly"
    button.setToolButtonStyle(qenum(Qt, f"ToolButtonStyle.{style}"))
    return button


#: Object name of the labels of :func:`intro_label`.
INTRO = "intro"


def plain_label(text: str = "") -> QLabel:
    """A label whose text is never read as HTML: names, notes…"""
    label = QLabel(text)
    label.setTextFormat(qenum(Qt, "TextFormat.PlainText"))
    return label


def tooltip(text: str) -> str:
    """A tooltip shown as it is typed: Qt reads as HTML one that looks like
    it, and tooltips have no text format to set."""
    if "<" not in text:
        return text
    return f'<p style="white-space: pre-wrap">{html.escape(text)}</p>'


def menu_text(name: str) -> str:
    """A name in a menu, where ``&`` marks a shortcut."""
    return name.replace("&", "&&")


class HelpLabel(QLabel):
    """Wrapped, left-aligned explanatory text in the secondary colour.

    Used below fields of the settings page, in the footers and in the
    empty states of the pages. The colour is set through the palette, not
    a style sheet, so that the style sheets of QGIS (and of the docks
    around) keep control of everything else; and it is computed when the
    label is **shown**, because only then does the palette reflect the
    style sheet of the widget it was placed in.
    """

    def __init__(self, text: str = "", parent=None):
        super().__init__(text, parent)
        self.setWordWrap(True)
        # Names typed by the user or a colleague are shown as they are; a label
        # with a link asks for RichText.
        self.setTextFormat(qenum(Qt, "TextFormat.PlainText"))
        self.setSizePolicy(
            qenum(QSizePolicy, "Policy.Preferred"),
            qenum(QSizePolicy, "Policy.Minimum"),
        )

    def showEvent(self, event):  # noqa: N802 - Qt override
        """Take the muted colour from the surroundings' current palette."""
        super().showEvent(event)
        source = self.parentWidget() or self
        palette = self.palette()
        text = source.palette().color(palette_role("WindowText"))
        back = source.palette().color(palette_role("Window"))
        palette.setColor(palette_role("WindowText"), mix(text, back, 0.62))
        self.setPalette(palette)


def scrolled(page: QWidget) -> QScrollArea:
    """``page`` in a scroll area without frame: a tall section does not force
    a tall panel (a tab bar is as high as its tallest page)."""
    area = QScrollArea()
    area.setWidgetResizable(True)
    area.setFrameShape(qenum(QFrame, "Shape.NoFrame"))
    area.setWidget(page)
    return area


class WrappedHelpLabel(HelpLabel):
    """A :class:`HelpLabel` exactly as high as its lines, in a scroll area.

    The layouts of a scroll area give a wrapped text the height of a wider
    column (its last line is then missing), and a text holding a link that of
    a narrower one (a blank is left). The label takes the height its lines
    need at its width, when it is resized and when its text changes.
    """

    def setText(self, text: str) -> None:  # noqa: N802 - Qt override
        super().setText(text)
        self._fit()

    def resizeEvent(self, event):  # noqa: N802 - Qt override
        super().resizeEvent(event)
        self._fit()

    def _fit(self) -> None:
        height = self.heightForWidth(self.width())
        if height > 0 and height != self.maximumHeight():
            self.setFixedHeight(height)


class IntroLabel(HelpLabel):
    """A :class:`HelpLabel` without room to spare: outside a scroll area, a
    layout keeps for a wrapped text the height of a narrower column.

    :ivar may_hide: the settings may hide it (*Panel*).
    """

    may_hide = False

    def __init__(self, text: str = "", parent=None):
        super().__init__(text, parent)
        policy = self.sizePolicy()
        policy.setVerticalPolicy(qenum(QSizePolicy, "Policy.Fixed"))
        policy.setHeightForWidth(True)
        self.setSizePolicy(policy)

    def sizeHint(self) -> QSize:  # noqa: N802 - Qt override
        hint = super().sizeHint()
        height = self.heightForWidth(self.width())
        return QSize(hint.width(), height) if height > 0 else hint

    def minimumSizeHint(self) -> QSize:  # noqa: N802 - Qt override
        return QSize(super().minimumSizeHint().width(), self.sizeHint().height())

    def resizeEvent(self, event):  # noqa: N802 - Qt override
        super().resizeEvent(event)
        if event.oldSize().width() != event.size().width():
            self.updateGeometry()


def intro_label(text: str, tooltip: str = "", warning: bool = False) -> QLabel:
    """What a tab or a section does, first thing in it: two lines at most in
    a narrow panel (about 100 characters, French included), the rest in the
    tooltip.

    :param warning: it also warns ("nothing found" never means allowed…): always
        shown, whatever the settings say of these texts.
    """
    label = IntroLabel(text)
    label.setObjectName(INTRO)
    label.setToolTip(tooltip)
    label.may_hide = not warning
    label.setHidden(label.may_hide and not preferences.show_intros())
    return label


def apply_intros(parent: QWidget) -> None:
    """Show or hide the introductions in ``parent``, after the settings."""
    shown = preferences.show_intros()
    for label in parent.findChildren(IntroLabel):
        if label.may_hide:
            label.setHidden(not shown)


def help_label(text: str, parent=None) -> QLabel:
    """A :class:`HelpLabel` (kept as a function for readability at call sites)."""
    return HelpLabel(text, parent)
