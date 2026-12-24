"""Graph page: 2D/3D views, colouring by tag or cluster, grouping and legend."""

from __future__ import annotations

from collections import Counter

from PySide6.QtCore import QEvent, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QAccessible, QColor, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMenu,
    QSpinBox,
    QStackedWidget,
    QStyle,
    QStyledItemDelegate,
    QStyleOptionButton,
    QStyleOptionViewItem,
    QToolButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
    QWidgetAction,
)

from zettelapp import settings
from zettelapp.core.cluster import cluster_notes, embed_notes
from zettelapp.core.diffusion import (
    distance_frames,
    sample_frames,
    similarity_weights,
    weighted_frames,
)
from zettelapp.core.graph import force_layout, merge_reciprocal, subgraph
from zettelapp.core.graph_view import cluster_groups, tag_groups, tag_shown, tag_stand_ins
from zettelapp.core.models import Note
from zettelapp.i18n import _, n_
from zettelapp.ui import icons, theme
from zettelapp.ui.graph2d import Graph2DView
from zettelapp.ui.graph3d import Graph3DView
from zettelapp.ui.graph_common import MAX_GROUP_COLORS, GraphData
from zettelapp.ui.link_style import LIST_ICON, type_icon
from zettelapp.ui.widgets import (
    FlowLayout,
    SearchBox,
    dialog_start,
    label,
    link_button,
    read_as,
    remember_folder,
    tool_button,
)
from zettelapp.ui.workers import run_task

# Layouts and clusterings kept for switching views quickly. Editing a note changes their keys
# (the vault's generation), so without a limit they would pile up for the whole session.
CACHE_SIZE = 8
DIFFUSION_FRAME_MS = 700  # one of the loop's five frames


def _remember(cache: dict, key: tuple, value) -> None:
    cache[key] = value
    while len(cache) > CACHE_SIZE:
        del cache[next(iter(cache))]  # the oldest


def _checked(on: bool) -> Qt.CheckState:
    return Qt.CheckState.Checked if on else Qt.CheckState.Unchecked


def _graph_info(notes: int, links: int, local: bool) -> str:
    """The line under the graph: how many notes and links it draws, and whether it is local."""
    info = [
        n_("{n} note", "{n} notes", notes).format(n=notes),
        n_("{n} link", "{n} links", links).format(n=links),
    ]
    if local:
        info.append(_("local graph"))
    return " · ".join(info)


class _CenteredCheckDelegate(QStyledItemDelegate):
    """Draws the check box in the middle of its cell: Qt parks it at the left edge,
    which reads badly under the centred Mostrar/Agrupar-style headers. A click anywhere
    in the cell ticks it (Qt would only hear one at the left edge, where no box is)."""

    def editorEvent(self, event, model, option, index) -> bool:  # noqa: N802 - Qt API
        state = index.data(Qt.ItemDataRole.CheckStateRole)
        if state is None or not index.flags() & Qt.ItemFlag.ItemIsEnabled:
            return False
        kind = event.type()
        if kind in (QEvent.Type.MouseButtonPress, QEvent.Type.MouseButtonDblClick):
            return event.button() == Qt.MouseButton.LeftButton  # the release ticks
        if kind == QEvent.Type.MouseButtonRelease:
            here = event.button() == Qt.MouseButton.LeftButton
            ticks = here and option.rect.contains(event.position().toPoint())
        else:
            keys = (Qt.Key.Key_Space, Qt.Key.Key_Select)
            ticks = kind == QEvent.Type.KeyPress and event.key() in keys
        if not ticks:
            return False
        on = state in (Qt.CheckState.Checked, 2)
        return model.setData(index, _checked(not on), Qt.ItemDataRole.CheckStateRole)

    def paint(self, painter, option, index) -> None:
        opt = QStyleOptionViewItem(option)
        self.initStyleOption(opt, index)
        opt.text = ""  # these cells hold no text, only the check state
        widget = opt.widget
        style = QApplication.style() if widget is None else widget.style()
        style.drawPrimitive(QStyle.PrimitiveElement.PE_PanelItemViewItem, opt, painter, widget)
        box = QStyleOptionButton()
        box.state = QStyle.StateFlag.State_Enabled
        # PySide6 hands the check state back as the enum or the bare int, depending on version.
        if index.data(Qt.ItemDataRole.CheckStateRole) in (Qt.CheckState.Checked, 2):
            box.state |= QStyle.StateFlag.State_On
        if option.state & QStyle.StateFlag.State_MouseOver:
            box.state |= QStyle.StateFlag.State_MouseOver
        box.rect = style.subElementRect(QStyle.SubElement.SE_CheckBoxIndicator, box, widget)
        box.rect.moveCenter(option.rect.center())
        style.drawPrimitive(QStyle.PrimitiveElement.PE_IndicatorCheckBox, box, painter, widget)


def _popup_button(text: str, icon: str, widget: QWidget, fill) -> QToolButton:
    """A toolbar button opening *widget* (a list of checkboxes); unlike a menu of checkable
    actions it stays open while you tick several boxes. *fill* refreshes it on opening."""
    button = QToolButton()
    button.setIcon(icons.icon(icon))
    button.setText(text)
    button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
    button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
    menu = QMenu(button)
    action = QWidgetAction(menu)
    action.setDefaultWidget(widget)
    menu.addAction(action)

    def _fill_and_size() -> None:
        fill()
        menu.adjustSize()  # the filled list changes the widget's size hint

    menu.aboutToShow.connect(_fill_and_size)
    button.setMenu(menu)
    return button


# The All and None options are ordinary rows at the top of the filter popups; their
# boxes (one per column) apply to that column of every row below.
ALL_KEY = "__all__"
NONE_KEY = "__none__"


def _add_master_row(tree: QTreeWidget, key: str, text: str, columns: tuple[int, ...]) -> None:
    item = QTreeWidgetItem([text, *("" for _unused in columns)])
    item.setData(0, Qt.ItemDataRole.UserRole, key)
    item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
    for column in columns:
        item.setCheckState(column, Qt.CheckState.Unchecked)
        item.setTextAlignment(column, Qt.AlignmentFlag.AlignCenter)
    tree.addTopLevelItem(item)


