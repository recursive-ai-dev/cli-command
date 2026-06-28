"""
Visual diff viewer widget for inspecting staged and unstaged changes.

Provides a tabbed per-file view of unified diffs with syntax colouring
(additions in green, removals in red, context in grey) and line-number
columns.
"""

from __future__ import annotations

import logging
from pathlib import PurePosixPath

from PyQt6.QtCore import pyqtSignal, Qt
from PyQt6.QtGui import QColor, QBrush, QTextCharFormat, QTextCursor
from PyQt6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QPlainTextEdit,
    QSizePolicy,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from src.git.git_manager import GitManager
from src.theme import COLORS

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Colour constants (Catppuccin Mocha — kept close to theme.py definitions)
# ---------------------------------------------------------------------------

_COLOR_ADD_BG = QColor(166, 227, 161, 26)       # rgba(166, 227, 161, 0.10) ≈ 26/255
_COLOR_ADD_FG = QColor("#a6e3a1")
_COLOR_REMOVE_BG = QColor(243, 139, 168, 26)    # rgba(243, 139, 168, 0.10)
_COLOR_REMOVE_FG = QColor("#f38ba8")
_COLOR_CONTEXT_FG = QColor("#6c7086")
_COLOR_HEADER_FG = QColor("#89b4fa")
_COLOR_LINENO_FG = QColor("#585b70")


