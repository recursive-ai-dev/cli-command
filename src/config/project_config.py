"""
Per-project configuration.

Each project stores its own metadata and chat-session history in
``<project_path>/.ai-cli-chat/project.json``.  This module provides the
:class:`ProjectConfig` class for reading, writing, and manipulating that
file.
"""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def _now_iso() -> str:
    """Return the current UTC time as an ISO-8601 string."""
    return datetime.now(timezone.utc).isoformat()


class ProjectConfig:
    """Manages per-project configuration and session history.

    Parameters
    ----------
    project_path:
        Absolute path to the project root directory.
    """

    # ------------------------------------------------------------------ init

    def __init__(self, project_path: str) -> None:
        self._project_path = Path(project_path).resolve()
        self._config_dir = self._project_path / ".ai-cli-chat"
        self._config_path = self._config_dir / "project.json"

        # In-memory representation
        self._data: dict[str, Any] = self._empty_config()

        # Ensure the hidden directory exists
        self._config_dir.mkdir(parents=True, exist_ok=True)

        self.load()

    # -------------------------------------------------------------- defaults

    @staticmethod
    def _empty_config() -> dict[str, Any]:
        """Return a fresh config structure with all expected keys."""
        return {
            "notes": "",
            "tags": [],
            "favorite_clis": [],
            "session_history": [],
            "custom_env": {},
            "project_aliases": {},
        }

    # ----------------------------------------------------------- persistence

    def load(self) -> None:
        """Read ``.ai-cli-chat/project.json``, creating it if absent."""
        if self._config_path.is_file():
            try:
                text = self._config_path.read_text(encoding="utf-8")
                loaded = json.loads(text)
            except (OSError, json.JSONDecodeError) as exc:
                # Corrupt file — back it up and start fresh
                backup = self._config_path.with_suffix(
                    f".bak.{datetime.now().strftime('%Y%m%d%H%M%S')}"
                )
                try:
                    self._config_path.rename(backup)
                except OSError:
                    pass
                loaded = {}
            self._data = self._merge_with_defaults(loaded)
        else:
            self._data = self._empty_config()
            self.save()

    def save(self) -> None:
        """Write the current in-memory config to disk (atomic write)."""
        self._config_dir.mkdir(parents=True, exist_ok=True)
        tmp_path = self._config_path.with_suffix(".tmp")
        try:
            tmp_path.write_text(
                json.dumps(self._data, indent=2, ensure_ascii=False) + "\n",
                encoding="utf-8",
            )
            tmp_path.replace(self._config_path)
        except BaseException:
            if tmp_path.exists():
                tmp_path.unlink()
            raise

    def _merge_with_defaults(self, loaded: dict[str, Any]) -> dict[str, Any]:
        """Merge user data with defaults so new keys always appear."""
        base = self._empty_config()
        for key, value in base.items():
            if key not in loaded:
                loaded[key] = value
        return loaded

    # --------------------------------------------------------------- notes

    @property
    def notes(self) -> str:
        """Free-form project notes."""
        return self._data.get("notes", "")

    def set_notes(self, text: str) -> None:
        """Overwrite the project notes."""
        self._data["notes"] = text
        self.save()

    # ----------------------------------------------------------------- tags

    @property
    def tags(self) -> list[str]:
        """Project tags."""
        return list(self._data.get("tags", []))

    def add_tag(self, tag: str) -> None:
        """Add *tag* if not already present."""
        tags = self._data.setdefault("tags", [])
        tag = tag.strip()
        if tag and tag not in tags:
            tags.append(tag)
            self.save()

    def remove_tag(self, tag: str) -> None:
        """Remove *tag* if present (case-sensitive)."""
        tags = self._data.get("tags", [])
        try:
            tags.remove(tag)
            self.save()
        except ValueError:
            pass  # not present — no-op

    # -------------------------------------------------------- favorite CLIs

    @property
    def favorite_clis(self) -> list[str]:
        """CLI names the user has favourited for this project."""
        return list(self._data.get("favorite_clis", []))

    def set_favorite_clis(self, clis: list[str]) -> None:
        """Replace the favourite-CLI list."""
        self._data["favorite_clis"] = list(clis)
        self.save()

    # --------------------------------------------------------- custom env

    @property
    def custom_env(self) -> dict[str, str]:
        """Per-project environment variable overrides."""
        return dict(self._data.get("custom_env", {}))

    @custom_env.setter
    def custom_env(self, value: dict[str, str]) -> None:
        self._data["custom_env"] = dict(value)
        self.save()

    # ------------------------------------------------------ project aliases

    @property
    def project_aliases(self) -> dict[str, str]:
        """Mapping of alias → actual CLI name for this project."""
        return dict(self._data.get("project_aliases", {}))

    @project_aliases.setter
    def project_aliases(self, value: dict[str, str]) -> None:
        self._data["project_aliases"] = dict(value)
        self.save()

    # ----------------------------------------------------------- sessions

    @property
    def session_history(self) -> list[dict[str, Any]]:
        """Return a shallow copy of the session-history list."""
        return list(self._data.get("session_history", []))

    def add_session(self, cli_name: str) -> str:
        """Create a new chat session and return its ID.

        Parameters
        ----------
        cli_name:
            The CLI tool used for this session.

        Returns
        -------
        str
            A ``uuid4`` hex string uniquely identifying the session.
        """
        session_id = uuid.uuid4().hex
        now = _now_iso()
        session: dict[str, Any] = {
            "id": session_id,
            "cli_name": cli_name,
            "messages": [],
            "created_at": now,
            "updated_at": now,
        }
        self._data.setdefault("session_history", []).append(session)
        self.save()
        return session_id

    def get_session(self, session_id: str) -> dict[str, Any] | None:
        """Look up a session by its ID.

        Returns
        -------
        dict or None
            The session dict if found, otherwise ``None``.
        """
        for session in self._data.get("session_history", []):
            if session.get("id") == session_id:
                return session
        return None

    def update_session_message(
        self,
        session_id: str,
        role: str,
        content: str,
    ) -> None:
        """Append a message to the identified session.

        Parameters
        ----------
        session_id:
            The session to update.
        role:
            Typically ``"user"`` or ``"assistant"``.
        content:
            The message text.
        """
        session = self.get_session(session_id)
        if session is None:
            raise ValueError(f"Session {session_id!r} not found")

        session.setdefault("messages", []).append(
            {"role": role, "content": content}
        )
        session["updated_at"] = _now_iso()
        self.save()

    def delete_session(self, session_id: str) -> None:
        """Remove a session from history by its ID.

        Silently succeeds if the ID does not exist.
        """
        sessions = self._data.get("session_history", [])
        original_len = len(sessions)
        self._data["session_history"] = [
            s for s in sessions if s.get("id") != session_id
        ]
        if len(self._data["session_history"]) != original_len:
            self.save()

    # ------------------------------------------------------------- repr

    def __repr__(self) -> str:
        return (
            f"ProjectConfig(project_path={self._project_path!r}, "
            f"sessions={len(self._data.get('session_history', []))})"
        )