"""Tools ▸ Options ▸ Link types."""

from __future__ import annotations

from dataclasses import replace

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QColorDialog,
    QComboBox,
    QFormLayout,
    QHBoxLayout,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from zettelapp import settings
from zettelapp.core.models import (
    LinkType,
    default_reverse_name,
    least_used_line_style,
    reverse_token,
    reverse_unnamed,
)
from zettelapp.core.textutil import slugify_type
from zettelapp.i18n import _
from zettelapp.ui import theme
from zettelapp.ui.graph_common import draw_edge_label
from zettelapp.ui.link_style import (
    ARROW_TIP_NAMES,
    LINE_STYLE_NAMES,
    LIST_ICON,
    draw_sample,
    sample_icon,
    type_color,
    type_icon,
)
from zettelapp.ui.options import PAGES
from zettelapp.ui.widgets import label, link_button


class _LinkSample(QWidget):
    """A live preview of a link type: two notes joined by a link in its style."""

    def __init__(self):
        super().__init__()
        self.lt: LinkType | None = None
        self.setMinimumHeight(64)
        self.setAccessibleName(_("Preview"))

    def set_type(self, lt: LinkType) -> None:
        self.lt = lt
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        if self.lt is None:
            return
        t = theme.current()
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        box = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        p.setPen(QPen(t.q("border"), 1))
        p.setBrush(t.q("surface_alt"))
        p.drawRoundedRect(box, 6, 6)
        radius, y = 8.0, box.top() + 32
        a = QPointF(box.left() + 40, y)
        b = QPointF(box.right() - 40, y)
        draw_sample(
            p,
            QPointF(a.x() + radius, y),
            QPointF(b.x() - radius - 3, y),
            type_color(self.lt),
            self.lt.line_style,
            self.lt.tip,
            width=2.2,
            start_arrow=self.lt.start_tip,
        )
        font = theme.ui_font(8.5)
        p.setFont(font)
        for centre, name in ((a, _("Note A")), (b, _("Note B"))):
            p.setPen(QPen(t.q("surface"), 2))
            p.setBrush(t.q("text_muted"))
            p.drawEllipse(centre, radius, radius)
            p.setPen(t.q("text_secondary"))
            p.drawText(
                QRectF(centre.x() - 60, y + radius + 3, 120, 18),
                Qt.AlignmentFlag.AlignHCenter,
                name,
            )
        name = self.lt.label.strip() or _("Untitled")
        draw_edge_label(p, QPointF(box.center().x(), y - 15), name, font)
        reverse = self.lt.inverse_label.strip()
        reading = (
            _("Seen from Note B: {reverse}").format(reverse=reverse)
            if self.lt.directed and reverse
            else _("Reads the same from both notes")
        )
        p.setPen(t.q("text_muted"))
        p.drawText(
            QRectF(a.x() + 60, y + 6, b.x() - a.x() - 120, 20),
            Qt.AlignmentFlag.AlignHCenter,
            p.fontMetrics().elidedText(
                reading, Qt.TextElideMode.ElideRight, int(b.x() - a.x() - 120)
            ),
        )
        p.end()


