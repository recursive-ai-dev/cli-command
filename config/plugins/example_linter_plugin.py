"""Example plugin: adds a pre-commit hook that runs shellcheck or ruff.

This demonstrates the full plugin lifecycle, custom UI panel, and
interception hooks.  Place (or symlink) this file in
``~/.config/ai-cli-chat/plugins/`` to have it auto-discovered.
"""

from __future__ import annotations

import subprocess
import logging
from typing import Any

from src.plugins.plugin_api import Plugin
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QLabel,
    QCheckBox,
    QVBoxLayout,
    QWidget,
    QLineEdit,
)

logger = logging.getLogger(__name__)


class ExamplePlugin(Plugin):
    """Demo plugin that auto-runs linters after CLI execution."""

    @property
    def name(self) -> str:
        return "auto-linter"

    @property
    def version(self) -> str:
        return "0.1.0"

    @property
    def description(self) -> str:
        return "Automatically runs linters (ruff, shellcheck) after AI CLI runs"

    # -- Lifecycle -------------------------------------------------------

    def on_load(self, app_context: dict) -> None:
        self._settings = app_context.get("settings")
        self._enabled_linters = ["ruff"]
        logger.info("Auto-linter plugin loaded")

    def on_unload(self) -> None:
        logger.info("Auto-linter plugin unloaded")

    # -- Hooks ------------------------------------------------------------

    def on_after_cli_run(
        self, cli_name: str, return_code: int, stdout: str, stderr: str
    ) -> None:
        """Run configured linters after a CLI finishes successfully."""
        if return_code != 0:
            return

        if self._settings is None:
            return

        project_path = self._settings.get("active_project_id")
        if not project_path:
            return

        # Get the active project's path
        from src.projects.project_manager import ProjectManager
        pm = ProjectManager(self._settings)
        project = pm.get_project(project_path)
        if not project:
            return

        cwd = project["path"]

        for linter in self._enabled_linters:
            try:
                if linter == "ruff":
                    subprocess.run(
                        ["ruff", "check", "--fix", "."],
                        cwd=cwd,
                        capture_output=True,
                        timeout=30,
                    )
                    logger.info("Ran ruff in %s", cwd)
                elif linter == "shellcheck":
                    subprocess.run(
                        ["shellcheck", "**/*.sh"],
                        cwd=cwd,
                        capture_output=True,
                        timeout=30,
                    )
                    logger.info("Ran shellcheck in %s", cwd)
            except Exception:
                logger.debug("Linter %s failed or not installed", linter)

    def on_message_sent(
        self, message: str, cli_name: str
    ) -> str | None:
        """Example: can intercept and modify messages."""
        # Return None to not modify
        return None

    # -- UI contributions -------------------------------------------------

    def get_settings_widget(self) -> QWidget | None:
        """Return a widget for configuring which linters to run."""
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(0, 0, 0, 0)

        layout.addWidget(QLabel("Auto-run after CLI:"))

        self._ruff_cb = QCheckBox("ruff (Python)")
        self._ruff_cb.setChecked("ruff" in self._enabled_linters)
        self._ruff_cb.toggled.connect(self._toggle_ruff)
        layout.addWidget(self._ruff_cb)

        self._shellcheck_cb = QCheckBox("shellcheck (Shell)")
        self._shellcheck_cb.setChecked("shellcheck" in self._enabled_linters)
        self._shellcheck_cb.toggled.connect(self._toggle_shellcheck)
        layout.addWidget(self._shellcheck_cb)

        layout.addStretch()
        return widget

    def get_sidebar_widgets(self) -> list[tuple[str, QWidget]]:
        """Add a small info panel to the sidebar."""
        info = QLabel("Auto-Linter\nActive linters will run\nafter each CLI response.")
        info.setWordWrap(True)
        info.setStyleSheet("color: #a6adc8; padding: 8px; font-size: 11px;")
        return [("Auto-Linter", info)]

    # -- Internal ---------------------------------------------------------

    def _toggle_ruff(self, checked: bool) -> None:
        if checked and "ruff" not in self._enabled_linters:
            self._enabled_linters.append("ruff")
        elif not checked and "ruff" in self._enabled_linters:
            self._enabled_linters.remove("ruff")

    def _toggle_shellcheck(self, checked: bool) -> None:
        if checked and "shellcheck" not in self._enabled_linters:
            self._enabled_linters.append("shellcheck")
        elif not checked and "shellcheck" in self._enabled_linters:
            self._enabled_linters.remove("shellcheck")


# Module-level instance for auto-discovery
plugin = ExamplePlugin()