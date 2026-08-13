"""
Application-wide settings manager.

Provides a singleton ``Settings`` instance that loads/creates a JSON config
file at ``~/.config/ai-cli-chat/config.json``, merges it with factory defaults
shipped in ``config/default_config.json``, and exposes dot-notation get/set
access with automatic persistence and change-notification callbacks.
"""

from __future__ import annotations

import copy
import json
import os
import threading
from pathlib import Path
from typing import Any, Callable

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

_DEFAULT_CONFIG_PATH = (
    Path(__file__).resolve().parent.parent.parent / "config" / "default_config.json"
)

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _deep_merge(base: dict, override: dict) -> dict:
    """Recursively merge *override* into *base*, returning a new dict.

    Values from *override* take precedence.  Both dicts are left untouched.
    """
    merged = copy.deepcopy(base)
    for key, value in override.items():
        if (
            key in merged
            and isinstance(merged[key], dict)
            and isinstance(value, dict)
        ):
            merged[key] = _deep_merge(merged[key], value)
        else:
            merged[key] = copy.deepcopy(value)
    return merged


def _get_by_dotnotation(data: dict, key: str, default: Any = None) -> Any:
    """Traverse *data* using a dot-separated *key* path.

    Example::

        _get_by_dotnotation({"a": {"b": 1}}, "a.b")  # -> 1
    """
    keys = key.split(".")
    node: Any = data
    for k in keys:
        if isinstance(node, dict) and k in node:
            node = node[k]
        else:
            return default
    return node


def _set_by_dotnotation(data: dict, key: str, value: Any) -> None:
    """Set a value in *data* using a dot-separated *key* path.

    Intermediate dicts are created automatically.
    """
    keys = key.split(".")
    node = data
    for k in keys[:-1]:
        if k not in node or not isinstance(node[k], dict):
            node[k] = {}
        node = node[k]
    node[keys[-1]] = value


# ---------------------------------------------------------------------------
# Settings
# ---------------------------------------------------------------------------


class Settings:
    """Singleton-style application settings backed by a JSON file.

    Typical usage::

        from config.settings import settings

        width = settings.get("app.window_width", 1024)
        settings.set("app.window_width", 1280)

    The instance is created at module level (see bottom of this file) and
    should be imported rather than instantiated directly.
    """

    # ---- construction -----------------------------------------------------

    def __init__(self, config_dir: str) -> None:
        self._config_dir = Path(config_dir)
        self._config_path = self._config_dir / "config.json"
        self._data: dict[str, Any] = {}
        self._defaults: dict[str, Any] = {}
        self._lock = threading.Lock()
        self._change_callbacks: list[Callable[[], None]] = []

        # Ensure the config directory exists
        self._config_dir.mkdir(parents=True, exist_ok=True)

        self.load()

    # ---- persistence ------------------------------------------------------

    def load(self) -> None:
        """Read the JSON config file, merging with shipped defaults.

        If the user config file does not exist it is created with the
        current defaults.
        """
        # Load factory defaults
        self._defaults = self._load_json(_DEFAULT_CONFIG_PATH, {})

        # Load user config (if any)
        user_data = self._load_json(self._config_path, {})

        # Merge: defaults as base, user values override
        self._data = _deep_merge(self._defaults, user_data)

        # Persist the merged result so the file always contains the full
        # schema (new default keys appear automatically).
        self.save()

    def save(self) -> None:
        """Write the current in-memory config to the JSON file."""
        with self._lock:
            self._write_json(self._config_path, self._data)

    # ---- dot-notation access ----------------------------------------------

    def get(self, key: str, default: Any = None) -> Any:
        """Retrieve a value using a dot-separated key path.

        Parameters
        ----------
        key:
            Dot-notation path, e.g. ``"app.window_width"``.
        default:
            Returned when the key does not exist.
        """
        return _get_by_dotnotation(self._data, key, default)

    def set(self, key: str, value: Any) -> None:
        """Set a value using a dot-notation key and auto-save.

        Parameters
        ----------
        key:
            Dot-notation path, e.g. ``"app.window_width"``.
        value:
            The value to store.  Must be JSON-serialisable.
        """
        with self._lock:
            _set_by_dotnotation(self._data, key, value)
        self.save()
        self._notify_changed()

    # ---- change notification ----------------------------------------------

    def on_changed(self, callback: Callable[[], None]) -> None:
        """Register a callback invoked whenever the config changes.

        The callback takes no arguments.  Register multiple callbacks to
        observe changes from different subsystems.
        """
        self._change_callbacks.append(callback)

    def _notify_changed(self) -> None:
        """Fire all registered change callbacks (best-effort)."""
        for cb in list(self._change_callbacks):
            try:
                cb()
            except Exception:
                # Swallow errors so a broken callback never crashes the app.
                pass

    # ---- convenience properties -------------------------------------------

    @property
    def projects(self) -> list[dict[str, Any]]:
        """List of registered projects."""
        return self.get("projects", [])

    @projects.setter
    def projects(self, value: list[dict[str, Any]]) -> None:
        self.set("projects", value)

    @property
    def active_project_id(self) -> str | None:
        """ID of the currently active project (or ``None``)."""
        return self.get("active_project_id")

    @active_project_id.setter
    def active_project_id(self, value: str | None) -> None:
        self.set("active_project_id", value)

    @property
    def cli_profiles(self) -> list[dict[str, Any]]:
        """Configured CLI profiles."""
        return self.get("cli_profiles", [])

    @cli_profiles.setter
    def cli_profiles(self, value: list[dict[str, Any]]) -> None:
        self.set("cli_profiles", value)

    @property
    def git_config(self) -> dict[str, Any]:
        """Git-related configuration."""
        return self.get("git_config", {})

    @git_config.setter
    def git_config(self, value: dict[str, Any]) -> None:
        self.set("git_config", value)

    @property
    def plugin_config(self) -> dict[str, Any]:
        """Plugin subsystem configuration."""
        return self.get("plugin_config", {})

    @plugin_config.setter
    def plugin_config(self, value: dict[str, Any]) -> None:
        self.set("plugin_config", value)

    # ---- internals --------------------------------------------------------

    @staticmethod
    def _load_json(path: Path, default: Any) -> Any:
        """Read a JSON file, returning *default* on any failure."""
        try:
            if path.is_file():
                text = path.read_text(encoding="utf-8")
                return json.loads(text)
        except (OSError, json.JSONDecodeError):
            pass
        return copy.deepcopy(default)

    @staticmethod
    def _write_json(path: Path, data: Any) -> None:
        """Atomically write *data* to *path* as formatted JSON.

        Uses a temporary file + rename to avoid corrupt state on crash.
        """
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = path.with_suffix(".tmp")
        try:
            tmp_path.write_text(
                json.dumps(data, indent=2, ensure_ascii=False) + "\n",
                encoding="utf-8",
            )
            tmp_path.replace(path)
        except BaseException:
            # Clean up the temp file on error
            if tmp_path.exists():
                tmp_path.unlink()
            raise


# ---------------------------------------------------------------------------
# Module-level singleton
# ---------------------------------------------------------------------------

_config_dir = os.path.join(
    os.path.expanduser("~"), ".config", "ai-cli-chat"
)

settings = Settings(_config_dir)
"""Convenience singleton — import this instance throughout the application."""