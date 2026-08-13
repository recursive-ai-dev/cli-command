"""Main application window — assembles all panels and coordinates subsystems.

The :class:`MainWindow` creates the sidebar, chat panel, and diff viewer,
wires up signals between them, and manages the lifecycle of the currently
active project / CLI session.
"""

from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import Optional

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QAction, QKeySequence, QShortcut
from PyQt6.QtWidgets import (
    QApplication,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMenu,
    QMenuBar,
    QMessageBox,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from src.chat.chat_widget import ChatWidget
from src.cli.cli_manager import CLIManager
from src.config.project_config import ProjectConfig
from src.config.settings import Settings
from src.git.diff_viewer import DiffViewer
from src.git.git_manager import GitManager
from src.plugins.plugin_manager import PluginManager
from src.projects.project_manager import ProjectManager
from src.theme import DARK_STYLE, COLORS
from src.widgets.settings_dialog import SettingsDialog
from src.widgets.sidebar import Sidebar

logger = logging.getLogger(__name__)


class MainWindow(QMainWindow):
    """Top-level window that hosts sidebar, chat, and diff viewer.

    Parameters
    ----------
    settings :
        Application settings instance.
    """

    # ------------------------------------------------------------------
    # Construction
    # ------------------------------------------------------------------

    def __init__(self, settings: Settings) -> None:
        super().__init__()
        self._settings = settings

        # --- Core subsystems ---
        self._cli_manager = CLIManager(settings)
        self._git_manager = GitManager()
        self._project_manager = ProjectManager(settings)
        self._plugin_manager = PluginManager(settings)

        # --- Runtime state ---
        self._active_project_id: Optional[str] = None
        self._active_project_path: Optional[str] = None
        self._active_cli_name: Optional[str] = None
        self._current_session_id: Optional[str] = None

        # --- Build UI ---
        self._build_ui()
        self._build_menus()
        self._build_shortcuts()
        self._connect_signals()

        # --- Initialise subsystems ---
        self._init_clis()
        self._refresh_projects()
        self._init_plugins()

        # --- Window geometry ---
        self._restore_geometry()

    # ------------------------------------------------------------------
    # UI assembly
    # ------------------------------------------------------------------

    def _build_ui(self) -> None:
        self.setWindowTitle("AI CLI Chat")
        self.setMinimumSize(900, 600)

        # Central widget with horizontal splitter
        central = QWidget()
        self.setCentralWidget(central)
        root_layout = QHBoxLayout(central)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        # Splitter: sidebar | main content
        self._main_splitter = QSplitter(Qt.Orientation.Horizontal)

        # Sidebar
        self._sidebar = Sidebar()
        self._sidebar.setFixedWidth(
            self._settings.get("app.sidebar_width", 280)
        )
        self._main_splitter.addWidget(self._sidebar)

        # Right panel: vertical splitter with chat and diff viewer
        self._right_splitter = QSplitter(Qt.Orientation.Vertical)

        # Chat panel
        self._chat_widget = ChatWidget()
        self._right_splitter.addWidget(self._chat_widget)

        # Diff viewer
        self._diff_viewer = DiffViewer()
        self._right_splitter.addWidget(self._diff_viewer)

        # Set initial sizes (70% chat, 30% diff)
        self._right_splitter.setSizes([700, 300])
        self._right_splitter.setStretchFactor(0, 7)
        self._right_splitter.setStretchFactor(1, 3)

        self._main_splitter.addWidget(self._right_splitter)
        self._main_splitter.setStretchFactor(0, 0)
        self._main_splitter.setStretchFactor(1, 1)

        root_layout.addWidget(self._main_splitter)

        # Status bar
        self._status_bar = self.statusBar()
        self._status_bar.setObjectName("statusBar")
        self._status_bar_label = QLabel("Ready")
        self._status_bar.addPermanentWidget(self._status_bar_label)

    def _build_menus(self) -> None:
        menubar = self.menuBar()

        # File menu
        file_menu = menubar.addMenu("&File")

        add_project_action = QAction("&Add Project…", self)
        add_project_action.setShortcut(QKeySequence("Ctrl+Shift+O"))
        add_project_action.triggered.connect(self._on_add_project)
        file_menu.addAction(add_project_action)

        new_chat_action = QAction("&New Chat", self)
        new_chat_action.setShortcut(QKeySequence("Ctrl+Shift+N"))
        new_chat_action.triggered.connect(self._on_new_chat)
        file_menu.addAction(new_chat_action)

        file_menu.addSeparator()

        open_settings_action = QAction("&Settings", self)
        open_settings_action.setShortcut(QKeySequence("Ctrl+,"))
        open_settings_action.triggered.connect(self._on_open_settings)
        file_menu.addAction(open_settings_action)

        file_menu.addSeparator()

        quit_action = QAction("&Quit", self)
        quit_action.setShortcut(QKeySequence("Ctrl+Q"))
        quit_action.triggered.connect(self.close)
        file_menu.addAction(quit_action)

        # View menu
        view_menu = menubar.addMenu("&View")

        toggle_diff_action = QAction("Toggle &Diff Panel", self)
        toggle_diff_action.setShortcut(QKeySequence("Ctrl+D"))
        toggle_diff_action.triggered.connect(self._toggle_diff_panel)
        view_menu.addAction(toggle_diff_action)

        refresh_diff_action = QAction("&Refresh Diffs", self)
        refresh_diff_action.triggered.connect(self._on_refresh_diffs)
        view_menu.addAction(refresh_diff_action)

        # Project menu
        project_menu = menubar.addMenu("&Project")

        self._session_history_menu = project_menu.addMenu("&Session History")
        self._session_history_menu.setEnabled(False)

        project_notes_action = QAction("&Edit Notes…", self)
        project_notes_action.triggered.connect(self._on_edit_project_notes)
        project_menu.addAction(project_notes_action)

        # Help menu
        help_menu = menubar.addMenu("&Help")

        about_action = QAction("&About", self)
        about_action.triggered.connect(self._on_about)
        help_menu.addAction(about_action)

    def _build_shortcuts(self) -> None:
        # Ctrl+Enter in chat input is handled by ChatWidget.keyPressEvent
        # Escape to stop running CLI
        escape = QShortcut(QKeySequence(Qt.Key.Key_Escape), self)
        escape.activated.connect(self._on_stop_cli)

    def _connect_signals(self) -> None:
        # Sidebar signals
        self._sidebar.project_selected.connect(self._on_project_selected)
        self._sidebar.add_project_requested.connect(self._on_add_project)
        self._sidebar.remove_project_requested.connect(self._on_remove_project)
        self._sidebar.cli_selected.connect(self._on_cli_selected)
        self._sidebar.settings_requested.connect(self._on_open_settings)

        # Chat signals
        self._chat_widget.message_sent.connect(self._on_message_sent)
        self._chat_widget.stop_requested.connect(self._on_stop_cli)

        # Diff viewer
        self._diff_viewer.commit_made.connect(self._on_commit_made)

        # Window close event
        self._about_to_close = False

    # ------------------------------------------------------------------
    # Subsystem initialisation
    # ------------------------------------------------------------------

    def _init_clis(self) -> None:
        """Detect installed CLIs and populate the sidebar."""
        installed = self._cli_manager.detect_installed()
        cli_info = {}
        all_profiles = self._cli_manager.get_all_profiles()
        for name, cli in installed.items():
            profile = all_profiles.get(name, {})
            cli_info[name] = {
                "display_name": cli.display_name,
                "description": profile.get("description", ""),
                "installed": True,
            }
        # Also add not-installed CLIs for visibility
        for name, cls_info in all_profiles.items():
            if name not in cli_info:
                cli_info[name] = {
                    "display_name": name.replace("-", " ").title(),
                    "description": cls_info.get("description", ""),
                    "installed": False,
                }
        self._sidebar.set_clis(cli_info)

        # Auto-select first installed CLI
        if installed and not self._active_cli_name:
            first_name = next(iter(installed))
            self._on_cli_selected(first_name)

    def _refresh_projects(self) -> None:
        """Reload project list from settings."""
        projects = self._project_manager.get_all_projects()
        self._sidebar.set_projects(projects)

        # Restore active project
        active_id = self._settings.active_project_id
        if active_id:
            self._sidebar.set_active_project(active_id)
            project = self._project_manager.get_project(active_id)
            if project:
                self._switch_to_project(project)

    def _init_plugins(self) -> None:
        """Discover and load enabled plugins."""
        # Build app context
        app_context = {
            "settings": self._settings,
            "project_manager": self._project_manager,
            "cli_manager": self._cli_manager,
            "main_window": self,
        }
        self._plugin_manager.load_enabled_plugins(app_context)

        # Collect plugin-contributed sidebar widgets and chat actions
        for plugin in self._plugin_manager.active_plugins():
            try:
                sidebar_widgets = plugin.get_sidebar_widgets()
                for title, widget in sidebar_widgets:
                    self._sidebar.add_plugin_panel(title, widget)
            except Exception:
                logger.debug(
                    "Plugin %s: get_sidebar_widgets() error",
                    plugin.name, exc_info=True,
                )

    # ------------------------------------------------------------------
    # Project handling
    # ------------------------------------------------------------------

    def _on_add_project(self) -> None:
        """Open a folder picker and add the selected project."""
        folder = QFileDialog.getExistingDirectory(
            self, "Select Project Folder", os.path.expanduser("~")
        )
        if not folder:
            return

        project = self._project_manager.add_project(folder)
        self._refresh_projects()
        self._sidebar.set_active_project(project["id"])
        self._on_project_selected(project["id"])

        logger.info("Added project: %s (%s)", project["name"], folder)

    def _on_remove_project(self, project_id: str) -> None:
        """Remove a project after confirmation."""
        project = self._project_manager.get_project(project_id)
        if not project:
            return

        reply = QMessageBox.question(
            self,
            "Remove Project",
            f"Remove \"{project['name']}\" from the project list?\n"
            f"(Project files on disk will not be deleted.)",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply == QMessageBox.StandardButton.Yes:
            self._project_manager.remove_project(project_id)
            if self._active_project_id == project_id:
                self._active_project_id = None
                self._active_project_path = None
                self._chat_widget.clear_chat()
                self._diff_viewer.set_project_path("")
            self._refresh_projects()

    def _on_project_selected(self, project_id: str) -> None:
        """Handle project selection in the sidebar."""
        project = self._project_manager.get_project(project_id)
        if not project:
            return

        self._switch_to_project(project)

    def _switch_to_project(self, project: dict) -> None:
        """Activate a project: update state, diff viewer, plugins."""
        project_id = project["id"]
        project_path = project["path"]

        # Close previous project in plugins
        if self._active_project_path:
            self._plugin_manager.fire_hook(
                "on_project_closed", self._active_project_path
            )

        self._active_project_id = project_id
        self._active_project_path = project_path
        self._project_manager.set_active(project_id)
        self._sidebar.set_active_project(project_id)

        # Update diff viewer
        self._diff_viewer.set_project_path(project_path)
        if self._settings.get("git.auto_diff", True):
            self._diff_viewer.refresh_diffs()

        # Update status bar
        branch = self._git_manager.get_branch(project_path)
        status_text = f"{project['name']}"
        if branch:
            status_text += f"  •  {branch}"
        self._status_bar_label.setText(status_text)

        # Notify plugins
        self._plugin_manager.fire_hook("on_project_opened", project_path)

        # Update session history menu
        self._update_session_history_menu()

        logger.info("Switched to project: %s", project["name"])

    # ------------------------------------------------------------------
    # CLI handling
    # ------------------------------------------------------------------

    def _on_cli_selected(self, cli_name: str) -> None:
        """Handle CLI selection in the sidebar."""
        cli = self._cli_manager.get_cli(cli_name)
        if cli is None:
            QMessageBox.warning(
                self, "CLI Not Available",
                f"\"{cli_name}\" is not installed or not configured.",
            )
            return

        self._active_cli_name = cli_name
        self._sidebar.set_active_cli(cli_name)
        self._status_bar_label.setText(
            f"{self._status_bar_label.text()}  •  {cli.display_name}"
        )
        logger.info("Selected CLI: %s", cli.display_name)

    # ------------------------------------------------------------------
    # Chat / message handling
    # ------------------------------------------------------------------

    def _on_message_sent(self, message: str) -> None:
        """Handle user sending a message."""
        if not self._active_cli_name:
            QMessageBox.information(
                self, "No CLI Selected",
                "Please select an AI CLI from the sidebar before sending a message.",
            )
            return

        if not self._active_project_path:
            QMessageBox.information(
                self, "No Project",
                "Please open a project before sending a message.",
            )
            return

        # Show user message in chat
        self._chat_widget.add_user_message(message)

        # Fire plugin hook — allow interception
        modified_message = self._plugin_manager.fire_hook(
            "on_message_sent", message, self._active_cli_name
        )
        if modified_message is not None:
            message = modified_message

        # Create session if needed
        if self._current_session_id is None and self._active_project_id is not None:
            project_config = self._project_manager.get_project_config(
                self._active_project_id
            )
            if project_config:
                self._current_session_id = project_config.add_session(
                    self._active_cli_name
                )
                self._plugin_manager.fire_hook(
                    "on_session_started",
                    self._current_session_id,
                    self._active_cli_name,
                )

        # Save user message to session
        if self._active_project_id is not None:
            project_config = self._project_manager.get_project_config(
                self._active_project_id
            )
            if project_config and self._current_session_id:
                project_config.update_session_message(
                    self._current_session_id, "user", message
                )

        # Fire plugin hook for CLI command modification
        cli = self._cli_manager.get_cli(self._active_cli_name)
        if cli is None:
            return

        cmd = cli.build_command(message, self._active_project_path)
        modified_cmd = self._plugin_manager.fire_hook(
            "on_before_cli_run",
            self._active_cli_name,
            cmd,
            self._active_project_path,
        )
        if modified_cmd is not None:
            # The plugin returned a modified command list — run directly
            self._run_modified_command(
                modified_cmd, message, self._active_cli_name
            )
        else:
            # Use the standard CLI manager
            self._chat_widget.set_running(True, cli.display_name)
            raw_lines: list[str] = []

            def on_output(line: str) -> None:
                raw_lines.append(line)
                # Use QTimer.singleShot for thread-safe UI updates
                QApplication.instance().postEvent(
                    self, _OutputEvent(line)
                )

            def on_complete(
                return_code: int, stdout: str, stderr: str
            ) -> None:
                full_raw = "\n".join(raw_lines)
                cleaned, raw = cli.parse_output(stdout, stderr)

                # Fire plugin hook for response modification
                modified_response = self._plugin_manager.fire_hook(
                    "on_message_received",
                    cleaned,
                    self._active_cli_name,
                )
                if modified_response is not None:
                    cleaned = modified_response

                # Update UI on main thread
                def _update() -> None:
                    self._chat_widget.add_assistant_message(
                        content=cleaned,
                        raw_output=full_raw,
                        cli_name=self._active_cli_name or "",
                    )
                    self._chat_widget.set_running(False)

                    # Save assistant message to session
                    if project_config and self._current_session_id:
                        project_config.update_session_message(
                            self._current_session_id,
                            "assistant",
                            cleaned,
                        )

                    # Auto-refresh diffs if enabled
                    if self._settings.get("git.auto_diff", True):
                        self._diff_viewer.refresh_diffs()

                    # Fire after-run hook
                    self._plugin_manager.fire_hook(
                        "on_after_cli_run",
                        self._active_cli_name,
                        return_code,
                        stdout,
                        stderr,
                    )

                QTimer.singleShot(0, _update)

            self._cli_manager.run_cli(
                cli_name=self._active_cli_name,
                message=message,
                cwd=self._active_project_path,
                on_output=on_output,
                on_complete=on_complete,
            )

    def _run_modified_command(
        self, cmd: list[str], message: str, cli_name: str
    ) -> None:
        """Run a command that was modified by a plugin."""
        import subprocess
        import threading

        self._chat_widget.set_running(True, cli_name)

        def _worker() -> None:
            try:
                proc = subprocess.Popen(
                    cmd,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                    cwd=self._active_project_path,
                    start_new_session=True,
                )
                stdout, stderr = proc.communicate(timeout=300)

                def _update() -> None:
                    self._chat_widget.add_assistant_message(
                        content=stdout.strip(),
                        raw_output=stdout,
                        cli_name=cli_name,
                    )
                    self._chat_widget.set_running(False)

                QTimer.singleShot(0, _update)
            except Exception as e:
                QTimer.singleShot(0, lambda: self._chat_widget.set_running(False))
                logger.exception("Modified command failed")

        thread = threading.Thread(target=_worker, daemon=True)
        thread.start()

    def _on_stop_cli(self) -> None:
        """Stop the currently running CLI process."""
        self._cli_manager.kill_running()
        self._chat_widget.set_running(False)
        self._status_bar_label.setText("Stopped")

    def _on_new_chat(self) -> None:
        """Clear the chat and start a new session."""
        self._chat_widget.clear_chat()
        self._current_session_id = None
        self._status_bar_label.setText("New chat")

    # ------------------------------------------------------------------
    # Diff / Git
    # ------------------------------------------------------------------

    def _on_refresh_diffs(self) -> None:
        if self._active_project_path:
            self._diff_viewer.refresh_diffs()

    def _toggle_diff_panel(self) -> None:
        visible = self._diff_viewer.isVisible()
        self._diff_viewer.setVisible(not visible)

    def _on_commit_made(self, commit_hash: str) -> None:
        self._status_bar_label.setText(f"Committed: {commit_hash[:8]}")
        self._plugin_manager.fire_hook(
            "on_git_commit", self._active_project_path, commit_hash
        )
        # Refresh sidebar to update branch badges
        self._refresh_projects()

    # ------------------------------------------------------------------
    # Session history
    # ------------------------------------------------------------------

    def _update_session_history_menu(self) -> None:
        """Rebuild the session history submenu."""
        self._session_history_menu.clear()

        if not self._active_project_id:
            self._session_history_menu.setEnabled(False)
            return

        project_config = self._project_manager.get_project_config(
            self._active_project_id
        )
        if not project_config:
            self._session_history_menu.setEnabled(False)
            return

        # Get sessions from project config
        sessions = project_config._data.get("session_history", [])
        if not sessions:
            no_sessions = QAction("No previous sessions", self)
            no_sessions.setEnabled(False)
            self._session_history_menu.addAction(no_sessions)
            self._session_history_menu.setEnabled(True)
            return

        self._session_history_menu.setEnabled(True)
        for session in reversed(sessions[-20:]):  # Last 20 sessions
            session_id = session.get("id", "")
            cli_name = session.get("cli_name", "")
            created = session.get("created_at", "")
            messages = session.get("messages", [])
            # Create a summary from first user message
            first_msg = ""
            for msg in messages:
                if msg.get("role") == "user":
                    first_msg = msg.get("content", "")[:50]
                    break
            label = f"{cli_name}: {first_msg or 'Empty session'}"
            if created:
                label += f"  ({created[:16]})"

            action = QAction(label, self)
            action.triggered.connect(
                lambda checked, sid=session_id: self._load_session(sid)
            )
            self._session_history_menu.addAction(action)

    def _load_session(self, session_id: str) -> None:
        """Load a previous session's messages into the chat."""
        if not self._active_project_id:
            return

        project_config = self._project_manager.get_project_config(
            self._active_project_id
        )
        if not project_config:
            return

        session = project_config.get_session(session_id)
        if not session:
            return

        self._chat_widget.clear_chat()
        self._current_session_id = session_id

        for msg in session.get("messages", []):
            role = msg.get("role", "")
            content = msg.get("content", "")
            if role == "user":
                self._chat_widget.add_user_message(content)
            elif role == "assistant":
                self._chat_widget.add_assistant_message(
                    content=content, cli_name=self._active_cli_name or ""
                )

        self._status_bar_label.setText(f"Loaded session")

    # ------------------------------------------------------------------
    # Project notes
    # ------------------------------------------------------------------

    def _on_edit_project_notes(self) -> None:
        """Open a dialog to edit project notes."""
        if not self._active_project_id:
            return

        project_config = self._project_manager.get_project_config(
            self._active_project_id
        )
        if not project_config:
            return

        from PyQt6.QtWidgets import QDialog, QDialogButtonBox, QPlainTextEdit

        dialog = QDialog(self)
        dialog.setWindowTitle("Project Notes")
        dialog.setMinimumSize(500, 400)

        layout = QVBoxLayout(dialog)

        title = QLabel("Project Notes")
        title.setObjectName("dialogTitle")
        layout.addWidget(title)

        notes_edit = QPlainTextEdit()
        notes_edit.setPlainText(project_config._data.get("notes", ""))
        layout.addWidget(notes_edit)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok
            | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        layout.addWidget(buttons)

        if dialog.exec() == QDialog.DialogCode.Accepted:
            project_config.set_notes(notes_edit.toPlainText())

    # ------------------------------------------------------------------
    # Settings
    # ------------------------------------------------------------------

    def _on_open_settings(self) -> None:
        dialog = SettingsDialog(
            self._settings,
            self._cli_manager,
            self._plugin_manager,
            parent=self,
        )
        dialog.exec()

    # ------------------------------------------------------------------
    # About
    # ------------------------------------------------------------------

    def _on_about(self) -> None:
        QMessageBox.about(
            self,
            "About AI CLI Chat",
            "<h3>AI CLI Chat</h3>"
            "<p>A desktop interface for chatting with installed AI CLIs.</p>"
            "<p>Built with PyQt6 for Linux.</p>"
            "<p>Version 1.0.0</p>",
        )

    # ------------------------------------------------------------------
    # Window lifecycle
    # ------------------------------------------------------------------

    def _restore_geometry(self) -> None:
        width = self._settings.get("app.window_width", 1400)
        height = self._settings.get("app.window_height", 900)
        self.resize(width, height)

    def closeEvent(self, event) -> None:
        """Save window geometry and clean up on close."""
        # Save window size
        geo = self.geometry()
        self._settings.set("app.window_width", geo.width())
        self._settings.set("app.window_height", geo.height())

        # Save sidebar width
        sidebar_width = self._sidebar.width()
        self._settings.set("app.sidebar_width", sidebar_width)

        # Stop any running CLI
        if self._cli_manager.is_running():
            self._cli_manager.kill_running()

        # Notify plugins
        self._plugin_manager.fire_hook("on_unload")

        event.accept()


# ----------------------------------------------------------------------
# Custom event for thread-safe output delivery
# ----------------------------------------------------------------------


class _OutputEvent:
    """Simple object posted to the main thread for output delivery."""

    def __init__(self, line: str) -> None:
        self.line = line
