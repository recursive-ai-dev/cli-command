"""Left sidebar navigation widget.

Provides a VS Code–style sidebar with project list, AI CLI list, and
a settings button at the bottom.  The widget emits signals for all
user interactions so the main window can respond without tight coupling.
"""

from __future__ import annotations

import logging
from typing import Any

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QMenu,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from src.theme import COLORS

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Private item widgets
# ---------------------------------------------------------------------------


class _ProjectItem(QWidget):
    """A single project row inside the sidebar project list."""

    clicked = pyqtSignal(str)          # project_id
    remove_requested = pyqtSignal(str) # project_id

    def __init__(
        self,
        project_id: str,
        name: str,
        path: str,
        branch: str | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._project_id = project_id

        self.setObjectName("projectItem")
        self.setProperty("selected", "false")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 4, 0, 4)
        layout.setSpacing(1)

        # Top row: name + optional branch badge
        top_row = QHBoxLayout()
        top_row.setSpacing(6)
        top_row.setContentsMargins(0, 0, 0, 0)

        self._name_label = QLabel(name)
        self._name_label.setStyleSheet("font-weight: bold; font-size: 13px; background: transparent;")
        top_row.addWidget(self._name_label, stretch=1)

        if branch:
            badge = QLabel(branch)
            badge.setObjectName("projectBadge")
            badge.setProperty("branch", "true")
            badge.setText(f"  {branch}  ")
            top_row.addWidget(badge)

        layout.addLayout(top_row)

        # Path row
        self._path_label = QLabel(path)
        self._path_label.setStyleSheet(
            f"font-size: 11px; color: {COLORS['overlay0']}; background: transparent;"
        )
        # Truncate long paths with ellipsis
        self._path_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        layout.addWidget(self._path_label)

        self.setCursor(Qt.CursorShape.PointingHandCursor)

    # -- mouse handling -----------------------------------------------------

    def mousePressEvent(self, event: Any) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(self._project_id)
        super().mousePressEvent(event)

    def contextMenuEvent(self, event: Any) -> None:
        menu = QMenu(self)
        remove_action = menu.addAction("Remove Project")
        action = menu.exec(event.globalPos())
        if action == remove_action:
            self.remove_requested.emit(self._project_id)

    # -- public helpers ------------------------------------------------------

    def set_selected(self, selected: bool) -> None:
        self.setProperty("selected", "true" if selected else "false")
        self.style().unpolish(self)
        self.style().polish(self)


class _CliItem(QWidget):
    """A single CLI row inside the sidebar CLI list."""

    clicked = pyqtSignal(str)  # cli_name

    def __init__(
        self,
        cli_name: str,
        display_name: str,
        description: str,
        installed: bool,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._cli_name = cli_name

        self.setObjectName("cliItem")
        self.setProperty("selected", "false")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 4, 0, 4)
        layout.setSpacing(1)

        # Top row: status dot + display name
        top_row = QHBoxLayout()
        top_row.setSpacing(6)
        top_row.setContentsMargins(0, 0, 0, 0)

        self._dot = QLabel()
        dot_color = COLORS["green"] if installed else COLORS["overlay0"]
        self._dot.setFixedSize(8, 8)
        self._dot.setStyleSheet(
            f"background-color: {dot_color}; border-radius: 4px;"
        )
        top_row.addWidget(self._dot)

        self._name_label = QLabel(display_name)
        self._name_label.setStyleSheet("font-weight: bold; font-size: 13px; background: transparent;")
        top_row.addWidget(self._name_label, stretch=1)

        layout.addLayout(top_row)

        # Description row
        self._desc_label = QLabel(description)
        self._desc_label.setStyleSheet(
            f"font-size: 11px; color: {COLORS['overlay0']}; background: transparent;"
        )
        self._desc_label.setWordWrap(True)
        layout.addWidget(self._desc_label)

        self.setCursor(Qt.CursorShape.PointingHandCursor)

    # -- mouse handling -----------------------------------------------------

    def mousePressEvent(self, event: Any) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(self._cli_name)
        super().mousePressEvent(event)

    # -- public helpers ------------------------------------------------------

    def set_selected(self, selected: bool) -> None:
        self.setProperty("selected", "true" if selected else "false")
        self.style().unpolish(self)
        self.style().polish(self)