def _dot(color: QColor) -> QIcon:
    px = QPixmap(28, 28)
    px.setDevicePixelRatio(2)
    px.fill(Qt.GlobalColor.transparent)
    p = QPainter(px)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setBrush(color)
    p.setPen(Qt.PenStyle.NoPen)
    p.drawEllipse(2, 2, 10, 10)
    p.end()
    return QIcon(px)


def _graph_data(
    vault, notes: dict, ids: list[str], links: list, type_map: dict, focus
) -> GraphData:
    """What the views draw: the notes' titles, links, degrees and pictures."""
    degree: Counter[str] = Counter()
    for l in links:
        degree[l.src] += 1
        degree[l.dst] += 1
    images = {}
    for i in ids:
        if notes[i].image:
            path = vault.asset_path(notes[i].image)
            if path:
                images[i] = path
    return GraphData(
        ids,
        {i: notes[i].display_title for i in ids},
        links,
        dict(degree),
        images=images,
        types=type_map,
        focus=focus,
    )


def _layout_key(ids: list[str], links: list, dims: int, group_of: dict | None, seed: int):
    """All that shapes a layout, so an edit that changes none of it (to a note's text, say)
    shows the graph at once. *group_of* is given when groups pull their notes together."""
    pull = None
    if group_of is not None:
        pull = tuple((i, g) for i, g in group_of.items() if g is not None and g < MAX_GROUP_COLORS)
    return dims, seed, tuple(ids), tuple((l.src, l.dst) for l in links), pull


def _lay_out(key: tuple) -> dict:
    dims, seed, ids, edges, pull = key
    return force_layout(
        ids,
        edges,
        dims=dims,
        groups=None if pull is None else dict(pull),
        group_strength=0.0 if pull is None else 0.5,
        seed=seed,
    )


LEGEND_WIDTH = 250
LEGEND_ROOM = 700  # the page width below which the legend folds away


