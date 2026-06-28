"""
Sidebar project panel widget.

Displays the user's registered projects in a list with name, Git-branch
badge, and path.  Supports selection, addition, and right-click removal.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from PyQt6.QtCore import QPoint, pyqtSignal, Qt
from PyQt6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QMenu,
    QVBoxLayout,
    QWidget,
)

from src.theme import COLORS

if TYPE_CHECKING:
    from src.git.git_manager import GitManager
    from src.projects.project_manager import ProjectManager

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Custom list-item widget rendered inside each QListWidgetItem
# ---------------------------------------------------------------------------

class _ProjectItemWidget(QWidget):
    """A single project entry used as the item widget in the list.

    Layout::

        ┌──────────────────────────────┐
        │ Project Name      [branch]   │
        │ /absolute/path/to/project    │
        └──────────────────────────────┘
    """

    def __init__(
        self,
        name: str,
        path: str,
        branch: str | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("projectItem")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 6, 8, 6)
        layout.setSpacing(2)

        # -- Top row: name + optional branch badge ----------------------
        top_row = QHBoxLayout()
        top_row.setContentsMargins(0, 0, 0, 0)
        top_row.setSpacing(6)

        name_label = QLabel(name)
        name_label.setStyleSheet(
            "font-weight: 600; font-size: 13px; color: #cdd6f4; background: transparent;"
        )
        top_row.addWidget(name_label)
        top_row.addStretch()

        if branch:
            badge = QLabel(branch)
            badge.setObjectName("projectBadge")
            badge.setProperty("branch", "true")
            badge.setStyleSheet(
                "font-size: 10px; padding: 1px 6px; border-radius: 8px; "
                "color: #a6e3a1; background-color: rgba(166, 227, 161, 0.12);"
            )
            top_row.addWidget(badge)

        layout.addLayout(top_row)

        # -- Subtitle: path ---------------------------------------------
        path_label = QLabel(path)
        path_label.setStyleSheet(
            "font-size: 11px; color: #6c7086; background: transparent;"
        )
        path_label.setWordWrap(False)
        # Elide long paths with CSS
        path_label.setTextInteractionFlags(Qt.TextInteractionFlag.NoTextInteraction)
        layout.addWidget(path_label)


# ---------------------------------------------------------------------------
# Main panel widget
# ---------------------------------------------------------------------------


class ProjectWidget(QWidget):
    """Sidebar panel listing registered projects.

    Signals
    -------
    project_selected(str):
        Emitted with the *project_id* when a project is clicked.
    add_project_requested():
        Emitted when the ``+`` button is pressed.
    remove_project_requested(str):
        Emitted with the *project_id* when the context-menu remove action
        is triggered.
    """

    project_selected = pyqtSignal(str)
    add_project_requested = pyqtSignal()
    remove_project_requested = pyqtSignal(str)

    def __init__(
        self,
        project_manager: ProjectManager,
        git_manager: GitManager,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)

        self._pm = project_manager
        self._git = git_manager
        self._project_ids: list[str] = []  # maps row index → project_id

        self._build_ui()

    # ------------------------------------------------------------- UI build

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # -- Header row: title + add button -----------------------------
        header = QHBoxLayout()
        header.setContentsMargins(10, 8, 6, 4)

        title = QLabel("Projects")
        title.setObjectName("sidebarSectionTitle")
        header.addWidget(title)
        header.addStretch()

        add_btn = QPushButton("+")
        add_btn.setFlat(True)
        add_btn.setFixedSize(24, 24)
        add_btn.setStyleSheet(
            "QPushButton { background: transparent; border: none; color: #cdd6f4; "
            "font-size: 16px; font-weight: bold; border-radius: 4px; }"
            "QPushButton:hover { background-color: #313244; }"
        )
        add_btn.setToolTip("Add project")
        add_btn.clicked.connect(self.add_project_requested.emit)
        header.addWidget(add_btn)

        layout.addLayout(header)

        # -- Project list -----------------------------------------------
        self._list = QListWidget()
        self._list.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self._list.customContextMenuRequested.connect(self._show_context_menu)
        self._list.currentRowChanged.connect(self._on_row_changed)
        layout.addWidget(self._list, stretch=1)

    # --------------------------------------------------------- public API

    def refresh(self) -> None:
        """Reload the project list from :class:`ProjectManager`."""
        self._list.clear()
        self._project_ids.clear()

        projects = self._pm.get_all_projects()

        for proj in projects:
            pid: str = proj.get("id", "")
            name: str = proj.get("name", "Unnamed")
            path: str = proj.get("path", "")

            # Query git branch if available
            branch: str | None = None
            try:
                if self._git.is_git_repo(path):
                    branch = self._git.get_branch(path)
            except Exception:
                pass  # Best-effort — don't crash the UI

            item_widget = _ProjectItemWidget(name, path, branch=branch)

            item = QListWidgetItem(self._list)
            item.setSizeHint(item_widget.sizeHint())
            # Store project_id in the item's data role for retrieval
            item.setData(Qt.ItemDataRole.UserRole, pid)

            self._list.addItem(item)
            self._list.setItemWidget(item, item_widget)
            self._project_ids.append(pid)

    def highlight_active(self, project_id: str | None) -> None:
        """Visually highlight the active project in the list.

        Parameters
        ----------
        project_id:
            The ID of the project to select/highlight, or ``None`` to
            clear the selection.
        """
        if project_id is None:
            self._list.clearSelection()
            return

        for row, pid in enumerate(self._project_ids):
            if pid == project_id:
                self._list.setCurrentRow(row)
                return

    # -------------------------------------------------------- private slots

    def _on_row_changed(self, row: int) -> None:
        """Slot: list selection changed — emit ``project_selected``."""
        if 0 <= row < len(self._project_ids):
            self.project_selected.emit(self._project_ids[row])

    def _show_context_menu(self, pos: QPoint) -> None:
        """Slot: right-click on a list item."""
        item = self._list.itemAt(pos)
        if item is None:
            return

        project_id = item.data(Qt.ItemDataRole.UserRole)
        if not project_id:
            return

        menu = QMenu(self)
        remove_action = menu.addAction("Remove Project")
        action = menu.exec(self._list.mapToGlobal(pos))

        if action == remove_action:
            self.remove_project_requested.emit(project_id)