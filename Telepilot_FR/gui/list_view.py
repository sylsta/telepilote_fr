# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Sylvain Théry - CNRS - UMR 5281 ART-Dev
"""Two-line lists for the narrow panel.

The Télépilote FR panel is a dock, often a column of 350 to 450 pixels
(and tabified next to FlyPath's). A list with eight columns cannot fit:
the columns get truncated and a horizontal scroll bar appears. The pages
therefore keep their ``QTreeWidget`` and its columns as the *data model*
(sorting, filtering and the tests work on them), but hide every column
except the first, whose rows are drawn by :class:`TwoLineDelegate`:

    ┌──────────────────────────────────────────────┐
    │ ⚠ Mavic 3E n°2                             ⇄ │   name (bold), badges
    │   DJI Mavic 3E · C2 · UAS-FR-123456          │   subtitle (grey)
    └──────────────────────────────────────────────┘

The subtitle, the badges (team library...) and the state (conflict,
unreadable) are stored in item data roles by the pages.
"""

from __future__ import annotations

from qgis.PyQt.QtCore import QPoint, QRect, QSize, Qt
from qgis.PyQt.QtGui import QColor, QFont, QFontMetrics, QIcon, QImage, QPainter
from qgis.PyQt.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QHeaderView,
    QLabel,
    QPushButton,
    QStyle,
    QStyledItemDelegate,
    QStyleOptionViewItem,
    QVBoxLayout,
    QWidget,
)

from Telepilot_FR.gui import style
from Telepilot_FR.toolbelt.compat import qenum


def user_role(offset: int = 0) -> int:
    """``Qt.UserRole + offset`` as a plain int (Qt5 and Qt6).

    PyQt6 enums cannot be added to an int directly; their ``value`` can.
    """
    base = qenum(Qt, "ItemDataRole.UserRole")
    return int(getattr(base, "value", base)) + offset


#: Data roles used by the tabs on column 0 of their rows.
PATH_ROLE = user_role(0)  # str: file of the item
SUBTITLE_ROLE = user_role(1)  # str: second line
BADGES_ROLE = user_role(2)  # list[str]: icon keys of style.ICONS
STATE_ROLE = user_role(3)  # str: "", "conflict" or "error"

STATE_CONFLICT = "conflict"
STATE_ERROR = "error"

#: Size of the state icon and of the badges, in pixels.
ICON_SIZE = 16
#: Space around the texts of a row.
PADDING = 6


def text_flags(*members) -> int:
    """Combine Qt flag members into the int that QPainter.drawText takes."""
    value = 0
    for member in members:
        value |= int(getattr(member, "value", member))
    return value


