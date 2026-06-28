"""
Plugin interface definitions.

All first- and third-party plugins must subclass :class:`Plugin` and
implement the required ``name``, ``version``, and ``description``
properties.  Every lifecycle hook is optional — the base class provides
no-op defaults so a plugin only needs to override the hooks it cares
about.

Typical plugin file::

    from plugins.plugin_api import Plugin

    class MyPlugin(Plugin):
        @property
        def name(self) -> str:  return "my-plugin"
        @property
        def version(self) -> str:  return "1.0.0"
        @property
        def description(self) -> str:  return "Does cool things"

        def on_load(self, app_context: dict) -> None:
            self._settings = app_context["settings"]

    plugin = MyPlugin()  # discovered by PluginManager
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from PyQt6.QtWidgets import QWidget


class Plugin(ABC):
    """Abstract base class that every plugin must extend.

    Required properties
    -------------------
    * ``name``        — unique slug identifying the plugin
    * ``version``     — PEP 440 compatible version string
    * ``description`` — human-readable summary

    The module must also expose a module-level ``plugin`` variable that
    holds an instance of the ``Plugin`` subclass so the
    :class:`~plugins.plugin_manager.PluginManager` can discover it.
    """

    # ---- required metadata ------------------------------------------------

    @property
    @abstractmethod
    def name(self) -> str:
        """Unique identifier for this plugin (e.g. ``"my-plugin"``)."""

    @property
    @abstractmethod
    def version(self) -> str:
        """PEP 440 version string (e.g. ``"1.2.3"``)."""

    @property
    @abstractmethod
    def description(self) -> str:
        """Short human-readable description."""

    # ---- lifecycle hooks (all optional — default to no-op) ----------------

    def on_load(self, app_context: dict) -> None:
        """Called once when the plugin is loaded and enabled.

        Parameters
        ----------
        app_context:
            Dictionary with application-level services:

            * ``settings`` — :class:`~config.settings.Settings` instance
            * ``project_manager`` — project manager object (may be ``None`` during early load)
            * ``cli_manager`` — CLI manager object
            * ``main_window`` — the primary ``QMainWindow`` (``None`` during early load)
        """

    def on_unload(self) -> None:
        """Called when the plugin is disabled or removed.

        Use this to release resources, disconnect signals, etc.
        """

    def on_project_opened(self, project_path: str) -> None:
        """Fired after the user opens a project."""

    def on_project_closed(self, project_path: str) -> None:
        """Fired when the active project is closed."""

    def on_session_started(self, session_id: str, cli_name: str) -> None:
        """Fired when a new chat session begins."""

    def on_session_ended(self, session_id: str) -> None:
        """Fired when a chat session is closed / archived."""

    def on_message_sent(self, message: str, cli_name: str) -> str | None:
        """Intercept or modify an outgoing user message.

        Return the (possibly modified) message string to pass it along, or
        ``None`` to leave it unchanged.

        The manager uses a *chain-of-responsibility* strategy: the first
        plugin that returns a non-``None`` value wins.
        """

    def on_message_received(self, message: str, cli_name: str) -> str | None:
        """Intercept or modify an incoming assistant response.

        Return the (possibly modified) response, or ``None`` to leave it
        unchanged.  First non-``None`` wins.
        """

    def on_before_cli_run(
        self,
        cli_name: str,
        command: list[str],
        cwd: str,
    ) -> list[str] | None:
        """Modify CLI arguments before execution.

        Return the (possibly modified) argument list, or ``None`` to use
        the original.  First non-``None`` wins.
        """

    def on_after_cli_run(
        self,
        cli_name: str,
        return_code: int,
        stdout: str,
        stderr: str,
    ) -> None:
        """Fired after a CLI process terminates."""

    def on_git_commit(self, project_path: str, commit_hash: str) -> None:
        """Fired when a new git commit is detected/created."""

    # ---- optional UI contributions ----------------------------------------

    def get_settings_widget(self) -> QWidget | None:
        """Return a QWidget for plugin-specific settings, or ``None``.

        The widget will be embedded in the application's preferences
        dialog.
        """
        return None

    def get_chat_actions(self) -> list[dict[str, Any]]:
        """Return action definitions for the chat input toolbar.

        Each entry is a dict::

            {"name": "Action Label", "callback": callable}
        """
        return []

    def get_sidebar_widgets(self) -> list[tuple[str, QWidget]]:
        """Return ``(title, widget)`` pairs for sidebar panels.

        Return an empty list to contribute no sidebar panels.
        """
        return []

    # ---- helpers ----------------------------------------------------------

    def __repr__(self) -> str:  # pragma: no cover
        return f"<Plugin {self.name!r} v{self.version}>"