class GraphPage(QWidget):
    openNote = Signal(str)
    nodeMenuRequested = Signal(str, object)
    exportRequested = Signal(set)
    quizRequested = Signal(set)
    status = Signal(str)

    def __init__(self, window):
        super().__init__()
        self.window = window
        self.setObjectName("Page")
        self.focus_id: str | None = None
        self._layouts: dict[tuple, dict] = {}
        self._seed = 1  # Recompute layout starts the next one elsewhere
        self._clusters: dict[tuple, object] = {}
        self._request = 0
        self._computing = False
        # What the graph leaves out, kept between sessions.
        self.hidden_types = set(settings.get_list(settings.GRAPH_HIDDEN_TYPES))
        self.hidden_tags = set(settings.get_list(settings.GRAPH_HIDDEN_TAGS))
        self.ungrouped_tags = set(settings.get_list(settings.GRAPH_UNGROUPED_TAGS))
        self.hidden_notes: set[str] = set()  # left out from a group's menu, until shown again
        # Ticking several boxes in a row redraws once.
        self._filter_timer = QTimer(self, singleShot=True, interval=250, timeout=self.refresh)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(10)

        # The controls wrap onto a second line in a narrow window or a wordy language, rather
        # than making the whole main window that wide.
        bar = FlowLayout(spacing=14)

        def group(*widgets: QWidget) -> None:
            box = QWidget()
            row = QHBoxLayout(box)
            row.setContentsMargins(0, 0, 0, 0)
            row.setSpacing(6)
            for widget in widgets:
                row.addWidget(widget)
            bar.addWidget(box)

        group(label(_("Graph"), "heading"))
        self.scope_group = QButtonGroup(self)
        for i, (text, tip) in enumerate(
            (
                (_("All notes"), _("Show the whole collection")),
                (
                    _("Local"),
                    _(
                        "Show the note open in the editor and the notes a few links away. "
                        "To centre on another note, right-click it and choose "
                        "Show local graph."
                    ),
                ),
            )
        ):
            b = QToolButton()
            b.setText(text)
            b.setToolTip(tip)
            b.setCheckable(True)
            read_as(b, QAccessible.Role.RadioButton)
            self.scope_group.addButton(b, i)
        self.scope_group.button(0).setChecked(True)
        self.depth_spin = QSpinBox()
        self.depth_spin.setRange(1, 5)
        self.depth_spin.setValue(2)
        self.depth_spin.setPrefix(_("Depth "))
        self.depth_spin.setAccessibleName(_("Depth ").strip())
        self.depth_spin.setToolTip(_("Links away from the open note"))
        # Says which note the local graph is about; a click finds it in the graph.
        self.center_button = link_button("", self._find_center)
        self.center_button.setVisible(False)
        group(*self.scope_group.buttons(), self.depth_spin, self.center_button)
        self.dim_group = QButtonGroup(self)
        for i, (text, tip) in enumerate((("2D", _("2D view")), ("3D", _("3D view")))):
            b = QToolButton()
            b.setText(text)
            b.setCheckable(True)
            b.setToolTip(tip)
            read_as(b, QAccessible.Role.RadioButton)
            self.dim_group.addButton(b, i)
        self.dim_group.button(0).setChecked(True)
        group(*self.dim_group.buttons())
        self.color_by = QComboBox()
        self.color_by.setAccessibleName(_("Colour by"))
        self.color_by.addItem(icons.icon("tag"), _("Tags"), "tag")
        self.color_by.addItem(icons.icon("cluster"), _("Clusters: k-means"), "kmeans")
        self.color_by.addItem(icons.icon("cluster"), _("Clusters: hierarchical"), "hierarchical")
        self.color_by.addItem(_("Nothing"), "none")
        self.k = QSpinBox()
        self.k.setRange(0, 20)
        self.k.setSpecialValueText(_("Auto k"))
        self.k.setPrefix("k = ")
        self.k.setAccessibleName(_("Clusters"))
        self.k.setToolTip(
            _(
                "Number of clusters. Auto picks k with the best silhouette score. "
                "It only applies when colouring by clusters."
            )
        )
        self.overlap_box = QCheckBox(_("Overlapping groups"))
        self.overlap_box.setToolTip(
            _(
                "Let a note belong to every group it matches: both clusters when it sits "
                "between two, and all of its tags' groups. Colour and place still follow "
                "its main one."
            )
        )
        self.overlap_box.toggled.connect(lambda _unused: self.refresh())
        group(label(_("Colour by"), "secondary"), self.color_by, self.k, self.overlap_box)
        self.group_box = QCheckBox(_("Group"))
        self.group_box.setChecked(True)
        self.group_box.setToolTip(
            _("Pull notes of the same group together and shade each group's area")
        )
        self.labels_box = QCheckBox(_("Labels"))
        self.labels_box.setChecked(True)

        centered = Qt.AlignmentFlag.AlignCenter
        self.types_list = QTreeWidget()
        self.types_list.setAccessibleName(_("Link types shown in the graph"))
        self.types_list.setRootIsDecorated(False)
        self.types_list.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.types_list.setIconSize(LIST_ICON)
        self.types_list.setHeaderLabels([_("Link types"), _("Show")])
        types_header = self.types_list.header()
        types_header.setStretchLastSection(False)
        types_header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        types_header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.types_list.headerItem().setTextAlignment(1, centered)
        self.types_list.headerItem().setToolTip(1, _("Choose which link types the graph shows"))
        self.types_list.ensurePolished()
        self.types_list.itemChanged.connect(self._type_ticked)
        self.types_list.setItemDelegateForColumn(1, _CenteredCheckDelegate(self.types_list))
        self.implied_box = QCheckBox(_("Show implied links"))
        self.implied_box.setToolTip(
            _("Draw the links that follow from those of a transitive type, fainter than the rest")
        )
        self.implied_box.setChecked(bool(settings.get(settings.GRAPH_IMPLIED, False)))
        self.implied_box.toggled.connect(self._implied_changed)
        types_popup = QWidget()
        types_lay = QVBoxLayout(types_popup)
        types_lay.setContentsMargins(8, 4, 8, 8)
        types_lay.setSpacing(6)
        types_lay.addWidget(self.types_list)
        types_lay.addWidget(self.implied_box)
        self.types_button = _popup_button(_("Link types"), "filter", types_popup, self._fill_types)
        self.types_button.setToolTip(_("Choose which link types the graph shows"))
        self.tags_tree = QTreeWidget()
        self.tags_tree.setAccessibleName(_("Tags in the graph"))
        self.tags_tree.setRootIsDecorated(False)
        self.tags_tree.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.tags_tree.setHeaderLabels([_("Tag"), _("Show"), _("Group")])
        head = self.tags_tree.headerItem()
        head.setToolTip(
            1,
            _(
                "Show the notes with this tag. By default, unticking hides every note "
                "that has the tag even when it has other tags still ticked; the checkbox "
                "below switches to hiding a note only when all of its tags are unticked."
            ),
        )
        head.setToolTip(2, _("Let this tag form a group and count for clusters"))
        header = self.tags_tree.header()
        header.setStretchLastSection(False)
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        for column in (1, 2):  # the two checkbox columns
            head.setTextAlignment(column, centered)
            header.setSectionResizeMode(column, QHeaderView.ResizeMode.ResizeToContents)
            self.tags_tree.setItemDelegateForColumn(column, _CenteredCheckDelegate(self.tags_tree))
        self.tags_tree.ensurePolished()
        self.tags_tree.itemChanged.connect(self._tag_ticked)
        self.any_tag_box = QCheckBox()
        self.any_tag_box.setAccessibleName(_("Tag filter rule"))
        rule_label = QLabel(_("Hide a note when any of its tags is hidden"))
        rule_label.setWordWrap(True)  # wrap to the popup's width; one long line would widen it
        rule_label.setFixedWidth(272)  # the tree is 320 wide: 8px margins, the box, the spacing

        def _click_label(event) -> None:
            QLabel.mouseReleaseEvent(rule_label, event)  # like the checkbox itself: click to toggle
            self.any_tag_box.toggle()

        rule_label.mouseReleaseEvent = _click_label
        self.any_tag_box.setToolTip(
            _(
                "Ticked: unticking one tag hides every note that has it, even when other "
                "tags of the note are still shown. Unticked: a note only leaves the graph "
                "when all of its tags are unticked."
            )
        )
        self.any_tag_box.setChecked(bool(settings.get(settings.GRAPH_TAGS_HIDE_ANY, True)))
        self.any_tag_box.toggled.connect(self._hide_rule_changed)
        tags_popup = QWidget()
        tags_lay = QVBoxLayout(tags_popup)
        tags_lay.setContentsMargins(8, 4, 8, 8)
        tags_lay.setSpacing(4)
        tags_lay.addWidget(self.tags_tree)
        rule_line = QFrame()
        rule_line.setFrameShape(QFrame.Shape.HLine)
        rule_line.setObjectName("ruleLine")
        tags_lay.addWidget(rule_line)
        rule_row = QHBoxLayout()
        rule_row.setSpacing(8)
        gutter = QWidget()
        gutter.setFixedWidth(28)
        gutter_lay = QHBoxLayout(gutter)
        gutter_lay.setContentsMargins(0, 0, 0, 0)
        gutter_lay.addWidget(self.any_tag_box)  # the box centres in the gutter, both axes
        rule_row.addWidget(gutter, 0, Qt.AlignmentFlag.AlignCenter)
        rule_row.addWidget(rule_label, 1)
        tags_lay.addLayout(rule_row)
        self.tags_button = _popup_button(_("Tags"), "tag", tags_popup, self._fill_tags)
        self.tags_button.setToolTip(
            _("Choose which tags the graph shows and which ones form groups")
        )
        group(self.group_box, self.labels_box, self.types_button, self.tags_button)
        self.diffuse_button = QToolButton()
        self.diffuse_button.setText(_("Diffusion"))
        self.diffuse_button.setIcon(icons.icon("play"))
        self.diffuse_button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.diffuse_button.setCheckable(True)
        self.diffuse_button.setToolTip(
            _(
                "Watch the selected note's influence spread through the network (the note "
                "open in the editor if none is selected)"
            )
        )
        self.diffuse_button.toggled.connect(self._diffusion_toggled)
        self.diffuse_measure = QComboBox()
        self.diffuse_measure.setAccessibleName(_("Diffusion measure"))
        self.diffuse_measure.addItem(_("By link distance"), "distance")
        self.diffuse_measure.addItem(_("By links weighted by similarity"), "similarity")
        self.diffuse_measure.setToolTip(
            _(
                "Link distance: one link further at each step. Weighted by similarity: "
                "influence flows more along links between notes alike in meaning."
            )
        )
        self.diffuse_measure.currentIndexChanged.connect(self._restart_diffusion)
        group(self.diffuse_button, self.diffuse_measure)
        self._diffusion: list[dict[str, float]] = []
        self._diffusion_step = 0
        self._diffusion_request = 0
        self._diffusion_timer = QTimer(
            self, interval=DIFFUSION_FRAME_MS, timeout=self._next_diffusion_frame
        )
        self.search = SearchBox(_("Find in graph"))
        self.search.setFixedWidth(200)
        self.search.returnPressed.connect(self._find)
        # It finds as you type, a moment after the last key, as the phone does.
        self._find_timer = QTimer(self, singleShot=True, interval=300)
        self._find_timer.timeout.connect(lambda: self._find(quiet=True))
        self.search.textChanged.connect(self._find_timer.start)
        group(self.search)
        layout.addLayout(bar)

        body = QHBoxLayout()
        body.setSpacing(12)
        canvas = QWidget()
        canvas.setObjectName("Card")
        canvas_layout = QVBoxLayout(canvas)
        canvas_layout.setContentsMargins(1, 1, 1, 1)
        self.stack = QStackedWidget()
        self.view2d = Graph2DView()
        self.view3d = Graph3DView()
        for view in (self.view2d, self.view3d):
            view.nodeActivated.connect(self.openNote)
            view.nodeMenu.connect(self.nodeMenuRequested)
            view.groupMenu.connect(self._group_menu)
            view.nodeSelected.connect(self._selected)
        self.stack.addWidget(self.view2d)
        self.stack.addWidget(self.view3d)
        canvas_layout.addWidget(self.stack)
        tools = QHBoxLayout()
        tools.setContentsMargins(8, 4, 8, 6)
        self.info = label("", "caption")
        tools.addWidget(self.info, 1)
        self.show_hidden = tool_button("view", _("Show hidden notes"), self._show_hidden)
        self.show_hidden.setVisible(False)
        tools.addWidget(self.show_hidden)
        self.spin = tool_button("rotate", _("Rotate automatically (3D)"), checkable=True)
        self.spin.toggled.connect(self.view3d.set_auto_rotate)
        tools.addWidget(self.spin)
        tools.addWidget(tool_button("zoom_out", _("Zoom out"), lambda: self._view().zoom(1 / 1.25)))
        tools.addWidget(tool_button("zoom_in", _("Zoom in"), lambda: self._view().zoom(1.25)))
        tools.addWidget(tool_button("fit", _("Fit to window"), lambda: self._view().fit()))
        tools.addWidget(tool_button("refresh", _("Recompute layout"), self.relayout))
        tools.addWidget(tool_button("image", _("Save as image…"), self.save_image))
        tools.addWidget(
            tool_button(
                "export",
                _("Export these notes…"),
                lambda: self.exportRequested.emit(set(self._ids)),
            )
        )
        canvas_layout.addLayout(tools)
        body.addWidget(canvas, 1)

        legend = self.legend_card = QWidget()
        legend.setObjectName("Card")
        legend.setFixedWidth(LEGEND_WIDTH)
        legend_layout = QVBoxLayout(legend)
        legend_layout.setContentsMargins(12, 12, 12, 12)
        self.legend_title = label(_("Groups"), "section", wrap=True)  # a long note title wraps
        legend_layout.addWidget(self.legend_title)
        self.legend = QListWidget()
        self.legend.setAccessibleName(_("Groups legend"))
        self.legend.setWordWrap(True)
        self.legend.setIconSize(QSize(14, 14))
        self.legend.itemClicked.connect(self._legend_clicked)
        self.legend.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.legend.customContextMenuRequested.connect(self._legend_menu)
        legend_layout.addWidget(self.legend, 2)
        legend_layout.addWidget(label(_("Link types"), "section"))
        self.type_legend = QListWidget()
        self.type_legend.setAccessibleName(_("Link types legend"))
        self.type_legend.setIconSize(LIST_ICON)
        legend_layout.addWidget(self.type_legend, 1)
        self.quality = label("", "caption", wrap=True)
        legend_layout.addWidget(self.quality)
        body.addWidget(legend)
        layout.addLayout(body, 1)

        self.scope_group.idClicked.connect(lambda _unused: self.refresh())
        self.dim_group.idClicked.connect(self._dims_changed)
        self.depth_spin.valueChanged.connect(
            lambda _unused: self.refresh() if self.scope_group.checkedId() == 1 else None
        )
        self.color_by.currentIndexChanged.connect(self._mode_changed)
        self.color_by.currentIndexChanged.connect(lambda _unused: self.refresh())
        self.k.valueChanged.connect(lambda _unused: self.refresh())
        self.group_box.toggled.connect(lambda _unused: self.refresh())
        self.labels_box.toggled.connect(
            lambda _unused: self.refresh()
        )  # layout comes from the cache
        self._ids: list[str] = []
        self._dims_changed(0)
        self._mode_changed()

    def _mode_changed(self, *_args) -> None:
        # k only steers the cluster modes; colouring by tags (the default) ignores it,
        # so the spin says so and stays out of the way instead of quietly doing nothing.
        clustering = self.color_by.currentData() in ("kmeans", "hierarchical")
        self.k.setEnabled(clustering)

    def _view(self):
        return self.view3d if self.dim_group.checkedId() == 1 else self.view2d

    def _dims_changed(self, index: int) -> None:
        self.stop_diffusion()  # before the switch: it clears the view it played in
        self.stack.setCurrentIndex(index)
        self.spin.setVisible(index == 1)
        if index == 0:
            self.spin.setChecked(False)
        self.refresh()

    def show_local(self, note_id: str | None) -> None:
        self.focus_id = note_id
        if note_id:
            self.scope_group.button(1).setChecked(True)
        self.refresh()

    def set_focus_note(self, note_id: str | None) -> None:
        self.focus_id = note_id

    def _find_center(self) -> None:
        if self.focus_id:
            self._view().focus_node(self.focus_id)

    def _show_center(self, local: bool, title: str) -> None:
        if self.scope_group.checkedId() != 1:
            self.center_button.setVisible(False)
            return
        if local:
            short = title if len(title) <= 40 else title[:39] + "…"
            self.center_button.setText(_("Around “{title}”").format(title=short))
            self.center_button.setToolTip(
                _("The local graph is centred on the note open in the editor")
            )
        else:
            self.center_button.setText(_("No note open: showing all notes"))
            self.center_button.setToolTip(_("Open a note to see its local graph"))
        self.center_button.setVisible(True)

    def relayout(self) -> None:
        self._seed += 1
        self._layouts.clear()
        self._clusters.clear()
        self.refresh()

    def invalidate(self) -> None:
        computing, self._computing = self._computing, False
        self._request += 1  # what is being computed is for the previous data or settings
        self._clusters.clear()  # layouts stay: each is kept by all that shaped it
        if computing:
            self.refresh()  # start over, or the page would stay on "Computing layout…"

    # --- data --------------------------------------------------------------

    @staticmethod
    def _fit_popup(view, rows: int, width: int, ceiling: int = 420) -> None:
        # The first row, All, has no picture and is lower than the others
        row = max(view.sizeHintForRow(0), view.sizeHintForRow(rows - 1)) if rows else 24
        header = view.header().sizeHint().height() if isinstance(view, QTreeWidget) else 0
        view.setFixedSize(width, min(ceiling, header + max(rows, 1) * row + 8))

    def _fill_types(self) -> None:
        vault = self.window.vault
        types = vault.link_types() if vault else []
        used = Counter(l.type for l in vault.all_links()) if vault else Counter()
        self.types_list.blockSignals(True)
        self.types_list.clear()
        _add_master_row(self.types_list, ALL_KEY, _("All"), (1,))
        _add_master_row(self.types_list, NONE_KEY, _("None"), (1,))
        for lt in types:
            item = QTreeWidgetItem([f"{lt.label}  ({used.get(lt.id, 0)})", ""])
            item.setIcon(0, type_icon(lt))
            item.setData(0, Qt.ItemDataRole.UserRole, lt.id)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(1, _checked(lt.id not in self.hidden_types))
            item.setTextAlignment(1, Qt.AlignmentFlag.AlignCenter)
            self.types_list.addTopLevelItem(item)
        self.types_list.blockSignals(False)
        self._sync_type_masters()
        self.implied_box.setVisible(any(lt.transitive for lt in types))
        self._fit_popup(self.types_list, len(types) + 2, 260)

    def _implied_changed(self, on: bool) -> None:
        settings.put(settings.GRAPH_IMPLIED, on)
        self._filter_timer.start()

    def _type_ticked(self, item: QTreeWidgetItem, column: int) -> None:
        type_id = item.data(0, Qt.ItemDataRole.UserRole)
        if column != 1:
            return
        if type_id in (ALL_KEY, NONE_KEY):  # the option applies to every type's box
            state = item.checkState(1)
            if state == Qt.CheckState.Checked:
                self._tick_all_types(
                    Qt.CheckState.Checked if type_id == ALL_KEY else Qt.CheckState.Unchecked
                )
            else:
                self._sync_type_masters()  # unticking an option does nothing; it springs back
            return
        if not type_id:
            return
        shown = item.checkState(column) == Qt.CheckState.Checked
        (self.hidden_types.discard if shown else self.hidden_types.add)(type_id)
        settings.put(settings.GRAPH_HIDDEN_TYPES, sorted(self.hidden_types))
        self._sync_type_masters()
        self._filter_timer.start()

    def _tick_all_types(self, state: Qt.CheckState) -> None:
        """All or None: tick or clear every link type's box at once."""
        shown = state == Qt.CheckState.Checked
        self.types_list.blockSignals(True)
        ids = set()
        for i in range(self.types_list.topLevelItemCount()):
            item = self.types_list.topLevelItem(i)
            if item.data(0, Qt.ItemDataRole.UserRole) in (ALL_KEY, NONE_KEY):
                continue
            item.setCheckState(1, state)
            ids.add(item.data(0, Qt.ItemDataRole.UserRole))
        self.types_list.blockSignals(False)
        self.hidden_types = set() if shown else ids
        settings.put(settings.GRAPH_HIDDEN_TYPES, sorted(self.hidden_types))
        self._sync_type_masters()
        self._filter_timer.start()

    def _sync_type_masters(self) -> None:
        """All is ticked only while every box is, None only while none of them is."""
        states = [
            self.types_list.topLevelItem(i).checkState(1) == Qt.CheckState.Checked
            for i in range(self.types_list.topLevelItemCount())
            if self.types_list.topLevelItem(i).data(0, Qt.ItemDataRole.UserRole)
            not in (ALL_KEY, NONE_KEY)
        ]
        if not states:
            return
        self.types_list.blockSignals(True)
        for i in range(self.types_list.topLevelItemCount()):
            item = self.types_list.topLevelItem(i)
            key = item.data(0, Qt.ItemDataRole.UserRole)
            if key == ALL_KEY:
                item.setCheckState(1, _checked(all(states)))
            elif key == NONE_KEY:
                item.setCheckState(1, _checked(not any(states)))
        self.types_list.blockSignals(False)

    def _fill_tags(self) -> None:
        vault = self.window.vault
        tags = vault.all_tags() if vault else []
        self.tags_tree.blockSignals(True)
        self.tags_tree.clear()
        if tags:
            _add_master_row(self.tags_tree, ALL_KEY, _("All"), (1, 2))
            _add_master_row(self.tags_tree, NONE_KEY, _("None"), (1, 2))
        for tag, count in tags:
            item = QTreeWidgetItem([f"#{tag}  ({count})", "", ""])
            item.setData(0, Qt.ItemDataRole.UserRole, tag)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(1, _checked(tag not in self.hidden_tags))
            item.setCheckState(2, _checked(tag not in self.ungrouped_tags))
            for column in (1, 2):
                item.setTextAlignment(column, Qt.AlignmentFlag.AlignCenter)
            self.tags_tree.addTopLevelItem(item)
        if not tags:
            empty = QTreeWidgetItem([_("No tags yet"), "", ""])
            empty.setFlags(Qt.ItemFlag.NoItemFlags)
            self.tags_tree.addTopLevelItem(empty)
        self.tags_tree.blockSignals(False)
        self._sync_tag_masters()
        self._fit_popup(self.tags_tree, len(tags) + 2 if tags else 1, 320, ceiling=340)

    def _tag_ticked(self, item: QTreeWidgetItem, column: int) -> None:
        tag = item.data(0, Qt.ItemDataRole.UserRole)
        if column not in (1, 2):
            return
        if tag in (ALL_KEY, NONE_KEY):  # the option applies to that column of every tag
            state = item.checkState(column)
            if state == Qt.CheckState.Checked:
                self._apply_tag_column(
                    column,
                    Qt.CheckState.Checked if tag == ALL_KEY else Qt.CheckState.Unchecked,
                )
            else:
                self._sync_tag_masters()  # unticking an option does nothing; it springs back
            return
        if not tag:
            return
        on = item.checkState(column) == Qt.CheckState.Checked
        chosen, key = (
            (self.hidden_tags, settings.GRAPH_HIDDEN_TAGS)
            if column == 1
            else (self.ungrouped_tags, settings.GRAPH_UNGROUPED_TAGS)
        )
        (chosen.discard if on else chosen.add)(tag)
        settings.put(key, sorted(chosen))
        self._sync_tag_masters()
        self._filter_timer.start()

    def _hide_rule_changed(self, on: bool) -> None:
        settings.put(settings.GRAPH_TAGS_HIDE_ANY, on)
        self._filter_timer.start()

    def _apply_tag_column(self, column: int, state: Qt.CheckState) -> None:
        """All or None on one column: tick or clear that column of every tag."""
        on = state == Qt.CheckState.Checked
        self.tags_tree.blockSignals(True)
        tags = set()
        for i in range(self.tags_tree.topLevelItemCount()):
            item = self.tags_tree.topLevelItem(i)
            if item.data(0, Qt.ItemDataRole.UserRole) in (ALL_KEY, NONE_KEY):
                continue
            item.setCheckState(column, state)
            tags.add(item.data(0, Qt.ItemDataRole.UserRole))
        self.tags_tree.blockSignals(False)
        chosen = set() if on else tags
        if column == 1:
            self.hidden_tags = chosen
            settings.put(settings.GRAPH_HIDDEN_TAGS, sorted(self.hidden_tags))
        else:
            self.ungrouped_tags = chosen
            settings.put(settings.GRAPH_UNGROUPED_TAGS, sorted(self.ungrouped_tags))
        self._sync_tag_masters()
        self._filter_timer.start()

    def _tag_column_states(self) -> dict[int, list[bool]]:
        """Whether each tag's box is ticked, in each checkbox column (All and None left out)."""
        states: dict[int, list[bool]] = {1: [], 2: []}
        for i in range(self.tags_tree.topLevelItemCount()):
            item = self.tags_tree.topLevelItem(i)
            if item.data(0, Qt.ItemDataRole.UserRole) in (ALL_KEY, NONE_KEY):
                continue
            for column in (1, 2):
                states[column].append(item.checkState(column) == Qt.CheckState.Checked)
        return states

    def _sync_tag_masters(self) -> None:
        """All is ticked only while every box of a column is, None only while none is."""
        states = self._tag_column_states()
        if not states[1]:
            return
        self.tags_tree.blockSignals(True)
        for i in range(self.tags_tree.topLevelItemCount()):
            item = self.tags_tree.topLevelItem(i)
            key = item.data(0, Qt.ItemDataRole.UserRole)
            if key == ALL_KEY:
                for column in (1, 2):
                    item.setCheckState(column, _checked(all(states[column])))
            elif key == NONE_KEY:
                for column in (1, 2):
                    item.setCheckState(column, _checked(not any(states[column])))
        self.tags_tree.blockSignals(False)

    # --- diffusion ------------------------------------------------------------------------

    def _diffusion_toggled(self, on: bool) -> None:
        if on:
            self._start_diffusion()
        else:
            self.stop_diffusion()

    def _restart_diffusion(self) -> None:
        if self.diffuse_button.isChecked():
            self._start_diffusion()

    def stop_diffusion(self) -> None:
        """Back to the usual colours (also when the graph is redrawn or left)."""
        self._diffusion_request += 1
        self._diffusion_timer.stop()
        self._diffusion = []
        if self.diffuse_button.isChecked():
            self.diffuse_button.blockSignals(True)
            self.diffuse_button.setChecked(False)
            self.diffuse_button.blockSignals(False)
        self.diffuse_button.setIcon(icons.icon("play"))
        self.diffuse_button.setText(_("Diffusion"))
        view = self._view()
        if view.data.heat is not None:
            view.data.heat = None
            self._repaint(groups=True)
            vault = self.window.vault
            self._fill_legend(view.data, vault.link_types() if vault is not None else [])

    def _start_diffusion(self) -> None:
        view = self._view()
        data = view.data
        source = view.selected if view.selected in data.titles else None
        source = source or (self.focus_id if self.focus_id in data.titles else None)
        if source is None or self.window.vault is None:
            self.stop_diffusion()
            self.status.emit(_("Select a note in the graph to start a diffusion from."))
            return
        measure = self.diffuse_measure.currentData()
        links = data.own_links
        notes = []
        if measure == "similarity":
            notes = [n for n in map(self.window.vault.get_note, data.ids) if n is not None]
        self._diffusion_request += 1
        request = self._diffusion_request

        def work():
            if measure == "distance":
                return sample_frames(distance_frames(source, links))
            index, x = embed_notes(notes)
            vectors = {note_id: x[index.position[note_id]] for note_id in index.ids}
            return sample_frames(weighted_frames(source, similarity_weights(links, vectors)))

        def done(frames) -> None:
            if request != self._diffusion_request or view is not self._view():
                return
            self._diffusion = frames
            self._diffusion_step = 0
            self.diffuse_button.setIcon(icons.icon("stop"))
            self.diffuse_button.setText(_("Stop"))
            self._show_diffusion_legend(data.titles.get(source, ""))
            self._next_diffusion_frame()
            self._repaint(groups=True)  # the group areas step back while it plays
            self._diffusion_timer.start()

        run_task(work, on_done=done, on_error=lambda _msg: self.stop_diffusion())

    def _next_diffusion_frame(self) -> None:
        if not self._diffusion:
            return
        self._view().data.heat = self._diffusion[self._diffusion_step % len(self._diffusion)]
        self._diffusion_step += 1
        self._repaint()

    def _repaint(self, groups: bool = False) -> None:
        view = self._view()
        if isinstance(view, Graph2DView):
            if groups:
                view.schedule_edges()  # redraws the group areas too
            view.scene().update()
        else:
            view.update()

    def _show_diffusion_legend(self, title: str) -> None:
        data = self._view().data
        short = title if len(title) <= 40 else title[:39] + "…"
        self.legend_title.setText(_("Diffusion from “{title}”").format(title=short))
        self.legend.clear()
        saved = data.heat
        for heat, text in (
            ({"x": 1.0}, _("The most influence")),
            ({"x": 0.4}, _("Some influence")),
            ({"x": 0.05}, _("A little")),
            ({}, _("Not reached yet")),
        ):
            data.heat = heat
            item = QListWidgetItem(_dot(data.node_color("x")), text)
            item.setData(Qt.ItemDataRole.UserRole, None)
            self.legend.addItem(item)
        data.heat = saved
        self.quality.setText(
            _("The influence moves one link further at each step, then starts again.")
            if self.diffuse_measure.currentData() == "distance"
            else _(
                "A random walk with restart: influence flows along links in proportion to "
                "how alike the linked notes are (LSA embeddings), and a share returns to the "
                "start."
            )
        )

    def hideEvent(self, event) -> None:  # noqa: N802
        self.stop_diffusion()
        super().hideEvent(event)

    def _scope_ids(self, local: bool, notes: dict, links: list) -> list[str]:
        """The notes drawn, sorted: those within Depth links of the focus, or all shown."""
        if local:
            return sorted(subgraph([self.focus_id], links, self.depth_spin.value()))
        return sorted(notes)

    def _implied(self, vault, ids: list[str]) -> list:
        """The links that follow from others between the notes drawn, if they are to be shown."""
        if not settings.get(settings.GRAPH_IMPLIED, False):
            return []
        return vault.implied_between(ids, self.hidden_types)

    def _shown_notes(self, vault) -> dict[str, Note]:
        """The notes neither hidden nor filtered out by their tags (the focus always shows)."""
        any_rule = bool(settings.get(settings.GRAPH_TAGS_HIDE_ANY, True))
        return {
            n.id: n
            for n in vault.all_notes()
            if n.id not in self.hidden_notes
            and (n.id == self.focus_id or tag_shown(n, self.hidden_tags, any_rule))
        }

    def refresh(self) -> None:
        vault = self.window.vault
        if vault is None or not self.isVisible():
            return
        self.stop_diffusion()
        types = vault.link_types()
        type_map = {lt.id: lt for lt in types}
        notes = self._shown_notes(vault)
        links = merge_reciprocal(
            (l for l in vault.all_links() if l.type not in self.hidden_types),
            {lt.id for lt in types if not lt.directed},
        )
        local = self.scope_group.checkedId() == 1 and self.focus_id in notes
        self._show_center(local, notes[self.focus_id].display_title if local else "")
        ids = self._scope_ids(local, notes, links)
        id_set = set(ids)
        links = [l for l in links if l.src in id_set and l.dst in id_set]
        self._ids = ids
        data = _graph_data(vault, notes, ids, links, type_map, self.focus_id if local else None)
        data.links = links + self._implied(vault, ids)  # drawn, but they move no note
        mode = self.color_by.currentData()
        dims = 3 if self.dim_group.checkedId() == 1 else 2
        grouping = self.group_box.isChecked() and mode != "none"
        self._request += 1
        request = self._request
        self._computing = True
        self.info.setText(_("Computing layout…"))
        self.status.emit(_("Computing graph layout…"))

        ungrouped = frozenset(self.ungrouped_tags)
        # Read here, on this thread: the worker only looks tags up in it.
        canon = tag_stand_ins(ids, notes, vault.tag_graph(), ungrouped)
        note_payload = [notes[i] for i in ids]
        cluster_key = (
            mode,
            self.k.value(),
            tuple(ids),
            vault.generation,
            ungrouped,
            self.overlap_box.isChecked(),
        )
        cached_clusters = self._clusters.get(cluster_key)
        seed = self._seed  # read here: work() runs on another thread
        layouts = self._layouts  # read there, written only here

        def work():
            group_of: dict[str, int | None] = {}
            names: list[str] = []
            quality = ""
            cluster_result = None
            extras: dict[str, set[int]] = {}
            overlap = self.overlap_box.isChecked()
            if mode == "tag":
                group_of, names, quality, extras = tag_groups(ids, notes, canon, overlap)
            elif mode in ("kmeans", "hierarchical"):
                cluster_result = cached_clusters or cluster_notes(
                    note_payload,
                    mode,
                    self.k.value() or None,
                    ignore_tags=ungrouped,
                    overlap=overlap,
                )
                if cluster_result is not None:
                    group_of, names, quality, extras = cluster_groups(ids, cluster_result)
            layout_key = _layout_key(ids, links, dims, group_of if grouping else None, seed)
            positions = layouts.get(layout_key) or _lay_out(layout_key)
            return group_of, names, quality, positions, cluster_result, extras, layout_key

        def done(result) -> None:
            if request != self._request:
                return
            self._computing = False
            group_of, names, quality, positions, cluster_result, extras, layout_key = result
            if mode in ("kmeans", "hierarchical"):
                _remember(self._clusters, cluster_key, cluster_result)
            _remember(self._layouts, layout_key, positions)
            data.group_of = group_of
            data.group_names = names
            data.extra_groups = extras
            self._view().set_graph(data, positions, grouping, self.labels_box.isChecked())
            self._fill_legend(data, types)
            self.quality.setText(quality)
            self.info.setText(_graph_info(len(ids), len(links), local))
            self.status.emit("")

        run_task(
            work,
            on_done=done,
            on_error=lambda msg: self.info.setText(
                _("Could not draw the graph: {error}").format(error=msg)
            ),
        )

    def _fill_legend(self, data: GraphData, types) -> None:
        self.legend.clear()
        counts: Counter[int] = Counter()
        alone = 0
        for note_id in data.ids:
            groups = data.groups_of(note_id)
            if not groups:
                alone += 1
            for g in groups:
                counts[g] += 1
        mode = self.color_by.currentData()
        self.legend_title.setText({"tag": _("Tags"), "none": _("Groups")}.get(mode, _("Clusters")))
        other = 0
        for g in sorted(k for k in counts if k is not None):
            if g >= MAX_GROUP_COLORS:
                other += counts[g]
                continue
            item = QListWidgetItem(
                _dot(data.group_color(g)), f"{data.group_label(g)}  ({counts[g]})"
            )
            item.setData(Qt.ItemDataRole.UserRole, g)
            self.legend.addItem(item)
        if other or alone:
            item = QListWidgetItem(
                _dot(theme.current().q("text_muted")),
                _("Other / untagged ({n})").format(n=other + alone),
            )
            item.setData(Qt.ItemDataRole.UserRole, -1)
            self.legend.addItem(item)
        self.type_legend.clear()
        used = Counter(l.type for l in data.own_links)
        for lt in types:
            if used.get(lt.id):
                self.type_legend.addItem(
                    QListWidgetItem(type_icon(lt), f"{lt.label}  ({used[lt.id]})")
                )

    def _legend_clicked(self, item: QListWidgetItem) -> None:
        group = item.data(Qt.ItemDataRole.UserRole)
        if group is None:  # the diffusion's key
            return
        view = self._view()
        members = (
            [n for n in view.data.ids if group in view.data.groups_of(n)] if group != -1 else []
        )
        if isinstance(view, Graph2DView):
            view.hover_set = set(members) or None
            view.scene().update()
        else:
            self.status.emit(
                n_("{n} note in this group", "{n} notes in this group", len(members)).format(
                    n=len(members)
                )
            )

    def _legend_menu(self, pos) -> None:
        """A group's name right-clicked in the legend: the menu its area has."""
        item = self.legend.itemAt(pos)
        group = item.data(Qt.ItemDataRole.UserRole) if item else None
        if group is not None and group != -1:  # -1 gathers notes of no group
            self._group_menu(group, self.legend.viewport().mapToGlobal(pos))

    def _group_menu(self, group, where) -> None:
        """A group right-clicked: show or hide it, or work on its notes."""
        data = self._view().data
        members = {n for n in data.ids if group in data.groups_of(n)}
        if not members:
            return
        menu = QMenu(self)
        menu.addSection(data.group_label(group))
        menu.addAction(icons.icon("view"), _("Hide this group"), lambda: self._hide(members))
        if len(members) < len(data.ids):
            menu.addAction(
                icons.icon("filter"),
                _("Show only this group"),
                lambda: self._hide(set(data.ids) - members),
            )
        if self.hidden_notes:
            menu.addAction(_("Show hidden notes"), self._show_hidden)
        menu.addSeparator()
        menu.addAction(
            icons.icon("review"), _("Quiz on this group"), lambda: self.quizRequested.emit(members)
        )
        menu.addAction(
            icons.icon("export"),
            _("Export this group…"),
            lambda: self.exportRequested.emit(members),
        )
        menu.exec(where)

    def _hide(self, notes: set[str]) -> None:
        self.hidden_notes |= notes
        self._update_hidden()

    def _show_hidden(self) -> None:
        self.hidden_notes.clear()
        self._update_hidden()

    def _update_hidden(self) -> None:
        count = len(self.hidden_notes)
        self.show_hidden.setVisible(bool(count))
        self.show_hidden.setToolTip(
            n_("Show {n} hidden note", "Show {n} hidden notes", count).format(n=count)
        )
        self.refresh()

    # In a narrow window (half a screen) the legend folds away and the graph keeps the room.

    def minimumSizeHint(self) -> QSize:  # noqa: N802
        hint = super().minimumSizeHint()
        if not self.legend_card.isHidden():
            hint.setWidth(hint.width() - LEGEND_WIDTH - 12)
        return hint

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self.legend_card.setVisible(event.size().width() >= LEGEND_ROOM)

    def _selected(self, note_id: str) -> None:
        self.status.emit(self._view().data.titles.get(note_id, ""))

    def _find(self, quiet: bool = False) -> None:
        """Select the first note whose title holds the search; *quiet* (while typing) says
        nothing when none does."""
        text = self.search.text().strip().casefold()
        if not text:
            return
        for note_id, title in self._view().data.titles.items():
            if text in (title or "").casefold():
                self._view().focus_node(note_id)
                return
        if not quiet:
            self.status.emit(_("No note in the graph matches that title."))

    def save_image(self) -> None:
        path, _unused = QFileDialog.getSaveFileName(
            self, _("Save graph as image"), dialog_start("Graph.png"), _("PNG image (*.png)")
        )
        if path:
            remember_folder(path)
            self._view().render_image().save(path, "PNG")
            self.window.notify_file(path, _("Graph image saved"))

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        self.refresh()