class TwoLineDelegate(QStyledItemDelegate):
    """Draw a row as a bold title and a grey subtitle, with icons.

    The selection and hover backgrounds are drawn by the current style
    (including the style sheet of the docks around), so the rows look native; only the
    texts and icons are painted here.
    """

    def sizeHint(self, option, index):  # noqa: N802 - Qt override
        """Two lines of text and the padding."""
        metrics = QFontMetrics(option.font)
        height = metrics.height() * 2 + 2 * PADDING
        return QSize(120, max(height, 2 * ICON_SIZE + PADDING))

    def paint(self, painter, option, index):
        """Paint one row (see the module docstring)."""
        opt = QStyleOptionViewItem(option)
        self.initStyleOption(opt, index)
        title = opt.text
        # Let the style paint the background (selection, hover) only.
        opt.text = ""
        opt.icon = QIcon()
        widget = opt.widget
        current_style = widget.style() if widget is not None else QApplication.style()
        current_style.drawControl(
            qenum(QStyle, "ControlElement.CE_ItemViewItem"), opt, painter, widget
        )

        view = widget if widget is not None else self.parent()
        selected = bool(opt.state & qenum(QStyle, "StateFlag.State_Selected"))
        state = index.data(STATE_ROLE) or ""
        subtitle = index.data(SUBTITLE_ROLE) or ""
        badges = index.data(BADGES_ROLE) or []

        palette = view.palette()
        title_color = palette.color(style.palette_role("Text"))
        sub_color = style.muted_color(view)
        if selected:
            back = self._selection_color(opt, current_style, widget, palette)
            title_color = style.readable_on(
                back,
                palette.color(style.palette_role("HighlightedText")),
                title_color,
            )
            sub_color = style.mix(title_color, back, 0.7)
        if state == STATE_ERROR and not selected:
            title_color = style.error_color(view)
        if state and not selected:
            sub_color = (
                style.error_color(view)
                if state == STATE_ERROR
                else style.warning_color(view)
            )

        painter.save()
        rect = opt.rect.adjusted(PADDING, PADDING // 2, -PADDING, -PADDING // 2)
        middle = rect.top() + rect.height() // 2

        # A check box, drawn by the style with the background: texts after it.
        if opt.features & qenum(
            QStyleOptionViewItem, "ViewItemFeature.HasCheckIndicator"
        ):
            box = current_style.subElementRect(
                qenum(QStyle, "SubElement.SE_ItemViewItemCheckIndicator"), opt, widget
            )
            rect.setLeft(box.right() + PADDING)

        # State icon on the left (conflict, unreadable file).
        if state:
            self._paint_icon(painter, "warning", rect.left(), middle, title_color)
            rect.setLeft(rect.left() + ICON_SIZE + PADDING)

        # Badges on the right, from right to left.
        right = rect.right()
        for key in reversed(list(badges)):
            right -= ICON_SIZE
            self._paint_icon(painter, key, right, middle, sub_color)
            right -= 4
        rect.setRight(right - PADDING)

        title_font = QFont(opt.font)
        title_font.setBold(True)
        sub_font = QFont(opt.font)
        if sub_font.pointSizeF() > 0:
            sub_font.setPointSizeF(sub_font.pointSizeF() * 0.9)

        elide = qenum(Qt, "TextElideMode.ElideRight")
        align = text_flags(
            qenum(Qt, "AlignmentFlag.AlignLeft"),
            qenum(Qt, "AlignmentFlag.AlignVCenter"),
        )
        top_rect = QRect(rect.left(), rect.top(), rect.width(), rect.height() // 2)
        bottom_rect = QRect(
            rect.left(), middle, rect.width(), rect.height() - rect.height() // 2
        )
        painter.setFont(title_font)
        painter.setPen(title_color)
        painter.drawText(
            top_rect,
            align,
            QFontMetrics(title_font).elidedText(title, elide, top_rect.width()),
        )
        painter.setFont(sub_font)
        painter.setPen(sub_color)
        painter.drawText(
            bottom_rect,
            align,
            QFontMetrics(sub_font).elidedText(subtitle, elide, bottom_rect.width()),
        )

        # A faint separator between rows, instead of alternating colours.
        separator = style.mix(
            palette.color(style.palette_role("Text")),
            palette.color(style.palette_role("Base")),
            0.12,
        )
        painter.setPen(separator)
        painter.drawLine(
            opt.rect.left(), opt.rect.bottom(), opt.rect.right(), opt.rect.bottom()
        )
        painter.restore()

    @staticmethod
    def _selection_color(opt, current_style, widget, palette) -> QColor:
        """Colour the style gives to this selected row, read on a picture.

        The palette does not tell it: Breeze (KDE) draws the selection paler
        when the list has not the focus, and Windows with its own colour. White
        text on it could not be read.
        """
        alone = QStyleOptionViewItem(opt)
        alone.rect = QRect(QPoint(0, 0), opt.rect.size())
        image = QImage(alone.rect.size(), qenum(QImage, "Format.Format_RGB32"))
        if image.isNull():
            return palette.color(style.palette_role("Highlight"))
        image.fill(palette.color(style.palette_role("Base")))
        painter = QPainter(image)
        current_style.drawControl(
            qenum(QStyle, "ControlElement.CE_ItemViewItem"), alone, painter, widget
        )
        painter.end()
        return image.pixelColor(image.width() // 2, image.height() // 2)

    @staticmethod
    def _paint_icon(painter, key: str, left: int, middle: int, color):
        """Paint the QGIS icon ``key``, or its text replacement."""
        target = QRect(left, middle - ICON_SIZE // 2, ICON_SIZE, ICON_SIZE)
        icon = style.theme_icon(key)
        if icon is not None:
            icon.paint(painter, target)
            return
        painter.setPen(color)
        painter.drawText(
            target,
            text_flags(qenum(Qt, "AlignmentFlag.AlignCenter")),
            style.icon_text(key),
        )


def setup_two_line_tree(tree) -> None:
    """Turn a multi-column ``QTreeWidget`` into a two-line list.

    The columns stay (they hold the data used for sorting and filtering)
    but only the first one is shown, without header, drawn by
    :class:`TwoLineDelegate`, so that nothing is ever cut or scrolled
    horizontally in the narrow dock.
    """
    tree.setHeaderHidden(True)
    tree.setRootIsDecorated(False)
    tree.setAlternatingRowColors(False)
    tree.setUniformRowHeights(True)
    tree.setItemDelegate(TwoLineDelegate(tree))
    tree.setHorizontalScrollBarPolicy(qenum(Qt, "ScrollBarPolicy.ScrollBarAlwaysOff"))
    tree.setSelectionMode(qenum(QAbstractItemView, "SelectionMode.SingleSelection"))
    tree.setSelectionBehavior(qenum(QAbstractItemView, "SelectionBehavior.SelectRows"))
    tree.setTextElideMode(qenum(Qt, "TextElideMode.ElideRight"))
    for column in range(1, tree.columnCount()):
        tree.setColumnHidden(column, True)
    header = tree.header()
    header.setStretchLastSection(False)
    header.setSectionResizeMode(0, qenum(QHeaderView, "ResizeMode.Stretch"))
    tree.setContextMenuPolicy(qenum(Qt, "ContextMenuPolicy.CustomContextMenu"))


def row_height(tree) -> int:
    """Height of one row of a two-line list, in pixels."""
    metrics = QFontMetrics(tree.font())
    return max(metrics.height() * 2 + 2 * PADDING, 2 * ICON_SIZE + PADDING)


class EmptyState(QWidget):
    """What a page shows instead of an empty list: a short text and a button.

    An empty list and an empty details pane are confusing ("is it
    loading? broken?"); this says what the page is for and offers the one
    action that fills it.
    """

    def __init__(self, title: str, text: str, button_text: str, parent=None):
        super().__init__(parent)
        heading = QLabel(title)
        font = heading.font()
        font.setBold(True)
        if font.pointSizeF() > 0:
            font.setPointSizeF(font.pointSizeF() * 1.15)
        heading.setFont(font)
        heading.setWordWrap(True)
        self.button = QPushButton(button_text)
        layout = QVBoxLayout(self)
        layout.addStretch(1)
        layout.addWidget(heading)
        layout.addWidget(style.help_label(text))
        layout.addSpacing(8)
        layout.addWidget(self.button)
        layout.addStretch(2)
        layout.setContentsMargins(16, 16, 16, 16)