class LinkTypesPage:
    """The Link types page of OptionsDialog."""

    def _link_types(self, lay: QVBoxLayout) -> None:
        lay.addWidget(
            label(
                _(
                    "Typed links say how notes relate. Directed types read differently from "
                    "each side (“Supports” / “Supported by”). Each type has its own colour and "
                    "line, so links stay easy to tell apart in the graph even without colour."
                ),
                "caption",
                wrap=True,
            )
        )
        body = QHBoxLayout()
        body.setSpacing(12)
        left = QVBoxLayout()
        self.types_list = QListWidget()
        self.types_list.setAccessibleName(_("Link types"))
        self.types_list.setIconSize(LIST_ICON)
        self.types_list.setFixedWidth(220)
        # Rows laid out before the stylesheet applies come out too short and overlap
        # until something lays them out again; polishing first gives them their padding.
        self.types_list.ensurePolished()
        self.types_list.currentRowChanged.connect(self._show_type)
        left.addWidget(self.types_list, 1)
        buttons = QHBoxLayout()
        buttons.addWidget(link_button(_("Add link type"), self._add_type))
        self.remove_type_button = link_button(_("Remove"), self._remove_type)
        buttons.addWidget(self.remove_type_button)
        buttons.addStretch(1)
        left.addLayout(buttons)
        body.addLayout(left)

        editor = QWidget()
        editor.setObjectName("Card")
        editor_lay = QVBoxLayout(editor)
        editor_lay.setContentsMargins(16, 14, 16, 14)
        editor_lay.setSpacing(10)
        form = QFormLayout()
        form.setHorizontalSpacing(14)
        self.type_name = QLineEdit()
        self.type_name.setMaxLength(60)
        self.type_name.textEdited.connect(self._type_edited)
        form.addRow(_("Name"), self.type_name)
        self.type_reverse = QLineEdit()
        self.type_reverse.setMaxLength(60)
        self.type_reverse.setToolTip(_("How the link reads from the note it points to"))
        self.type_reverse.textEdited.connect(self._type_edited)
        # Directed comes first: ticking it shows the reverse name below, which an undirected
        # type doesn't have (it reads the same from both notes).
        self.type_directed = QCheckBox(_("Directed: reads differently from each side"))
        self.type_directed.toggled.connect(self._type_edited)
        form.addRow(self.type_directed)  # across the whole form: the texts are long
        self.type_transitive = QCheckBox()  # its text follows the direction, see _refresh_type
        self.type_transitive.setToolTip(
            _(
                "The links that follow are listed under Implied links and can be shown in the "
                "graph. They are worked out, never written into your notes."
            )
        )
        self.type_transitive.toggled.connect(self._type_edited)
        form.addRow(self.type_transitive)
        form.addRow(_("Reverse name"), self.type_reverse)
        self._type_form = form
        self.type_colour = QPushButton()
        self.type_colour.setAccessibleName(_("Colour"))
        self.type_colour.setToolTip(_("Choose a colour"))
        self.type_colour.setCursor(Qt.CursorShape.PointingHandCursor)
        self.type_colour.clicked.connect(self._pick_colour)
        colour_row = QHBoxLayout()
        colour_row.addWidget(self.type_colour)
        colour_row.addStretch(1)
        form.addRow(_("Colour"), colour_row)
        self.type_line = QComboBox()
        self.type_line.setAccessibleName(_("Line style"))
        self.type_line.setIconSize(LIST_ICON)
        for key, name in LINE_STYLE_NAMES.items():
            self.type_line.addItem(_(name), key)
        self.type_line.currentIndexChanged.connect(self._type_edited)
        form.addRow(_("Line"), self.type_line)
        self.type_arrow = QComboBox()
        self.type_arrow.setAccessibleName(_("Arrow tip"))
        self.type_arrow.setIconSize(LIST_ICON)
        self.type_arrow.addItem(_("No tip"), "none")
        for key, name in ARROW_TIP_NAMES.items():
            self.type_arrow.addItem(_(name), key)
        self.type_arrow.currentIndexChanged.connect(self._type_edited)
        form.addRow(_("Arrow tip"), self.type_arrow)
        self.type_start = QComboBox()
        self.type_start.setAccessibleName(_("Tip at the start"))
        self.type_start.setIconSize(LIST_ICON)
        self.type_start.addItem(_("No tip"), "none")
        for key, name in ARROW_TIP_NAMES.items():
            self.type_start.addItem(_(name), key)
        self.type_start.currentIndexChanged.connect(self._type_edited)
        form.addRow(_("Tip at the start"), self.type_start)
        editor_lay.addLayout(form)
        self.type_sample = _LinkSample()
        editor_lay.addWidget(self.type_sample)
        self.type_hint = label("", "caption", wrap=True)
        self.type_hint.setTextFormat(Qt.TextFormat.PlainText)
        editor_lay.addWidget(self.type_hint)
        editor_lay.addStretch(1)
        body.addWidget(editor, 1)
        lay.addLayout(body, 1)
        mirror_row = QHBoxLayout()
        self.link_mirror = QComboBox()
        self.link_mirror.setAccessibleName(_("Write links in both notes"))
        for text, value in (
            (_("Don't change the linked note"), ""),
            (_("Write it at the end of the linked note"), "bottom"),
            (_("Write it at the start of the linked note"), "top"),
        ):
            self.link_mirror.addItem(text, value)
        self.link_mirror.setCurrentIndex(
            max(0, self.link_mirror.findData(settings.get(settings.LINK_MIRROR)))
        )
        mirror_row.addWidget(label(_("When a note links another in its text:")))
        mirror_row.addWidget(self.link_mirror, 1)
        lay.addLayout(mirror_row)
        lay.addWidget(
            label(
                _(
                    "The linked note gets the same link seen from its side (discussed_by::[[A]] "
                    "for discusses::[[B]]), and loses it again when you delete the link."
                ),
                "caption",
                wrap=True,
            )
        )
        self.allow_duplicate = QCheckBox(_("Allow the same link more than once"))
        self.allow_duplicate.setToolTip(
            _(
                "Adding a link that is already there does nothing by default: same notes, "
                "same type, same direction. Tick this to let the repeated link be created."
            )
        )
        self.allow_duplicate.setChecked(bool(settings.get(settings.LINKS_ALLOW_DUPLICATE, False)))
        lay.addWidget(self.allow_duplicate)

        self._removed_types: list[str] = []
        self._types = [
            replace(lt) for lt in (self.window.vault.link_types() if self.window.vault else [])
        ]
        self._loading_type = False
        self._type_editor = editor
        editor.setEnabled(False)
        for lt in self._types:
            self.types_list.addItem(QListWidgetItem(type_icon(lt), lt.label))
        if self._types:
            self.types_list.setCurrentRow(0)

    def _current_type(self) -> LinkType | None:
        row = self.types_list.currentRow()
        return self._types[row] if 0 <= row < len(self._types) else None

    def _show_type(self, row: int) -> None:
        """Fill the editor with the link type in *row*."""
        lt = self._current_type()
        self._type_editor.setEnabled(lt is not None)
        if lt is None:
            self.remove_type_button.setEnabled(False)
            return
        self._loading_type = True
        self.type_name.setText(lt.label)
        self.type_reverse.setText(lt.inverse_label)
        self.type_directed.setChecked(lt.directed)
        self.type_transitive.setChecked(lt.transitive)
        self.type_line.setCurrentIndex(max(0, self.type_line.findData(lt.line_style)))
        self.type_arrow.setCurrentIndex(max(0, self.type_arrow.findData(lt.arrow)))
        self.type_start.setCurrentIndex(max(0, self.type_start.findData(lt.start_arrow)))
        self._loading_type = False
        self.remove_type_button.setEnabled(not lt.builtin)
        self.remove_type_button.setToolTip(
            _("Built-in link types can be renamed and restyled but not removed.")
            if lt.builtin
            else ""
        )
        self._refresh_type()

    def _type_edited(self, *_args) -> None:
        lt = self._current_type()
        if lt is None or self._loading_type:
            return
        # Until the reverse is named, it follows the name: "Nameon" reads "Reverse Nameon".
        follows = self.sender() is not self.type_reverse and reverse_unnamed(lt)
        lt.label = self.type_name.text()
        lt.inverse_label = self.type_reverse.text()
        lt.directed = self.type_directed.isChecked()
        lt.transitive = self.type_transitive.isChecked()
        if follows and lt.directed:
            lt.inverse_label = default_reverse_name(lt.label.strip())
            self.type_reverse.setText(lt.inverse_label)
        lt.line_style = self.type_line.currentData()
        lt.arrow = self.type_arrow.currentData()
        lt.start_arrow = self.type_start.currentData()
        self._refresh_type()

    def _refresh_type(self) -> None:
        """Redraw the previews of the type being edited."""
        lt = self._current_type()
        if lt is None:
            return
        color = type_color(lt)
        item = self.types_list.currentItem()
        item.setText(lt.label.strip() or _("Untitled"))
        item.setIcon(type_icon(lt))
        self._type_form.setRowVisible(self.type_reverse, lt.directed)
        self._type_form.setRowVisible(self.type_arrow, lt.directed)  # no arrow without a direction
        # A directed type is followed one way, an undirected one both ways
        arrow = " → " if lt.directed else " – "
        self.type_transitive.setText(
            _("Transitive: {chain} means {link}").format(
                chain=arrow.join("ABC"), link=arrow.join("AC")
            )
        )
        # an undirected type's tips look the same from both notes
        self._type_form.labelForField(self.type_start).setText(
            _("Tip at the start") if lt.directed else _("Tips at both ends")
        )
        swatch = QPixmap(32, 32)
        swatch.setDevicePixelRatio(2)
        swatch.fill(Qt.GlobalColor.transparent)
        p = QPainter(swatch)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(QPen(theme.current().q("border_strong"), 1))
        p.setBrush(color)
        p.drawRoundedRect(QRectF(1.5, 1.5, 13, 13), 3, 3)
        p.end()
        self.type_colour.setIcon(QIcon(swatch))
        self.type_colour.setText(lt.color.upper())
        for i in range(self.type_line.count()):
            self.type_line.setItemIcon(i, sample_icon(color, self.type_line.itemData(i), None))
        for i in range(self.type_arrow.count()):
            key = self.type_arrow.itemData(i)
            self.type_arrow.setItemIcon(
                i, sample_icon(color, "solid", None if key == "none" else key)
            )
        for i in range(self.type_start.count()):
            key = self.type_start.itemData(i)
            start = None if key == "none" else key
            end = lt.tip if lt.directed else start
            self.type_start.setItemIcon(i, sample_icon(color, "solid", end, start_arrow=start))
        self.type_sample.set_type(lt)
        type_id = lt.id or slugify_type(lt.label)
        reverse = None
        if type_id and lt.directed:
            named = replace(lt, id=type_id)  # a new type gets its id when saved
            reverse = reverse_token(named, [named if t is lt else t for t in self._types])
        if not type_id:
            hint = _("Give the link type a name.")
        elif reverse:
            hint = _("In a note, write {example}, or {reverse} for the other direction.").format(
                example=f"{type_id}::[[…]]", reverse=f"{reverse}::[[…]]"
            )
        else:
            hint = _("In a note, write {example}.").format(example=f"{type_id}::[[…]]")
        if lt.builtin:
            hint += " " + _("Built-in link types can be renamed and restyled but not removed.")
        self.type_hint.setText(hint)

    def _pick_colour(self) -> None:
        lt = self._current_type()
        if lt is None:
            return
        colour = QColorDialog.getColor(QColor(lt.color), self, _("Link colour"))
        if colour.isValid():
            lt.color = colour.name()
            self._refresh_type()

    def _add_type(self) -> None:
        used = [lt.color.lower() for lt in self._types]
        lt = LinkType(
            "",
            _("New link type"),
            default_reverse_name(_("New link type")),
            min(theme.CATEGORICAL_LIGHT, key=used.count),
            line_style=least_used_line_style(self._types),
        )
        self._types.append(lt)
        self.types_list.addItem(QListWidgetItem(type_icon(lt), lt.label))
        self.types_list.setCurrentRow(len(self._types) - 1)
        self.type_name.setFocus()
        self.type_name.selectAll()

    def _remove_type(self) -> None:
        lt = self._current_type()
        if lt is None or lt.builtin:
            return
        if lt.id:
            self._removed_types.append(lt.id)
        row = self.types_list.currentRow()
        del self._types[row]
        self.types_list.takeItem(row)
        self._show_type(self.types_list.currentRow())

    def _save_link_types(self, vault) -> bool:
        """Store the edited link types; False (after saying why) if one can't be saved."""
        taken: set[str] = set()
        for row, lt in enumerate(self._types):
            type_id = lt.id or slugify_type(lt.label)
            problem = None
            if not type_id:
                problem = _("Give the new link type a name.")
            elif type_id in taken:
                problem = _("There is already a link type “{name}”.").format(name=lt.label.strip())
            if problem:
                self.nav.setCurrentRow(PAGES.index("Link types"))
                self.types_list.setCurrentRow(row)
                QMessageBox.warning(self, _("Link types"), problem)
                return False
            taken.add(type_id)
        for type_id in self._removed_types:
            vault.delete_link_type(type_id)
        self._removed_types = []
        for lt in self._types:
            lt.id = vault.save_link_type(replace(lt)).id  # new types keep their id from now on
        self._refresh_type()
        return True
