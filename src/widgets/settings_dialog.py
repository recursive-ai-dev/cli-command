"""Settings dialog for the application.

A modal :class:`QDialog` with four tabs — **General**, **AI CLIs**, **Git**,
and **Plugins** — that lets the user view and edit every persistent
configuration value.  Changes are written back to the
:class:`~src.config.settings.Settings` instance on *OK*.
"""

from __future__ import annotations

import logging
from typing import Any

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QGroupBox,
    QLabel,
    QLineEdit,
    QPushButton,
    QPlainTextEdit,
    QSpinBox,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from src.theme import COLORS

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Settings dialog
# ---------------------------------------------------------------------------


class SettingsDialog(QDialog):
    """Modal settings dialog backed by the application settings singleton.

    Parameters
    ----------
    settings:
        Application :class:`~src.config.settings.Settings` instance.
    cli_manager:
        Application :class:`~src.cli.cli_manager.CLIManager` instance.
    plugin_manager:
        Application :class:`~src.plugins.plugin_manager.PluginManager` instance.
    parent:
        Parent widget (typically the main window).
    """

    def __init__(
        self,
        settings: Any,
        cli_manager: Any,
        plugin_manager: Any,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._settings = settings
        self._cli_manager = cli_manager
        self._plugin_manager = plugin_manager

        self.setWindowTitle("Settings")
        self.setMinimumSize(560, 480)
        self.resize(640, 560)

        self._cli_widgets: dict[str, dict[str, Any]] = {}
        self._plugin_widgets: dict[str, dict[str, Any]] = {}

        self._build_ui()
        self._load_values()

    # ------------------------------------------------------------------ UI

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 12)
        root.setSpacing(10)

        # Title
        title = QLabel("Settings")
        title.setObjectName("dialogTitle")
        root.addWidget(title)

        # Tab widget
        self._tabs = QTabWidget()
        self._tabs.addTab(self._build_general_tab(), "General")
        self._tabs.addTab(self._build_cli_tab(), "AI CLIs")
        self._tabs.addTab(self._build_git_tab(), "Git")
        self._tabs.addTab(self._build_plugins_tab(), "Plugins")
        root.addWidget(self._tabs, stretch=1)

        # Button box
        button_box = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        button_box.accepted.connect(self._on_accept)
        button_box.rejected.connect(self.reject)
        root.addWidget(button_box)

    # -------------------------------------------------------------- General

    def _build_general_tab(self) -> QWidget:
        page = QWidget()
        form = QFormLayout(page)
        form.setContentsMargins(16, 16, 16, 16)
        form.setSpacing(12)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)

        # Window width
        self._window_width = QSpinBox()
        self._window_width.setRange(800, 3840)
        self._window_width.setSingleStep(50)
        form.addRow("Window width:", self._window_width)

        # Window height
        self._window_height = QSpinBox()
        self._window_height.setRange(600, 2160)
        self._window_height.setSingleStep(50)
        form.addRow("Window height:", self._window_height)

        # Sidebar width
        self._sidebar_width = QSpinBox()
        self._sidebar_width.setRange(200, 500)
        self._sidebar_width.setSingleStep(10)
        form.addRow("Sidebar width:", self._sidebar_width)

        # Chat font family
        self._chat_font_family = QLineEdit()
        self._chat_font_family.setPlaceholderText("JetBrains Mono, Fira Code, monospace")
        form.addRow("Chat font family:", self._chat_font_family)

        # Chat font size
        self._chat_font_size = QSpinBox()
        self._chat_font_size.setRange(8, 32)
        self._chat_font_size.setSingleStep(1)
        form.addRow("Chat font size:", self._chat_font_size)

        return page

    # ---------------------------------------------------------------- CLIs

    def _build_cli_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(10)

        # Build a group for every registered CLI
        try:
            all_profiles = self._cli_manager.get_all_profiles()
        except Exception:
            logger.warning("Could not retrieve CLI profiles", exc_info=True)
            all_profiles = {}

        for cli_name, profile in all_profiles.items():
            group_box = self._build_cli_group(cli_name, profile)
            layout.addWidget(group_box)

        layout.addStretch(1)
        return page

    def _build_cli_group(self, cli_name: str, profile: dict) -> QGroupBox:
        """Build a :class:`QGroupBox` for a single CLI profile."""
        display_name = cli_name.replace("-", " ").title()
        group = QGroupBox(display_name)
        form = QFormLayout(group)
        form.setContentsMargins(12, 20, 12, 12)
        form.setSpacing(10)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)

        # Command
        cmd_input = QLineEdit(str(profile.get("command", "")))
        cmd_input.setPlaceholderText("e.g. aider, claude, codex")
        form.addRow("Command:", cmd_input)

        # Args
        args_input = QLineEdit()
        existing_args = profile.get("args", [])
        if isinstance(existing_args, list):
            args_input.setText(" ".join(existing_args))
        else:
            args_input.setText(str(existing_args))
        args_input.setPlaceholderText("Space-separated arguments")
        form.addRow("Args:", args_input)

        # Extra env vars
        env_input = QPlainTextEdit()
        env_input.setPlaceholderText("KEY=VALUE (one per line)")
        existing_env = profile.get("env", {})
        if isinstance(existing_env, dict):
            lines = [f"{k}={v}" for k, v in existing_env.items() if v is not None]
            env_input.setPlainText("\n".join(lines))
        else:
            env_input.setPlainText("")
        env_input.setMaximumHeight(100)
        form.addRow("Extra env vars:", env_input)

        # Save button
        save_btn = QPushButton("Save")
        save_btn.setFixedWidth(100)
        save_btn.clicked.connect(lambda _checked, n=cli_name: self._save_cli_profile(n))
        form.addRow("", save_btn)

        self._cli_widgets[cli_name] = {
            "command": cmd_input,
            "args": args_input,
            "env": env_input,
        }
        return group

    # ------------------------------------------------------------------ Git

    def _build_git_tab(self) -> QWidget:
        page = QWidget()
        form = QFormLayout(page)
        form.setContentsMargins(16, 16, 16, 16)
        form.setSpacing(12)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)

        # Auto-diff on message
        self._git_auto_diff = QCheckBox("Show diff automatically when a message is sent")
        form.addRow(self._git_auto_diff)

        # Diff context lines
        self._diff_context_lines = QSpinBox()
        self._diff_context_lines.setRange(0, 50)
        self._diff_context_lines.setSingleStep(1)
        self._diff_context_lines.setToolTip(
            "Number of surrounding context lines shown in diff output"
        )
        form.addRow("Diff context lines:", self._diff_context_lines)

        # Commit message template
        self._commit_template = QPlainTextEdit()
        self._commit_template.setPlaceholderText(
            "Commit message template.\n"
            "Leave empty for no template."
        )
        self._commit_template.setMaximumHeight(140)
        form.addRow("Commit template:", self._commit_template)

        return page

    # -------------------------------------------------------------- Plugins

    def _build_plugins_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(10)

        try:
            discovered = self._plugin_manager.discovered_plugins()
        except Exception:
            logger.warning("Could not discover plugins", exc_info=True)
            discovered = []

        enabled_list: list[str] = []
        try:
            enabled_list = list(self._settings.get("plugins.enabled", []))
        except Exception:
            pass

        for plugin_name in discovered:
            plugin = self._plugin_manager._plugins.get(plugin_name)
            if plugin is None:
                continue

            is_enabled = plugin_name in enabled_list

            group = QGroupBox(plugin_name)
            group_form = QFormLayout(group)
            group_form.setContentsMargins(12, 20, 12, 12)
            group_form.setSpacing(8)
            group_form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)

            # Checkbox
            cb = QCheckBox("Enabled")
            cb.setChecked(is_enabled)
            group_form.addRow(cb)

            # Version
            version_label = QLabel(str(getattr(plugin, "version", "—")))
            version_label.setStyleSheet(
                f"color: {COLORS['subtext0']}; background: transparent;"
            )
            group_form.addRow("Version:", version_label)

            # Description
            desc_label = QLabel(str(getattr(plugin, "description", "")))
            desc_label.setWordWrap(True)
            desc_label.setStyleSheet(
                f"color: {COLORS['subtext0']}; background: transparent;"
            )
            group_form.addRow("Description:", desc_label)

            # Toggle button
            toggle_btn = QPushButton("Disable" if is_enabled else "Enable")
            toggle_btn.setFixedWidth(100)
            toggle_btn.clicked.connect(
                lambda _checked, n=plugin_name, b=toggle_btn, c=cb: self._toggle_plugin(n, b, c)
            )
            group_form.addRow("", toggle_btn)

            self._plugin_widgets[plugin_name] = {
                "checkbox": cb,
                "toggle_button": toggle_btn,
                "version_label": version_label,
            }

            layout.addWidget(group)

        if not discovered:
            no_plugins = QLabel("No plugins discovered.")
            no_plugins.setAlignment(Qt.AlignmentFlag.AlignCenter)
            no_plugins.setStyleSheet(f"color: {COLORS['overlay0']}; padding: 32px; background: transparent;")
            layout.addWidget(no_plugins)

        layout.addStretch(1)
        return page

    # ----------------------------------------------------------- load / save

    def _load_values(self) -> None:
        """Populate every widget from the current settings."""
        s = self._settings

        # General
        self._window_width.setValue(int(s.get("app.window_width", 1400)))
        self._window_height.setValue(int(s.get("app.window_height", 900)))
        self._sidebar_width.setValue(int(s.get("app.sidebar_width", 280)))
        self._chat_font_family.setText(str(s.get("app.chat_font_family", "")))
        self._chat_font_size.setValue(int(s.get("app.chat_font_size", 13)))

        # Git
        self._git_auto_diff.setChecked(bool(s.get("git.auto_diff", True)))
        self._diff_context_lines.setValue(int(s.get("git.diff_context_lines", 3)))
        self._commit_template.setPlainText(str(s.get("git.commit_template", "")))

    def get_values(self) -> dict:
        """Return a dict of all current form values.

        The returned dict mirrors the top-level structure of the JSON config
        so the caller can merge it directly.
        """
        # Parse env plain-text into a dict
        cli_profiles: dict[str, dict] = {}
        for cli_name, widgets in self._cli_widgets.items():
            env_text = widgets["env"].toPlainText().strip()
            env_dict: dict[str, str] = {}
            if env_text:
                for line in env_text.splitlines():
                    if "=" in line:
                        key, _, value = line.partition("=")
                        env_dict[key.strip()] = value.strip()

            cli_profiles[cli_name] = {
                "command": widgets["command"].text().strip(),
                "args": widgets["args"].text().strip().split(),
                "env": env_dict,
            }

        return {
            "app": {
                "window_width": self._window_width.value(),
                "window_height": self._window_height.value(),
                "sidebar_width": self._sidebar_width.value(),
                "chat_font_family": self._chat_font_family.text().strip(),
                "chat_font_size": self._chat_font_size.value(),
            },
            "cli_profiles": cli_profiles,
            "git": {
                "auto_diff": self._git_auto_diff.isChecked(),
                "diff_context_lines": self._diff_context_lines.value(),
                "commit_template": self._commit_template.toPlainText(),
            },
        }

    def _on_accept(self) -> None:
        """Persist all values back to settings and close the dialog."""
        try:
            values = self.get_values()

            # App settings
            for key, val in values["app"].items():
                self._settings.set(f"app.{key}", val)

            # Git settings
            for key, val in values["git"].items():
                self._settings.set(f"git.{key}", val)

            # CLI profiles are saved individually via the per-CLI "Save"
            # buttons, but we also persist them on OK for convenience.
            for cli_name, profile in values["cli_profiles"].items():
                try:
                    self._cli_manager.update_profile(cli_name, profile)
                except Exception:
                    logger.exception(
                        "Failed to save CLI profile for '%s' on OK", cli_name
                    )

            logger.info("Settings saved successfully")
            self.accept()
        except Exception:
            logger.exception("Failed to save settings")
            self.reject()

    # ----------------------------------------------------------- CLI helpers

    def _save_cli_profile(self, cli_name: str) -> None:
        """Save a single CLI profile from its widgets."""
        widgets = self._cli_widgets.get(cli_name)
        if widgets is None:
            return

        # Parse env
        env_text = widgets["env"].toPlainText().strip()
        env_dict: dict[str, str] = {}
        if env_text:
            for line in env_text.splitlines():
                if "=" in line:
                    key, _, value = line.partition("=")
                    env_dict[key.strip()] = value.strip()

        profile = {
            "command": widgets["command"].text().strip(),
            "args": widgets["args"].text().strip().split(),
            "env": env_dict,
        }

        try:
            self._cli_manager.update_profile(cli_name, profile)
            logger.info("CLI profile for '%s' saved", cli_name)
        except Exception:
            logger.exception("Failed to save CLI profile for '%s'", cli_name)

    # --------------------------------------------------------- Plugin helpers

    def _toggle_plugin(
        self,
        plugin_name: str,
        toggle_btn: QPushButton,
        checkbox: QCheckBox,
    ) -> None:
        """Enable or disable a plugin and update the UI immediately."""
        is_currently_enabled = checkbox.isChecked()
        if is_currently_enabled:
            # Disable it
            try:
                self._plugin_manager.disable_plugin(plugin_name)
                checkbox.setChecked(False)
                toggle_btn.setText("Enable")
                logger.info("Plugin '%s' disabled", plugin_name)
            except Exception:
                logger.exception("Failed to disable plugin '%s'", plugin_name)
        else:
            # Enable it
            try:
                self._plugin_manager.enable_plugin(plugin_name)
                checkbox.setChecked(True)
                toggle_btn.setText("Disable")
                logger.info("Plugin '%s' enabled", plugin_name)
            except Exception:
                logger.exception("Failed to enable plugin '%s'", plugin_name)