# ---------------------------------------------------------------------------
# Main sidebar
# ---------------------------------------------------------------------------


class Sidebar(QWidget):
    """Left-hand navigation sidebar.

    Signals
    -------
    project_selected(str)
        Emitted with a *project_id* when the user clicks a project item.
    add_project_requested()
        Emitted when the user clicks the "+" button under the projects list.
    remove_project_requested(str)
        Emitted with a *project_id* when the user right-clicks a project and
        chooses "Remove Project".
    cli_selected(str)
        Emitted with a *cli_name* when the user clicks a CLI item.
    settings_requested()
        Emitted when the user clicks the "Settings" button at the bottom.
    """

    project_selected = pyqtSignal(str)
    add_project_requested = pyqtSignal()
    remove_project_requested = pyqtSignal(str)
    cli_selected = pyqtSignal(str)
    settings_requested = pyqtSignal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("sidebar")

        # Internal storage for items so we can update selection state.
        self._project_items: dict[str, _ProjectItem] = {}
        self._cli_items: dict[str, _CliItem] = {}

        self._build_ui()

    # ------------------------------------------------------------------ UI

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # ── App title bar ─────────────────────────────────────────────
        title = QLabel("AI CLI Chat")
        title.setObjectName("sidebarTitle")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setStyleSheet(
            "font-size: 16px; font-weight: bold; "
            f"color: {COLORS['text']}; "
            "padding: 12px; background: transparent;"
        )
        root.addWidget(title)

        # ── Projects section ───────────────────────────────────────────
        projects_section = QWidget()
        projects_section.setObjectName("sidebarSection")
        projects_layout = QVBoxLayout(projects_section)
        projects_layout.setContentsMargins(0, 0, 0, 0)
        projects_layout.setSpacing(0)

        projects_title = QLabel("PROJECTS")
        projects_title.setObjectName("sidebarSectionTitle")
        projects_layout.addWidget(projects_title)

        self._project_list_widget = QWidget()
        self._project_list_layout = QVBoxLayout(self._project_list_widget)
        self._project_list_layout.setContentsMargins(0, 0, 0, 0)
        self._project_list_layout.setSpacing(1)
        projects_layout.addWidget(self._project_list_widget)

        add_btn = QPushButton("+")
        add_btn.setFlat(True)
        add_btn.setMaximumHeight(28)
        add_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        add_btn.clicked.connect(self.add_project_requested.emit)
        projects_layout.addWidget(add_btn)

        root.addWidget(projects_section)

        # ── AI CLIs section ────────────────────────────────────────────
        clis_section = QWidget()
        clis_section.setObjectName("sidebarSection")
        clis_layout = QVBoxLayout(clis_section)
        clis_layout.setContentsMargins(0, 0, 0, 0)
        clis_layout.setSpacing(0)

        clis_title = QLabel("AI CLIs")
        clis_title.setObjectName("sidebarSectionTitle")
        clis_layout.addWidget(clis_title)

        self._cli_list_widget = QWidget()
        self._cli_list_layout = QVBoxLayout(self._cli_list_widget)
        self._cli_list_layout.setContentsMargins(0, 0, 0, 0)
        self._cli_list_layout.setSpacing(1)
        clis_layout.addWidget(self._cli_list_widget)

        root.addWidget(clis_section)

        # ── Stretch to push settings button to the bottom ──────────────
        root.addStretch(1)

        # ── Settings button ────────────────────────────────────────────
        settings_btn = QPushButton("\u2699  Settings")
        settings_btn.setFlat(True)
        settings_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        settings_btn.setStyleSheet(
            "QPushButton { text-align: left; padding: 8px 14px; "
            "border: none; background: transparent; border-radius: 4px; }"
            "QPushButton:hover { background-color: #313244; }"
        )
        settings_btn.clicked.connect(self.settings_requested.emit)
        root.addWidget(settings_btn)

    # ---------------------------------------------------------- public API

    def set_projects(self, projects: list[dict]) -> None:
        """Populate the project list.

        Parameters
        ----------
        projects:
            Each dict must have at least ``id``, ``name``, and ``path``.
            The method optionally queries git for the current branch.
        """
        # Clear existing items
        self._clear_layout(self._project_list_layout)
        self._project_items.clear()

        for proj in projects:
            project_id = proj.get("id", "")
            name = proj.get("name", "Unnamed")
            path = proj.get("path", "")

            # Optionally query git for branch name
            branch = self._query_git_branch(path)

            item = _ProjectItem(
                project_id=project_id,
                name=name,
                path=path,
                branch=branch,
                parent=self,
            )
            item.clicked.connect(self.project_selected.emit)
            item.remove_requested.connect(self.remove_project_requested.emit)
            self._project_items[project_id] = item
            self._project_list_layout.addWidget(item)

    def set_active_project(self, project_id: str | None) -> None:
        """Highlight the active project item and clear all others."""
        for pid, item in self._project_items.items():
            item.set_selected(pid == project_id)

    def set_clis(self, clis: dict[str, dict]) -> None:
        """Populate the CLI list.

        Parameters
        ----------
        clis:
            Mapping of *cli_name* → ``{"display_name": str,
            "description": str, "installed": bool}``.
        """
        # Clear existing items
        self._clear_layout(self._cli_list_layout)
        self._cli_items.clear()

        for cli_name, info in clis.items():
            item = _CliItem(
                cli_name=cli_name,
                display_name=info.get("display_name", cli_name),
                description=info.get("description", ""),
                installed=info.get("installed", False),
                parent=self,
            )
            item.clicked.connect(self.cli_selected.emit)
            self._cli_items[cli_name] = item
            self._cli_list_layout.addWidget(item)

    def set_active_cli(self, cli_name: str | None) -> None:
        """Highlight the active CLI item and clear all others."""
        for name, item in self._cli_items.items():
            item.set_selected(name == cli_name)

    # --------------------------------------------------------- private helpers

    @staticmethod
    def _query_git_branch(path: str) -> str | None:
        """Try to detect the current git branch at *path*.

        Uses :class:`~src.git.git_manager.GitManager` if available,
        falling back to a direct ``subprocess`` call so we never crash
        when gitpython is missing.
        """
        try:
            from src.git.git_manager import GitManager
            mgr = GitManager()
            return mgr.get_branch(path)
        except Exception:
            pass

        # Fallback: use subprocess directly
        import subprocess

        try:
            result = subprocess.run(
                ["git", "rev-parse", "--abbrev-ref", "HEAD"],
                cwd=path,
                capture_output=True,
                text=True,
                timeout=5,
            )
            if result.returncode == 0 and result.stdout.strip():
                branch = result.stdout.strip()
                # Skip detached HEAD
                if branch != "HEAD":
                    return branch
        except (OSError, subprocess.TimeoutExpired, FileNotFoundError):
            pass

        return None

    @staticmethod
    def _clear_layout(layout: QVBoxLayout) -> None:
        """Remove all widgets from *layout* and delete them."""
        while layout.count():
            child = layout.takeAt(0)
            widget = child.widget()
            if widget is not None:
                widget.setParent(None)
                widget.deleteLater()

    def add_plugin_panel(self, title: str, widget: QWidget) -> None:
        """Add a plugin-contributed panel to the sidebar.

        The panel is inserted above the stretch spacer and below the CLI
        section.

        Parameters
        ----------
        title:
            Section title displayed above the widget.
        widget:
            The plugin's custom widget.
        """
        # Find the stretch spacer index
        root_layout = self.layout()
        if root_layout is None:
            return

        # Create a section container
        section = QWidget()
        section.setObjectName("sidebarSection")
        section_layout = QVBoxLayout(section)
        section_layout.setContentsMargins(0, 0, 0, 0)
        section_layout.setSpacing(0)

        section_title = QLabel(title.upper())
        section_title.setObjectName("sidebarSectionTitle")
        section_layout.addWidget(section_title)
        section_layout.addWidget(widget)

        # Insert before the stretch (second-to-last item)
        count = root_layout.count()
        root_layout.insertWidget(count - 2, section)