class DiffViewer(QWidget):
    """Tabbed diff viewer with per-file coloured line display.

    Signals
    -------
    commit_made(str):
        Emitted with the commit SHA after a successful commit.
    """

    commit_made = pyqtSignal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("diffViewer")

        self._project_path: str = ""
        self._git = GitManager()

        self._build_ui()

    # ----------------------------------------------------------- UI building

    def _build_ui(self) -> None:
        """Construct the widget layout."""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # -- Header row --------------------------------------------------
        header = QHBoxLayout()
        header.setObjectName("diffHeader")
        header.setContentsMargins(8, 6, 8, 6)

        title = QLabel("Diffs")
        title.setStyleSheet(
            "font-size: 14px; font-weight: bold; color: #cdd6f4;"
        )
        header.addWidget(title)
        header.addStretch()

        self._branch_combo = QComboBox()
        self._branch_combo.setMinimumWidth(140)
        header.addWidget(self._branch_combo)

        refresh_btn = QPushButton("Refresh")
        refresh_btn.clicked.connect(self.refresh_diffs)
        header.addWidget(refresh_btn)

        self._commit_all_btn = QPushButton("Commit All")
        self._commit_all_btn.setStyleSheet(
            "background-color: #a6e3a1; color: #1e1e2e; "
            "font-weight: bold; border: none; border-radius: 6px; "
            "padding: 6px 14px;"
        )
        self._commit_all_btn.clicked.connect(self._on_commit_all_clicked)
        header.addWidget(self._commit_all_btn)

        layout.addLayout(header)

        # -- File tabs ---------------------------------------------------
        self._tab_widget = QTabWidget()
        self._tab_widget.setDocumentMode(True)
        layout.addWidget(self._tab_widget, stretch=1)

        # -- Commit bar at bottom ----------------------------------------
        commit_bar = QHBoxLayout()
        commit_bar.setContentsMargins(8, 4, 8, 6)

        self._commit_input = QLineEdit()
        self._commit_input.setPlaceholderText("Commit message…")
        commit_bar.addWidget(self._commit_input, stretch=1)

        commit_btn = QPushButton("Commit")
        commit_btn.clicked.connect(self._on_commit_clicked)
        commit_bar.addWidget(commit_btn)

        layout.addLayout(commit_bar)

    # -------------------------------------------------------- public API

    def set_project_path(self, path: str) -> None:
        """Store the project root path for Git operations.

        Parameters
        ----------
        path:
            Absolute path to the project / repository root.
        """
        self._project_path = path

        # Populate the branch combo box
        self._branch_combo.clear()
        if self._git.is_git_repo(path):
            for branch in self._git.get_branches(path):
                self._branch_combo.addItem(branch)
            current = self._git.get_branch(path)
            if current:
                idx = self._branch_combo.findText(current)
                if idx >= 0:
                    self._branch_combo.setCurrentIndex(idx)

    def refresh_diffs(self) -> None:
        """Re-compute diffs via :class:`GitManager` and populate tabs."""
        self._tab_widget.clear()

        if not self._project_path or not self._git.is_git_repo(self._project_path):
            return

        diffs = self._git.get_diff(self._project_path, staged=False)
        staged_diffs = self._git.get_diff(self._project_path, staged=True)

        # Merge staged diffs if not already present
        staged_files = {d["file"] for d in staged_diffs}
        all_files = {d["file"] for d in diffs} | staged_files

        for file_diff in diffs:
            file_name = file_diff["file"]
            self.show_file_diff(file_name, file_diff["lines"])

        for file_diff in staged_diffs:
            file_name = file_diff["file"]
            if file_name not in all_files:
                all_files.add(file_name)
            # Only add tab if not already present
            if self._find_tab_index(file_name) < 0:
                self.show_file_diff(file_name, file_diff["lines"])

        # If no changes, show a placeholder
        if self._tab_widget.count() == 0:
            empty = QLabel("  No changes detected.")
            empty.setStyleSheet("color: #585b70; padding: 20px;")
            self._tab_widget.addTab(empty, "No changes")

    # ---------------------------------------------------- single-file view

    def show_file_diff(self, file_name: str, lines: list[dict]) -> None:
        """Create a new tab showing the coloured diff for *file_name*.

        Parameters
        ----------
        file_name:
            Display name / path for the file.
        lines:
            List of parsed diff-line dicts as returned by
            :meth:`GitManager.get_diff`.
        """
        # Remove existing tab if we're refreshing the same file
        existing = self._find_tab_index(file_name)
        if existing >= 0:
            self._tab_widget.removeTab(existing)

        editor = QPlainTextEdit()
        editor.setReadOnly(True)
        editor.setFontFamily("'JetBrains Mono', 'Fira Code', monospace")
        editor.setFontPointSize(12)
        editor.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        editor.setStyleSheet(
            "QPlainTextEdit { background-color: #1e1e2e; border: none; }"
        )

        cursor = editor.textCursor()

        # Pre-defined character formats for each line type
        fmt_header = QTextCharFormat()
        fmt_header.setForeground(QBrush(_COLOR_HEADER_FG))

        fmt_context = QTextCharFormat()
        fmt_context.setForeground(QBrush(_COLOR_CONTEXT_FG))

        fmt_add = QTextCharFormat()
        fmt_add.setForeground(QBrush(_COLOR_ADD_FG))
        fmt_add.setBackground(QBrush(_COLOR_ADD_BG))

        fmt_remove = QTextCharFormat()
        fmt_remove.setForeground(QBrush(_COLOR_REMOVE_FG))
        fmt_remove.setBackground(QBrush(_COLOR_REMOVE_BG))

        fmt_lineno = QTextCharFormat()
        fmt_lineno.setForeground(QBrush(_COLOR_LINENO_FG))

        for line_info in lines:
            line_type = line_info.get("type", "context")
            content = line_info.get("content", "")
            old_ln = line_info.get("old_line")
            new_ln = line_info.get("new_line")

            # Build the line-number prefix: "old  new  "
            old_str = str(old_ln).rjust(4) if old_ln is not None else "    "
            new_str = str(new_ln).rjust(4) if new_ln is not None else "    "
            lineno_prefix = f"{old_str} {new_str} │ "

            # Choose format
            if line_type == "header":
                fmt = fmt_header
            elif line_type == "add":
                fmt = fmt_add
            elif line_type == "remove":
                fmt = fmt_remove
            else:
                fmt = fmt_context

            # Insert the line-number prefix (in grey)
            start_pos = cursor.position()
            cursor.insertText(lineno_prefix)
            end_pos = cursor.position()
            cursor.setPosition(start_pos, QTextCursor.MoveMode.MoveAnchor)
            cursor.setPosition(end_pos, QTextCursor.MoveMode.KeepAnchor)
            cursor.setCharFormat(fmt_lineno)

            # Move cursor to end for the actual content
            cursor.movePosition(QTextCursor.MoveOperation.End)

            # Insert the content with the appropriate format
            cursor.insertText(content + "\n", fmt)

        editor.moveCursor(QTextCursor.MoveOperation.Start)

        # Use just the file basename for the tab label, full path as tooltip
        tab_label = PurePosixPath(file_name).name
        self._tab_widget.addTab(editor, tab_label)
        idx = self._tab_widget.count() - 1
        self._tab_widget.setTabToolTip(idx, file_name)

    # ---------------------------------------------------------- committing

    def commit_changes(self, message: str) -> None:
        """Stage all changes and commit with *message*.

        Emits :attr:`commit_made` with the SHA on success.
        """
        if not message.strip():
            logger.warning("Empty commit message — aborting.")
            return

        if not self._project_path:
            return

        sha = self._git.commit(self._project_path, message, files=None)
        if sha:
            self.commit_made.emit(sha)
            # Refresh the diff view after committing
            self.refresh_diffs()
        else:
            QMessageBox.warning(
                self,
                "Commit failed",
                "Could not create the commit. Check that there are changes "
                "to commit and that Git is configured properly.",
            )

    # -------------------------------------------------------- private slots

    def _on_commit_clicked(self) -> None:
        """Slot: commit button pressed."""
        msg = self._commit_input.text().strip()
        if not msg:
            return
        self.commit_changes(msg)
        self._commit_input.clear()

    def _on_commit_all_clicked(self) -> None:
        """Slot: 'Commit All' button — asks for a message and commits."""
        msg = self._commit_input.text().strip()
        if not msg:
            QMessageBox.information(
                self,
                "Commit All",
                "Enter a commit message in the field below the diffs first.",
            )
            self._commit_input.setFocus()
            return
        self.commit_changes(msg)
        self._commit_input.clear()

    # -------------------------------------------------------- private utils

    def _find_tab_index(self, file_name: str) -> int:
        """Return the tab index whose tooltip matches *file_name*, or -1."""
        for i in range(self._tab_widget.count()):
            if self._tab_widget.tabToolTip(i) == file_name:
                return i
        return -1